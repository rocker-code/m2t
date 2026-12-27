"""Evaluate fresh Trivy reports for the read-only runner-image test job."""

from collections import Counter
from datetime import date, datetime, timezone
from enum import Enum
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from typing import NamedTuple

import yaml


TRIVY = "docker.io/aquasec/trivy:0.70.0@sha256:85e87be1a96459c38a4eea47dc64eb2d342bb14cd4b4cef96adcf6ff03378b7c"
TARGETS = {"checkout": None, "runner": "m2t-runner:dev", "search": "m2t-opensearch:ci"}
IDENTIFIERS = {
    "Vulnerabilities": "VulnerabilityID",
    "Secrets": "RuleID",
    "Misconfigurations": "ID",
    "Licenses": "Name",
}


class ScanError(Enum):
    PREPARATION = "target preparation failed"
    SCANNER = "scanner failed"
    REPORT = "invalid report"


class Scope(NamedTuple):
    target: str
    category: str
    identifier: str
    package: str = ""
    path: str = ""


class Finding(NamedTuple):
    scope: Scope
    fixed: str = ""

    def blocks(self, exceptions):
        return self.scope.category != "Licenses" and self.scope not in exceptions


def require(condition):
    if not condition:
        raise ValueError("Invalid scan or policy data")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def text(value):
    require(isinstance(value, str) and value.strip())
    return value


def yaml_value(node, kind):
    node_type = {"map": yaml.MappingNode, "seq": yaml.SequenceNode, "str": yaml.ScalarNode}
    require(isinstance(node, node_type[kind]) and node.tag == "tag:yaml.org,2002:" + kind)
    return node.value


def mapping(node):
    return unique((yaml_value(key, "str"), value) for key, value in yaml_value(node, "map"))


def literal(node):
    value = text(yaml_value(node, "str"))
    require(value == value.strip() and not any(c in value for c in "*?[]{}\r\n"))
    return value


def parse_policy(raw, now):
    # Inspect safe nodes before construction to retain duplicate keys and exact date spelling.
    sections = mapping(yaml.compose(raw, Loader=yaml.SafeLoader))
    today = now.astimezone(timezone.utc).date()
    rules = {}
    for section, entries in sections.items():
        category = section.capitalize()
        require(category in IDENTIFIERS and section == category.lower())
        for node in yaml_value(entries, "seq"):
            fields = mapping(node)
            required = {"id", "target", "statement", "expired_at"}
            require(required <= fields.keys() <= required | {"paths", "package"})
            target = literal(fields["target"])
            require(target in TARGETS)
            text(yaml_value(fields["statement"], "str"))
            expiry = fields["expired_at"]
            require(isinstance(expiry, yaml.ScalarNode))
            require(expiry.tag in ("tag:yaml.org,2002:str", "tag:yaml.org,2002:timestamp"))
            require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", expiry.value))
            require(date.fromisoformat(expiry.value) > today)

            package = literal(fields["package"]) if "package" in fields else ""
            path = ""
            if "paths" in fields:
                paths = yaml_value(fields["paths"], "seq")
                require(len(paths) == 1)
                path = literal(paths[0])
                require(path not in (".", "/", "OS Packages", "Loose File License(s)"))
            if category == "Vulnerabilities":
                require(package and (path or target != "checkout"))
            elif category == "Licenses":
                require(path or package)
            else:
                require(path and not package)
                require(category != "Misconfigurations" or target == "checkout")
            scope = Scope(target, category, literal(fields["id"]), package, path)
            require(scope not in rules)
            rules[scope] = expiry.value
    return rules


def records(obj, key):
    values = obj.get(key, [])
    require(isinstance(values, list))
    for item in values:
        require(isinstance(item, dict))
        yield item


