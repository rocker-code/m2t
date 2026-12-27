"""Candidate policy tests use synthetic data; no registry or daemon required."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import yaml

from scripts import trivy_ci as ci


FS = {"SchemaVersion": 2, "ArtifactType": "filesystem", "ArtifactName": "/checkout"}
IMAGE = {"SchemaVersion": 2, "ArtifactType": "container_image", "Metadata": {"ImageID": "sha256:abc"}}
VULN = {"VulnerabilityID": "CVE-2000-1234", "PkgName": "example", "Severity": "LOW"}
SECRET = {"RuleID": "github-pat", "Severity": "UNKNOWN"}
CONFIG = {"ID": "DS-0001"}
LICENSE = {"Name": "MIT", "PkgName": "example", "FilePath": "composer.lock"}
BEFORE = datetime(2030, 1, 1, 23, 59, 59, tzinfo=timezone.utc)
RULE = {"id": "MIT", "package": "example", "paths": ["composer.lock"], "target": "checkout",
        "statement": "Reviewed for this fixture only", "expired_at": "2030-01-02"}


def report(*results, base=FS):
    return json.dumps(dict(base, Results=results))


class ReportTest(TestCase):
    def test_empty_and_package_only_forms(self):
        for raw in (json.dumps(FS), report(), report({"Target": "composer.lock", "Packages": []}),
                    report({"Target": "Dockerfile", "Misconfigurations": []})):
            self.assertEqual(ci.parse_report(raw, "checkout"), [])
        self.assertEqual(ci.parse_report(json.dumps(IMAGE), "runner", "sha256:abc"), [])

    def test_repository_requires_the_mounted_checkout_and_its_commit(self):
        head = "a" * 40
        repo = dict(FS, ArtifactType="repository", Metadata={"Commit": head})
        raw = report({"Target": "Dockerfile", "Misconfigurations": [CONFIG]}, base=repo)
        finding, = ci.parse_report(raw, "checkout", checkout_commit=head)
        self.assertEqual(finding.scope.identifier, CONFIG["ID"])
        with self.assertRaises(ValueError):
            ci.parse_report(raw, "checkout")
        for wrong in (FS, dict(repo, ArtifactName="/other"), dict(repo, Metadata={}),
                      dict(repo, Metadata={"Commit": "b" * 40})):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                ci.parse_report(json.dumps(wrong), "checkout", checkout_commit=head)

    def test_misconfiguration_summary_matches_each_result(self):
        clean = {"Target": "a", "MisconfSummary": {"Failures": 0, "Successes": 1}}
        failed = {"Target": "b", "MisconfSummary": {"Failures": 1}, "Misconfigurations": [CONFIG]}
        self.assertEqual(ci.parse_report(report(clean), "checkout"), [])
        finding, = ci.parse_report(report(clean, failed), "checkout")
        self.assertEqual(finding.scope.identifier, CONFIG["ID"])
        for summary in (None, [], {}, {"Failures": True}, {"Failures": 1.0}, {"Failures": 0}):
            with self.subTest(summary=summary), self.assertRaises(ValueError):
                ci.parse_report(report(dict(failed, MisconfSummary=summary)), "checkout")
        with self.assertRaises(ValueError):
            ci.parse_report(report(dict(clean, MisconfSummary={"Failures": 1}),
                                   dict(failed, MisconfSummary={"Failures": 0})), "checkout")

    def test_invalid_or_wrong_target(self):
        for raw in ("", "null", "[]", '{"Results":[],"Results":[],' + json.dumps(FS)[1:],
                    json.dumps(dict(FS, SchemaVersion=1)), json.dumps(dict(FS, ArtifactName="wrong")),
                    json.dumps(IMAGE), json.dumps(dict(FS, Results=None)), report(None), report({}),
                    report({"Target": "a", "Secrets": None}), report({"Target": "a", "Licenses": {}}),
                    report({"Target": "a", "Secrets": [SECRET, {"RuleID": " "}]}),
                    report({"Target": "a", "Misconfigurations": [False]})):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                ci.parse_report(raw, "checkout")
        with self.assertRaises(ValueError):
            ci.parse_report(json.dumps(IMAGE), "search", "sha256:other")

    def test_each_security_category_blocks_independently(self):
        for category, item in zip(ci.IDENTIFIERS, (VULN, SECRET, CONFIG, LICENSE)):
            with self.subTest(category=category):
                finding, = ci.parse_report(report({"Target": "a", category: [item]}), "checkout")
                self.assertEqual(finding.blocks({}), category != "Licenses")


class PolicyTest(TestCase):
    def test_documented_example(self):
        guide = Path(__file__).resolve().parents[2] / "docs/wiki/Imagem-do-runner.md"
        example = guide.read_text().split("```yaml\n", 1)[1].split("```", 1)[0]
        scope, = ci.parse_policy(example, datetime(2026, 12, 27, tzinfo=timezone.utc))
        self.assertEqual(scope, ci.Scope("checkout", "Vulnerabilities", "CVE-2000-1234",
                                         "example/demo", "fixtures/composer.lock"))

    def test_real_report_shapes_with_synthetic_identifiers(self):
        # Trivy 0.70.0: file and application licenses carry FilePath; OS licenses do not.
        fs = report({"Target": "composer.lock", "Class": "lang-pkgs", "Vulnerabilities": [VULN]},
                    {"Target": "Dockerfile", "Misconfigurations": [CONFIG]},
                    {"Target": "demo.txt", "Secrets": [SECRET]},
                    {"Target": "composer.lock", "Licenses": [LICENSE]},
                    {"Target": "Loose File License(s)", "Licenses": [{"Name": "MIT", "FilePath": "LICENSE"}]})
        image = report({"Target": "example OS", "Class": "os-pkgs", "Vulnerabilities": [VULN]},
                       {"Target": "OS Packages", "Licenses": [{"Name": "MIT", "PkgName": "example"}]},
                       base=IMAGE)
        common = {k: v for k, v in RULE.items() if k not in ("package", "paths")}
        os_rule = dict(common, target="runner", package="example")
        policy = {
            "vulnerabilities": [dict(RULE, id=VULN["VulnerabilityID"]), dict(os_rule, id=VULN["VulnerabilityID"])],
            "secrets": [dict(common, paths=["demo.txt"], id=SECRET["RuleID"])],
            "misconfigurations": [dict(common, paths=["Dockerfile"], id=CONFIG["ID"])],
            "licenses": [RULE, os_rule, dict(common, paths=["LICENSE"])],
        }
        rules = ci.parse_policy(json.dumps(policy), BEFORE)
        findings = ci.parse_report(fs, "checkout") + ci.parse_report(image, "runner", "sha256:abc")
        self.assertCountEqual([f.scope for f in findings], rules.keys())

    def test_only_exact_scope_applies_until_midnight_utc(self):
        raw = json.dumps({"vulnerabilities": [dict(RULE, id=VULN["VulnerabilityID"])]})
        rules = ci.parse_policy(raw, BEFORE)
        scope, = rules
        self.assertFalse(ci.Finding(scope).blocks(rules))
        for field in scope._fields:
            self.assertTrue(ci.Finding(scope._replace(**{field: "other"})).blocks(rules))
        other, = ci.parse_report(report({"Target": "composer.lock", "Vulnerabilities": [
            dict(VULN, PkgPath="vendor/other")]}), "checkout")
        self.assertTrue(other.blocks(rules))
        with self.assertRaises(ValueError):
            ci.parse_policy(raw, datetime(2030, 1, 2, tzinfo=timezone.utc))

    def test_reject_entire_invalid_policy_including_license_exceptions(self):
        invalid = [dict(RULE, **change) for change in (
            {"statement": " \t"}, {"statement": True}, {"expired_at": "2030-02-30"},
            {"expired_at": "20300102"}, {"paths": ["*"]}, {"paths": ["a", "b"]},
            {"id": ""}, {"target": "all"}, {"package": "foo?"}, {"extra": 1})]
        invalid.extend({k: v for k, v in RULE.items() if k != key} for key in ("statement", "expired_at"))
        invalid.append({k: v for k, v in RULE.items() if k not in ("paths", "package")})
        for rule in invalid:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                ci.parse_policy(json.dumps({"licenses": [dict(RULE, id="BSD-2-Clause"), rule]}), BEFORE)
        for raw in ("", "[]", "licenses: []\nlicenses: []", "other: []", "licenses: [{}]",
                    "licenses: []\n---\n{}", "licenses: [!!python/object:evil {}]"):
            with self.subTest(raw=raw), self.assertRaises((ValueError, yaml.YAMLError)):
                ci.parse_policy(raw, BEFORE)


class SummaryTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.summary = self.root / "summary"
        self.policy = self.root / ".trivyignore.yaml"
        self.policy.write_text("{}")
        self.outcomes = {target: [] for target in ci.TARGETS}
        env = mock.patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(self.summary), GITHUB_ACTIONS="false")
        env.start()
        self.addCleanup(env.stop)

    def test_license_only_passes_even_when_one_package_is_excepted(self):
        for target in ci.TARGETS:
            self.outcomes[target] = [ci.Finding(ci.Scope(target, "Licenses", "MIT", pkg, "composer.lock"))
                                     for pkg in ("example", "other")]
        rules = ci.parse_policy(json.dumps({"licenses": [RULE]}), BEFORE)
        summary, status = ci.summarize(self.outcomes, rules)
        self.assertEqual(status, 0)
        for target in ci.TARGETS:
            self.assertIn(f"{target} | 0 | 0 | 0 | 2 | Pass", summary)
        self.assertIn("Applied exceptions (1)", summary)
        self.assertIn("`MIT` expires 2030-01-02 UTC", summary)
        self.assertNotIn(RULE["statement"], summary)

    def test_out_of_scope_finding_and_invalid_policy(self):
        rule = dict(RULE, id=VULN["VulnerabilityID"], expired_at="2099-01-01")
        self.policy.write_text(json.dumps({"vulnerabilities": [rule]}))
        self.outcomes["checkout"] = ci.parse_report(report({
            "Target": "composer.lock", "Vulnerabilities": [dict(VULN, FixedVersion="1.2.3")]}), "checkout")
        self.assertEqual(ci.decide(self.outcomes, self.root), 0)
        self.assertIn("Applied exceptions (1)", self.summary.read_text())
        self.outcomes["runner"] = [ci.Finding(ci.Scope("runner", "Secrets", "github-pat"))]
        self.assertEqual(ci.decide(self.outcomes, self.root), 1)
        self.assertIn("runner | 0 | 1 | 0 | 0 | Blocked", self.summary.read_text())
        self.summary.unlink()
        self.policy.write_text(json.dumps({"vulnerabilities": [rule], "licenses": [dict(RULE, statement=" ")]}))
        self.assertEqual(ci.decide(self.outcomes, self.root), 1)
        self.assertIn("Applied exceptions (0)", self.summary.read_text())
        self.assertIn("fix: `1.2.3`", self.summary.read_text())

    def test_bounded_summary_does_not_echo_payloads(self):
        payload = "::error::`<leak>`\n"
        self.outcomes["checkout"] = ci.parse_report(report({
            "Target": payload, "Secrets": [dict(SECRET, Match=payload, Code=payload)] * 500,
            "Misconfigurations": [{"ID": payload}], "Licenses": [dict(LICENSE, Name="SensitiveExcerpt")],
            "Vulnerabilities": [dict(VULN, FixedVersion=payload)]}), "checkout")
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            self.assertEqual(ci.decide(self.outcomes, self.root), 1)
        summary = self.summary.read_text()
        self.assertEqual(stream.getvalue(), "")
        self.assertIn("checkout | 1 | 500 | 1 | 1 | Blocked", summary)
        self.assertEqual(summary.count("github-pat"), 3)
        self.assertNotRegex(summary, "error::|leak|SensitiveExcerpt")

    def test_summary_write_failure_blocks(self):
        self.summary.mkdir()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(ci.decide(self.outcomes, self.root), 1)

    @mock.patch.dict(os.environ, GITHUB_ACTIONS="true")
    def test_actions_log_contains_only_totals_and_status(self):
        self.outcomes["checkout"] = ci.parse_report(report({
            "Target": "private-path", "Secrets": [dict(SECRET, Match="private-match")],
            "Vulnerabilities": [dict(VULN, FixedVersion="1.2.3")], "Licenses": [LICENSE]}), "checkout")
        self.outcomes["runner"] = ci.ScanError.SCANNER
        expected = [
            "Target | Unresolved vulnerabilities | Secrets | Misconfigurations | License warnings | Status",
            "--- | ---: | ---: | ---: | ---: | ---",
            "checkout | 1 | 1 | 0 | 1 | Blocked",
            "runner | - | - | - | - | Operational error: scanner failed",
            "search | 0 | 0 | 0 | 0 | Pass",
        ]
        invalid = ["", "**Invalid, expired or unavailable policy. No exceptions applied.**"]
        for policy, suffix in (("{}", []), ("private-invalid-policy", invalid)):
            self.summary.unlink(missing_ok=True)
            self.policy.write_text(policy)
            stream = io.StringIO()
            with redirect_stdout(stream), redirect_stderr(stream):
                self.assertEqual(ci.decide(self.outcomes, self.root), 1)
            self.assertEqual(stream.getvalue().splitlines(), expected + suffix)
            self.assertIn("github-pat", self.summary.read_text())

    def test_missing_outcome_does_not_hide_other_targets(self):
        del self.outcomes["runner"]
        summary, status = ci.summarize(self.outcomes, {})
        self.assertEqual(status, 1)
        self.assertIn("runner | - | - | - | - | Operational error", summary)
        for target in ("checkout", "search"):
            self.assertIn(f"{target} | 0 | 0 | 0 | 0 | Pass", summary)


class CollectionTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / ".trivyignore.yaml").write_text("{}")
        self.summary = self.root / "summary"

    def docker(self, args, *, check, stdout, stderr):
        self.assertTrue(check)
        self.assertEqual((stdout, stderr), (subprocess.PIPE, subprocess.DEVNULL))
        self.assertEqual(args[0], "docker")
        raw = b""
        if args[1:3] == ["image", "inspect"]:
            self.target = {"m2t-runner:dev": "runner", "m2t-opensearch:ci": "search"}[args[-1]]
            if self.target == "runner" and self.failure == "missing":
                raise subprocess.CalledProcessError(1, args, stderr=b"private")
            raw = b"sha256:" + b"a" * 64
        elif args[1:3] == ["image", "save"]:
            self.assertEqual(args[-1], "sha256:" + "a" * 64)
            archive = Path(args[args.index("-o") + 1])
            self.assertFalse(any(path.exists() for path in self.archives))
            self.archives.append(archive)
            with tarfile.open(archive, "w") as tar:
                for name, data in (("manifest.json", b'[{"Config":"config"}]'), ("config", self.target.encode())):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
        else:
            self.assertEqual(args[1], "run")
            self.scans.append((self.target, args))
            digest = "sha256:" + hashlib.sha256(self.target.encode()).hexdigest()
            raw = json.dumps(FS if self.target == "checkout" else dict(IMAGE, Metadata={"ImageID": digest})).encode()
            if self.target == "checkout" and self.failure == "incomplete":
                raw = report({"Target": "Dockerfile", "MisconfSummary": {"Failures": 1}}).encode()
            if self.target == "runner":
                if self.failure == "scanner":
                    raise subprocess.CalledProcessError(1, args, output=raw, stderr=b"private")
                raw = {"empty": b"", "invalid": b"private", "wrong": json.dumps(IMAGE).encode()}.get(self.failure, raw)
        return subprocess.CompletedProcess(args, 0, stdout=raw)

    def collect(self, expected, failure=None):
        self.scans = []
        self.archives = []
        self.target = "checkout"
        self.failure = failure
        self.summary.unlink(missing_ok=True)
        stream = io.StringIO()
        with mock.patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(self.summary), GITHUB_ACTIONS="false"), \
                mock.patch.object(subprocess, "run", side_effect=self.docker), \
                redirect_stdout(stream), redirect_stderr(stream):
            self.assertEqual(ci.main(self.root), expected)
        self.assertEqual(stream.getvalue(), "")
        self.assertNotIn("private", self.summary.read_text())
        self.assertFalse(any(path.parent.exists() for path in self.archives))
        self.assertEqual(self.scans[-1][0], "search")

    def test_private_mounts_no_native_filtering_and_reused_cache(self):
        (self.root / "trivy.yaml").write_text("severity: [CRITICAL]")
        (self.root / ".trivyignore").write_text("DS-0001")
        self.collect(0)
        self.assertEqual([t for t, _ in self.scans], list(ci.TARGETS))
        caches = set()
        for target, args in self.scans:
            self.assertIn(ci.TRIVY, args)
            self.assertIn("--license-full", args)
            self.assertIn("--disable-telemetry", args)
            self.assertEqual(args[args.index("--ignorefile") + 1], "/dev/null")
            self.assertEqual(args[args.index("--exit-code") + 1], "0")
            self.assertNotRegex(" ".join(args), r"docker\.sock|--severity|--ignore-unfixed|--skip-")
            caches.update(a for a in args if a.endswith("dst=/cache"))
            scanners = args[args.index("--scanners") + 1]
            if target == "checkout":
                self.assertIn(f"type=bind,src={self.root},dst=/checkout,readonly", args)
                self.assertEqual(scanners, "vuln,secret,misconfig,license")
            else:
                self.assertEqual(args[args.index("--input") + 1], "/image.tar")
                self.assertEqual(scanners, "vuln,secret,license")
        self.assertEqual(len(caches), 1)

    def test_checkout_uses_local_head_for_a_git_directory(self):
        (self.root / ".git").mkdir()
        head = "a" * 40
        raw = json.dumps(dict(FS, ArtifactType="repository", Metadata={"Commit": head}))
        with mock.patch.object(ci, "docker", return_value=raw), \
                mock.patch.object(subprocess, "check_output", return_value=head.encode()) as git:
            self.assertEqual(ci.scan("checkout", self.root, self.root / "cache"), [])
            git.assert_called_once_with(["git", "rev-parse", "--verify", "HEAD"],
                                        cwd=self.root, stderr=subprocess.DEVNULL)
            git.return_value = b"b" * 40
            self.assertIs(ci.scan("checkout", self.root, self.root / "cache"), ci.ScanError.REPORT)

    def test_missing_misconfigurations_are_an_operational_error(self):
        self.collect(1, "incomplete")
        summary = self.summary.read_text()
        self.assertIn("checkout | - | - | - | - | Operational error: invalid report", summary)
        for target in ("runner", "search"):
            self.assertIn(f"{target} | 0 | 0 | 0 | 0 | Pass", summary)

    def test_target_errors_do_not_stop_collection(self):
        for failure, reason in (("missing", "target preparation failed"), ("scanner", "scanner failed"),
                                ("empty", "invalid report"), ("invalid", "invalid report"),
                                ("wrong", "invalid report")):
            with self.subTest(failure=failure):
                self.collect(1, failure)
                summary = self.summary.read_text()
                self.assertIn(f"runner | - | - | - | - | Operational error: {reason}", summary)
                self.assertIn("search | 0 | 0 | 0 | 0 | Pass", summary)

    def test_inline_suppression_fails_policy(self):
        for prefix in ("tfsec", "trivy"):
            with self.subTest(prefix=prefix):
                (self.root / "Dockerfile").write_text(f"# {prefix}:ignore:DS-0001\nFROM ubuntu:latest")
                self.collect(1)
                self.assertIn("No exceptions applied", self.summary.read_text())
