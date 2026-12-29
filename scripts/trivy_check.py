"""Collect all contribution scans before returning one decision. Never log scanner output."""

from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TRIVY = "aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"
TARGETS = ("/checkout", "m2t-runner:dev", "m2t-opensearch:ci",
           "m2t-runner:php83-ci", "m2t-runner:php85-ci")
SOCKET = Path("/var/run/docker.sock")
FIELDS = {"Secrets": "RuleID", "Misconfigurations": "ID",
          "Vulnerabilities": "VulnerabilityID", "Licenses": "Name"}
CLASSES = {"Vulnerabilities": ("os-pkgs", "lang-pkgs"), "Secrets": ("secret",),
           "Licenses": ("license", "license-file"), "Misconfigurations": ("config",)}
LEVELS = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN", "UNRATED")
# Trivy 0.77.0: aquasecurity/trivy-db@47cac51ea952/pkg/types/status.go
STATUSES = ("unknown", "not_affected", "affected", "fixed", "under_investigation",
            "will_not_fix", "fix_deferred", "end_of_life")


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def reject_constant(_):
    raise ValueError("invalid JSON constant")


def scan(target, cache):
    checkout = target == TARGETS[0]
    docker = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
              "-e", "HOME=/cache", "-v", f"{cache}:/cache", "-w", "/cache"]
    options = ["--cache-dir", "/cache", "--timeout", "20m", "--disable-telemetry", "--skip-version-check",
               "--config=", "--ignorefile=", "--secret-config=", "--format", "json"]
    if checkout:
        docker += ["-v", f"{ROOT}:/checkout:ro", TRIVY, "fs"]
        options += ["--scanners", "vuln,secret,misconfig,license", "--license-full"]
    else:
        docker += ["--group-add", str(SOCKET.stat().st_gid), "-v", f"{SOCKET}:{SOCKET}:ro",
                   TRIVY, "image"]
        options += ["--image-src", "docker", "--scanners", "vuln,secret,license",
                    "--image-config-scanners", "secret"]
    # One fresh pipe per process. Neither raw reports nor diagnostics go to disk.
    result = subprocess.run([*docker, *options, target], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, check=True)
    return json.loads(result.stdout, object_pairs_hook=unique_object, parse_constant=reject_constant)


def require(condition):
    if not condition:
        raise ValueError("invalid report")


def text(value):
    return isinstance(value, str) and value.strip()


def validate_finding(category, item):
    require(isinstance(item, dict) and text(item.get(FIELDS[category])))
    level = item.get("Severity", "")
    require(isinstance(level, str) and (not level or level in LEVELS))
    if category == "Vulnerabilities":
        require(text(item.get("PkgName")) and text(item.get("InstalledVersion")))
        require(isinstance(item.get("FixedVersion", ""), str))
        require(item.get("Status", "unknown") in STATUSES)
    if category == "Misconfigurations":
        require(item.get("Status") == "FAIL")
    return level or "UNRATED"


def result_findings(result):
    require(isinstance(result, dict) and text(result.get("Target")))
    require(any(result.get("Class") in allowed for allowed in CLASSES.values()))
    for category, allowed in CLASSES.items():
        entries = result.get(category, [])
        require(isinstance(entries, list))
        require(not entries or result["Class"] in allowed)
        if category == "Misconfigurations" and "MisconfSummary" in result:
            summary = result["MisconfSummary"]
            require(isinstance(summary, dict) and type(summary.get("Failures", 0)) is int
                    and summary.get("Failures", 0) == len(entries))
        for item in entries:
            yield category, validate_finding(category, item), item


def findings(target, report):
    # Trivy recognizes a standalone Git checkout as a repository. A linked
    # worktree mounted without its common Git directory looks like a filesystem.
    kinds = ("filesystem", "repository") if target == TARGETS[0] else ("container_image",)
    require(isinstance(report, dict) and type(report.get("SchemaVersion")) is int and report["SchemaVersion"] == 2)
    require(report.get("ArtifactName") == target and report.get("ArtifactType") in kinds)
    require(isinstance(report.get("Trivy"), dict) and report["Trivy"].get("Version") == "0.77.0")
    require(text(report.get("ReportID")) and text(report.get("CreatedAt")))
    results = report.get("Results", [])
    require(isinstance(results, list))
    for result in results:
        yield from result_findings(result)