def parse_report(raw, target, image_id=None, *, checkout_commit=None):
    report = json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: require(False))
    require(isinstance(report, dict) and report.get("SchemaVersion") == 2)
    metadata = report.get("Metadata")
    if target == "checkout":
        require(report.get("ArtifactName") == "/checkout")
        if checkout_commit is None:
            require(report.get("ArtifactType") == "filesystem")
        else:
            require(report.get("ArtifactType") == "repository" and isinstance(metadata, dict))
            require(metadata.get("Commit") == checkout_commit)
    else:
        require(report.get("ArtifactType") == "container_image" and isinstance(metadata, dict))
        require(image_id and metadata.get("ImageID") == image_id)

    findings = []
    for result in records(report, "Results"):
        source = text(result.get("Target"))
        for category, field in IDENTIFIERS.items():
            for item in records(result, category):
                identifier = text(item.get(field))
                package = ""
                path = source
                if category == "Vulnerabilities":
                    package = text(item.get("PkgName"))
                    path = item.get("PkgPath", "")
                    if path == "" and result.get("Class") != "os-pkgs":
                        path = source
                elif category == "Licenses":
                    package = item.get("PkgName", "")
                    path = item.get("FilePath", "")
                    require(package or path)
                fixed = item.get("FixedVersion", "")
                require(all(isinstance(value, str) for value in (package, path, fixed)))
                findings.append(Finding(Scope(target, category, identifier, package, path), fixed))
        if "MisconfSummary" in result:
            summary = result["MisconfSummary"]
            require(isinstance(summary, dict))
            failures = summary.get("Failures")
            # Without --include-non-failures, Trivy lists only failed checks.
            require(type(failures) is int and failures == len(result.get("Misconfigurations", [])))
    return findings


