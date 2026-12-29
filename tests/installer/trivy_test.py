"""Exercise the scan boundary without Docker, databases or real credentials."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import trivy_check as check


CHECKOUT, RUNNER, SEARCH, PHP83, PHP85 = check.TARGETS
PRIVATE = "SENTINEL_PRIVATE_DATA"
VULN = dict(VulnerabilityID="CVE-2026-12345", PkgName="vendor/library",
            InstalledVersion="1.2.0", FixedVersion="1.2.1", Severity="HIGH")


def report(target, *results):
    return dict(SchemaVersion=2, ReportID="sample", CreatedAt="2026-12-29T00:00:00Z",
                Trivy=dict(Version="0.77.0"), ArtifactName=target,
                ArtifactType="filesystem" if target == CHECKOUT else "container_image",
                Results=list(results))


def result(category, *items):
    classes = dict(Secrets="secret", Vulnerabilities="lang-pkgs", Licenses="license",
                   Misconfigurations="config")
    return {"Target": PRIVATE, "Class": classes[category], category: list(items)}


class TrivyTest(TestCase):
    def run_scans(self, overrides, *, local=False):
        calls = []
        caches = set()

        def run(args, **options):
            target = args[-1]
            calls.append(target)
            self.assertTrue(options["check"])
            self.assertEqual(options["stdout"], subprocess.PIPE)
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            self.assertIn(check.TRIVY, args)
            self.assertIn("--disable-telemetry", args)
            self.assertIn("--ignorefile=", args)
            self.assertNotIn("--ignore-unfixed", args)
            cache = Path(next(x[:-7] for x in args if x.endswith(":/cache")))
            self.assertEqual(cache.parent, Path(directory))
            self.assertEqual(cache.stat().st_mode & 0o777, 0o700)
            self.assertEqual(args[args.index("-e") + 1], "HOME=/cache")
            self.assertEqual(args[args.index("-w") + 1], "/cache")
            self.assertEqual(args[args.index("--cache-dir") + 1], "/cache")
            caches.add(cache)
            scanners = args[args.index("--scanners") + 1]
            if target == CHECKOUT:
                self.assertIn(f"{check.ROOT}:/checkout:ro", args)
                self.assertEqual(scanners, "vuln,secret,misconfig,license")
                self.assertFalse(any("docker.sock" in x for x in args))
            else:
                self.assertEqual(scanners, "vuln,secret,license")
                self.assertEqual(args[args.index("--image-src") + 1], "docker")
                self.assertEqual(args[args.index("--image-config-scanners") + 1], "secret")
            value = overrides.get(target, report(target))
            if isinstance(value, Exception):
                raise value
            data = value if isinstance(value, bytes) else json.dumps(value).encode()
            return subprocess.CompletedProcess(args, 0, data, PRIVATE.encode())

        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary"
            out = io.StringIO()
            err = io.StringIO()
            with mock.patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary),
                                 RUNNER_TEMP="" if local else directory,
                                 HOME=directory if local else str(Path(directory) / "unused")), \
                    mock.patch.object(check, "SOCKET", Path(directory)), \
                    mock.patch.object(subprocess, "run", run), redirect_stdout(out), redirect_stderr(err):
                status = check.main()
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(tuple(calls), check.TARGETS)
            self.assertEqual(len(caches), 1)
            self.assertFalse(caches.pop().exists())
            self.assertEqual(list(Path(directory).iterdir()), [summary])
            content = summary.read_text()
            self.assertNotIn(PRIVATE, content)
            self.assertEqual(out.getvalue(), content)
            for target in calls:
                self.assertIn(f"### {target}", content)
            return status, content

    def test_checkout_identity_in_clones_and_linked_worktrees(self):
        for kind in ("filesystem", "repository"):
            checkout = dict(report(CHECKOUT), ArtifactType=kind)
            status, content = self.run_scans({CHECKOUT: checkout})
            self.assertEqual(status, 0)
            self.assertEqual(content.count("Clean"), 5)
            for target, invalid in ((CHECKOUT, dict(checkout, ArtifactName=PRIVATE)),
                                    (CHECKOUT, dict(checkout, ArtifactType="container_image")),
                                    (RUNNER, dict(report(RUNNER), ArtifactType=kind)),
                                    (SEARCH, dict(report(SEARCH), ArtifactType=kind))):
                with self.subTest(target=target, kind=kind):
                    status, content = self.run_scans({target: invalid})
                    self.assertEqual(status, 1)
                    self.assertIn(f"### {target}\nOperational error", content)
                    self.assertEqual(content.count("Clean"), 4)

    def test_clean_or_license_only(self):
        empty = report(CHECKOUT)
        del empty["Results"]
        status, content = self.run_scans({CHECKOUT: empty}, local=True)
        self.assertEqual(status, 0)
        self.assertEqual(content.count("Clean"), 5)
        status, content = self.run_scans({RUNNER: report(RUNNER, result("Licenses", dict(Name=PRIVATE)))})
        self.assertEqual(status, 0)
        self.assertIn("Information — Licenses: 1", content)

    def test_versions_use_only_ascii_digits(self):
        item = dict(VULN, PkgName="org.opensearch:opensearch", InstalledVersion="3.10.0",
                    FixedVersion="3.١١.0")
        status, content = self.run_scans({SEARCH: report(SEARCH, result("Vulnerabilities", item))})
        self.assertEqual(status, 1)
        self.assertIn("installed 3.10.0", content)
        self.assertNotIn(item["FixedVersion"], content)

    def test_errors_preserve_other_results(self):
        for failure in (FileNotFoundError(PRIVATE), subprocess.CalledProcessError(1, PRIVATE),
                        b"", b"{", [], report(SEARCH), dict(report(RUNNER), Results=None),
                        dict(report(RUNNER), SchemaVersion=1), report(RUNNER, {}),
                        report(RUNNER, result("Secrets", {})),
                        report(RUNNER, result("Licenses", dict(Name=None))),
                        report(RUNNER, result("Vulnerabilities", dict(VULN, FixedVersion=[]))),
                        report(RUNNER, result("Misconfigurations", dict(ID="DS-0026")))):
            with self.subTest(failure=type(failure)):
                status, content = self.run_scans({RUNNER: failure})
                self.assertEqual(status, 1)
                self.assertIn(f"### {RUNNER}\nOperational error", content)
                self.assertEqual(content.count("Clean"), 4)

    def test_secret_in_any_target_never_exposes_match(self):
        secret = result("Secrets", dict(RuleID=PRIVATE, Match=PRIVATE, Code=PRIVATE, Severity="LOW"))
        for target in check.TARGETS:
            status, content = self.run_scans({target: report(target, secret)})
            self.assertEqual(status, 1)
            self.assertIn("Blocker — Secrets", content)
            self.assertIn("rotate", content)

    def test_reject_ambiguous_json_and_invalid_status_before_policy(self):
        item = dict(VULN, FixedVersion="", Status="fixed")
        raw = json.dumps(report(RUNNER, result("Vulnerabilities", item))).encode()
        marker = b'"Status": "fixed"'
        malformed = [
            raw[:-1] + b', "Results":[]}',
            raw.replace(marker, marker + b', "Statu\\u0073":"affected"'),
            *(raw.replace(marker, marker + b', "extra":' + constant)
              for constant in (b"NaN", b"Infinity", b"-Infinity")),
            *(raw.replace(marker, b'"Status":' + json.dumps(value).encode())
              for value in (["fixed"], {}, None, True, 1, "", "FIXED", PRIVATE)),
        ]
        for index, data in enumerate(malformed):
            with self.subTest(index=index):
                status, content = self.run_scans({RUNNER: data})
                self.assertEqual(status, 1)
                self.assertIn(f"### {RUNNER}\nOperational error: missing or invalid report.", content)
                self.assertEqual(content.count("Clean"), 4)
                self.assertNotIn("Warning", content)

    def test_high_fix_candidates_block_for_every_valid_status(self):
        for value in ("unknown", "not_affected", "affected", "fixed", "under_investigation",
                      "will_not_fix", "fix_deferred", "end_of_life"):
            with self.subTest(value=value):
                item = dict(VULN, Status=value)
                status, content = self.run_scans({RUNNER: report(RUNNER, result("Vulnerabilities", item))})
                self.assertEqual(status, 1)
                self.assertIn("Blocker — Vulnerabilities: 1 (HIGH 1)", content)

    def test_owned_and_configuration_block_independently(self):
        for finding in (result("Vulnerabilities", dict(VULN, PkgName="m2t/fixture-php84",
                                                       Severity="LOW", FixedVersion="")),
                        result("Misconfigurations", dict(ID="DS-0026", Status="FAIL", Message=PRIVATE))):
            status, content = self.run_scans({CHECKOUT: report(CHECKOUT, finding)})
            self.assertEqual(status, 1)
            self.assertIn("Blocker", content)

    def test_missing_candidate_and_ambiguous_ownership_require_review(self):
        for finding in (dict(VULN, FixedVersion="", Status="fixed"),
                        dict(VULN, PkgName="unknown/m2t-extension", Severity="LOW")):
            status, content = self.run_scans({RUNNER: report(RUNNER, result("Vulnerabilities", finding))})
            self.assertEqual(status, 1)
            self.assertIn("Blocker", content)

    def test_clean_dockerfile_and_source_license(self):
        config = {"Target": "Dockerfile", "Class": "config", "MisconfSummary": {"Failures": 0}}
        license_file = result("Licenses", dict(Name="Apache-2.0", Severity="LOW"))
        license_file["Class"] = "license-file"
        status, content = self.run_scans({CHECKOUT: report(CHECKOUT, config, license_file)})
        self.assertEqual(status, 0)
        self.assertIn("Information", content)

    def test_dependency_policy_is_shared_by_lockfiles_and_images(self):
        for target in check.TARGETS:
            for level in ("HIGH", "CRITICAL"):
                finding = result("Vulnerabilities", dict(VULN, Severity=level))
                finding["Target"] = "tests/fixtures/php84/composer.lock" if target == CHECKOUT else "library"
                status, content = self.run_scans({target: report(target, finding)})
                self.assertEqual(status, 1)
                self.assertIn("candidate 1.2.1", content)
                self.assertIn("review compatibility", content)
            warnings = [dict(VULN, Severity=x) for x in ("MEDIUM", "LOW", "UNKNOWN", "")]
            warnings.append(dict(VULN, FixedVersion=""))
            status, content = self.run_scans({target: report(target, result("Vulnerabilities", *warnings))})
            self.assertEqual(status, 0)
            self.assertIn("Warning — Vulnerabilities: 5", content)
            self.assertIn("UNRATED 1", content)
            self.assertIn("2 details omitted", content)

    def test_minimum_constraint_does_not_excuse_bundled_libraries(self):
        core = dict(VULN, PkgName="org.opensearch:opensearch", InstalledVersion="3.10.0",
                    FixedVersion="3.11.0")
        status, content = self.run_scans({SEARCH: report(SEARCH, result("Vulnerabilities", core))})
        self.assertEqual(status, 0)
        self.assertIn("requires search version change", content)
        unfixed = dict(VULN, Severity="CRITICAL", FixedVersion="")
        mixed = result("Vulnerabilities", *([unfixed] * 4), core)
        status, content = self.run_scans({SEARCH: report(SEARCH, mixed)})
        self.assertEqual(status, 0)
        self.assertIn("Warning (unsupported search upgrade) — Vulnerabilities: 1 (HIGH 1)", content)
        self.assertIn("candidate 3.11.0: requires search version change; escalate", content)
        for candidate in ("3.10.0, 3.11.0", "3.11.0-rc1", "unconfirmed"):
            item = dict(core, FixedVersion=candidate)
            status, content = self.run_scans({SEARCH: report(SEARCH, result("Vulnerabilities", item))})
            self.assertEqual(status, 1)
            self.assertIn("review compatibility", content)
        library = dict(core, PkgName="com.google.guava:guava", FixedVersion=PRIVATE,
                       VulnerabilityID="|\n" + PRIVATE, InstalledVersion=PRIVATE)
        status, content = self.run_scans({SEARCH: report(SEARCH, result("Vulnerabilities", core, library))})
        self.assertEqual(status, 1)
        self.assertIn("Blocker", content)
        self.assertIn("Warning", content)