def decision(target, category, level, item):
    if category == "Licenses":
        return "Information", ""
    if category == "Secrets":
        return "Blocker", "remove and rotate"
    if category == "Misconfigurations":
        return "Blocker", "correct configuration"
    name = item["PkgName"].lower()
    if name == "m2t" or name.startswith(("m2t/", "rocker-code/m2t", "github.com/rocker-code/m2t")):
        return "Blocker", "review M2T code"
    if "m2t" in re.split(r"[/.:@_-]", name):
        return "Blocker", "verify ownership"
    fixed = item.get("FixedVersion", "").strip()
    if fixed or item.get("Status") == "fixed":
        # sandbox-search-runtime permits only Minimum 3.10.0. This constraint
        # applies to the distribution itself, never its bundled dependencies.
        if (target == TARGETS[2] and name == "org.opensearch:opensearch"
                and item["InstalledVersion"] == "3.10.0"
                and re.fullmatch(r"\d+\.\d+\.\d+(?:,\s*\d+\.\d+\.\d+)*", fixed, re.ASCII)
                and "3.10.0" not in re.split(r",\s*", fixed)):
            return "Warning (unsupported search upgrade)", "requires search version change; escalate"
        if level in ("HIGH", "CRITICAL"):
            return "Blocker", "upgrade or review compatibility"
    return "Warning", "review exposure"


def example(category, item, action):
    # Never echo free text, paths, package names, licenses or matched material.
    identifier = item[FIELDS[category]]
    if category == "Secrets":
        identifier = identifier if identifier in {
            "aws-access-key-id", "github-pat", "private-key", "generic-api-key"
        } else "secret"
    elif category == "Misconfigurations":
        if not re.fullmatch(r"(?:AVD-)?[A-Z]{2,6}-\d{4,6}", identifier):
            identifier = "configuration"
    else:
        if not re.fullmatch(r"CVE-\d{4}-\d{4,9}|GHSA-[23456789cfghjmpqrvwx]{4}(?:-[23456789cfghjmpqrvwx]{4}){2}", identifier):
            identifier = "advisory"
        for key, label in (("InstalledVersion", "installed"), ("FixedVersion", "candidate")):
            version = item.get(key, "")
            if re.fullmatch(r"\d[\d.:+~-]{0,23}(?:(?:ubuntu|deb|jre)[\d.+~-]{0,12})?", version, re.ASCII):
                identifier += f" {label} {version}"
    return f"{identifier}: {action}"


def summarize(target, report):
    counts = defaultdict(Counter)
    examples = defaultdict(list)
    blocked = False
    for category, level, item in findings(target, report):
        disposition, action = decision(target, category, level, item)
        blocked |= disposition == "Blocker"
        key = disposition, category
        counts[key][level] += 1
        if action:
            # Prefer the highest-severity examples regardless of scanner order.
            samples = examples[key]
            samples.append((LEVELS.index(level), example(category, item, action)))
            samples.sort()
            del samples[3:]
    lines = [f"### {target}"]
    if not counts:
        lines.append("Clean — no findings.")
    for (status, category), levels in sorted(counts.items()):
        total = sum(levels.values())
        detail = ", ".join(f"{level} {levels[level]}" for level in LEVELS if levels[level])
        lines.append(f"- {status} — {category}: {total} ({detail})")
        samples = examples[status, category]
        lines.extend(f"  - {sample}" for _, sample in samples)
        if total > len(samples):
            lines.append(f"  - {total - len(samples)} details omitted")
    return lines, blocked


def main():
    failed = False
    lines = ["## Trivy contribution checks"]
    # Use a private directory on disk: the Java database can exceed tmpfs quotas.
    parent = os.getenv("RUNNER_TEMP") or Path.home()
    with tempfile.TemporaryDirectory(prefix="m2t-trivy-", dir=parent) as cache:
        for target in TARGETS:
            try:
                section, blocked = summarize(target, scan(target, cache))
            except (OSError, subprocess.SubprocessError):
                section, blocked = [f"### {target}", "Operational error: target unavailable or scan failed."], True
            except (ValueError, RecursionError):
                section, blocked = [f"### {target}", "Operational error: missing or invalid report."], True
            lines.extend(["", *section])
            failed |= blocked
    lines.extend(["", "Review warnings, exposure and alternatives. See CONTRIBUTING.md for escalation."])
    summary = "\n".join(lines) + "\n"
    print(summary, end="")
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as output:
            output.write(summary)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