def example(finding):
    scope, fixed = finding
    identifier = scope.identifier
    # A custom license Name can contain a whole source excerpt.
    if scope.category == "Licenses":
        if identifier not in {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0"}:
            return "license (name withheld)"
    elif not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", identifier):
        return "ID withheld"
    result = f"`{identifier}`"
    if scope.category == "Vulnerabilities" and re.fullmatch(r"[0-9][a-zA-Z0-9.+:~-]{0,47}", fixed):
        result += f" (fix: `{fixed}`)"
    return result


def summarize(outcomes, rules, *, log_totals=False):
    failed = rules is None
    table = ["Target | Unresolved vulnerabilities | Secrets | Misconfigurations | License warnings | Status",
             "--- | ---: | ---: | ---: | ---: | ---"]
    examples = []
    applied = {}
    for target in TARGETS:
        findings = outcomes.get(target)
        if findings is None or isinstance(findings, ScanError):
            reason = findings.value if findings is not None else "missing outcome"
            table.append(f"{target} | - | - | - | - | Operational error: {reason}")
            failed = True
            continue
        counts = Counter()
        samples = {category: [] for category in IDENTIFIERS}
        blocked = False
        for finding in findings:
            scope = finding.scope
            if rules and scope in rules:
                applied[scope] = rules[scope]
            if finding.blocks(rules or {}):
                blocked = True
            elif scope.category != "Licenses":
                continue
            counts[scope.category] += 1
            if len(samples[scope.category]) < 3:
                samples[scope.category].append(example(finding))
        failed |= blocked
        totals = " | ".join(str(counts[key]) for key in IDENTIFIERS)
        table.append(f"{target} | {totals} | {'Blocked' if blocked else 'Pass'}")
        for category, items in samples.items():
            if items:
                examples.append(f"- {target} / {category}: {', '.join(items)}")

    if rules is None:
        table.extend(["", "**Invalid, expired or unavailable policy. No exceptions applied.**"])
    if log_totals:
        print("\n".join(table))

    lines = ["## Trivy candidate scans", "", *table]
    if examples:
        lines.extend(["", "### Unresolved findings and license warnings (examples)", *examples, "",
                      "Update affected packages, rotate exposed credentials and correct infrastructure settings. "
                      "Review licenses separately; all license findings remain warnings."])
    lines.extend(["", f"### Applied exceptions ({len(applied)})"])
    for scope, expiry in list(applied.items())[:12]:
        lines.append(f"- {scope.target} / {scope.category}: {example(Finding(scope))} expires {expiry} UTC")
    if len(applied) > 12:
        lines.append("- Additional entries omitted; see `.trivyignore.yaml`.")
    return "\n".join(lines) + "\n", int(failed)


def reject_inline_ignores(root):
    # Trivy's IaC scanners also honor in-source directives independently of --ignorefile.
    directive = re.compile(rb"(?:trivy|tfsec):\S*ignore:")
    for path in root.rglob("*"):
        if ".git" in path.relative_to(root).parts or path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as source:
            require(not any(directive.search(line) for line in source))


def decide(outcomes, root):
    try:
        reject_inline_ignores(root)
        policy = root / ".trivyignore.yaml"
        require(not policy.is_symlink())
        rules = parse_policy(policy.read_text(), datetime.now(timezone.utc))
    except (OSError, ValueError, yaml.YAMLError, RecursionError):
        rules = None
    summary, status = summarize(outcomes, rules, log_totals=os.environ.get("GITHUB_ACTIONS") == "true")
    try:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as output:
            output.write(summary)
    except (KeyError, OSError, ValueError):
        print("Cannot write Trivy summary.", file=sys.stderr)
        return 1
    return status


def docker(*args):
    return subprocess.run(["docker", *args], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL).stdout


def export_image(tag, archive):
    image = docker("image", "inspect", "--format", "{{.Id}}", tag).decode().strip()
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", image))
    docker("image", "save", "-o", str(archive), image)
    # Docker may inspect an OCI index. Trivy identifies the exported image by config digest.
    with tarfile.open(archive) as tar:
        manifest, = json.load(tar.extractfile("manifest.json"))
        config = tar.extractfile(manifest["Config"]).read()
    return "sha256:" + hashlib.sha256(config).hexdigest()


def scan(target, root, cache):
    with TemporaryDirectory(dir=cache.parent) as work:
        tag = TARGETS[target]
        checkout_commit = None
        if tag:
            source = Path(work) / "image.tar"
            image_id = export_image(tag, source)
            mount = "/image.tar"
            command = ["image", "--input", mount, "--scanners", "vuln,secret,license"]
        else:
            source, mount, image_id = root, "/checkout", None
            # Trivy fs detects Git repositories. A linked worktree's gitdir is outside the mount.
            if (root / ".git").is_dir():
                checkout_commit = subprocess.check_output(
                    ["git", "rev-parse", "--verify", "HEAD"], cwd=root, stderr=subprocess.DEVNULL,
                ).decode().strip()
                require(re.fullmatch(r"[0-9a-f]{40}", checkout_commit))
            command = ["fs", "--scanners", "vuln,secret,misconfig,license", "--include-dev-deps", mount]
        try:
            raw = docker("run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
                         "--mount", f"type=bind,src={source},dst={mount},readonly",
                         "--mount", f"type=bind,src={cache},dst=/cache",
                         TRIVY, "--cache-dir", "/cache", *command, "--disable-telemetry",
                         "--license-full", "--ignorefile", "/dev/null", "--format", "json", "--exit-code", "0")
        except (OSError, subprocess.CalledProcessError):
            return ScanError.SCANNER
        try:
            return parse_report(raw, target, image_id, checkout_commit=checkout_commit)
        except (ValueError, TypeError, RecursionError):
            return ScanError.REPORT


def main(root):
    outcomes = {}
    with TemporaryDirectory() as work:
        cache = Path(work) / "cache"
        cache.mkdir()
        for target in TARGETS:
            try:
                outcomes[target] = scan(target, root, cache)
            except (OSError, subprocess.CalledProcessError, tarfile.TarError, KeyError,
                    ValueError, TypeError, RecursionError):
                # Never forward Docker diagnostics, parser messages or partial reports.
                outcomes[target] = ScanError.PREPARATION
    return decide(outcomes, root)


if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parents[1]))
