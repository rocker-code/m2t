import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import runpy
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/live"))
import matrix_images as producer
import matrix_cell as cell
import matrix_gate as gate


class Producer(unittest.TestCase):
    def setUp(self):
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        self.enterContext(patch.dict(os.environ, MATRIX_SHA=sha, GITHUB_RUN_ID="42",
                                     GITHUB_EVENT_NAME="push", BUILD_ATTEMPT="1"))
        self.catalog = dict(**producer.identity(), variants={
            name: dict(**producer.metadata(name), id="sha256:" + str(i) * 64, checksum="a" * 64)
            for i, name in enumerate(producer.OWNED)})

    def validate(self, obj):
        data = json.dumps(obj).encode()
        return producer.validate(data, hashlib.sha256(data).hexdigest())

    def test_plan(self):
        plan = subprocess.check_output([sys.executable, "-B", "scripts/package_release.py"],
                                       cwd=ROOT, text=True).splitlines()
        expected = set(self.validate(self.catalog)) | self.catalog["upstream"].keys()
        self.assertEqual(sorted(expected), sorted(row.split()[0] for row in plan))
        for name, ref in self.catalog["upstream"].items():
            self.assertIn(name + " " + ref, plan)
            self.assertRegex(ref, "@sha256:[a-f0-9]{64}$")

    def test_binding(self):
        for mutate in (lambda c: c.update(buildAttempt=2), lambda c: c.update(sha="0"*40),
                       lambda c: c["variants"].pop("php84"),
                       lambda c: c["variants"].update(php85=c["variants"]["php83"]),
                       lambda c: c["upstream"].clear()):
            data = copy.deepcopy(self.catalog)
            mutate(data)
            with self.assertRaises(ValueError):
                self.validate(data)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "php85.tar").write_bytes(b"substitute")
            with self.assertRaises(ValueError):
                producer.load(Path(tmp), "php85", self.catalog["variants"]["php85"])


class Cell(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.native = runpy.run_path(str(cell.NATIVE))
        self.enterContext(redirect_stdout(StringIO()))

    def test_real_profile_resolution_and_paths(self):
        base = {"version": 1, "graphql": {}}
        (self.root / ".m2t").mkdir()
        config = self.root / ".m2t/config.json"
        for line, (version, profile, _, _) in cell.ROWS.items():
            app = self.root / ("magento-" + line)
            app.mkdir()
            (app / "composer.json").write_text(json.dumps({"name": "magento/magento2ce", "version": version}))
            (app / "composer.lock").write_text('{"packages":[],"packages-dev":[]}')
            selected = dict(base, magento_root=app.name, graphql={
                "dump": f"db/{app.name}/dump.sql", "env_template": f".m2t/templates/{app.name}/env.php.template"})
            config.write_text(json.dumps(selected))
            responses = [cell.FIXTURE, "HEAD", json.dumps(base), "M .m2t/config.json", ""]
            with patch.object(cell, "run", side_effect=responses):
                self.assertEqual(cell.fixture(self.root, line)["profile"], profile)
            with patch.object(cell, "run", side_effect=responses[:-1] + [subprocess.CalledProcessError(1, "sha256sum")]):
                with self.assertRaises(subprocess.CalledProcessError):
                    cell.fixture(self.root, line)
            manifest = app / "composer.json"
            original = manifest.read_bytes()
            manifest.write_text(json.dumps({"name": "magento/magento2ce", "version": line + "-p1"}))
            with patch.object(cell, "run", side_effect=responses), self.assertRaises(ValueError):
                cell.fixture(self.root, line)
            manifest.write_bytes(original)
            selected["graphql"]["dump"] = "db/other/dump.sql"
            config.write_text(json.dumps(selected))
            with patch.object(cell, "run", side_effect=responses), self.assertRaises(ValueError):
                cell.fixture(self.root, line)

    def test_native_reports(self):
        report = self.root / "junit.xml"
        for _, command, count, total in cell.SUITES.values():
            _, cls, method = self.native["CASES"][command]
            leaves = ""
            for i in range(count):
                name = method if count == 1 else f"{method} with data set #{i}"
                leaves += f'<testcase name="{name}" class="{cls}" assertions="{total//count}"></testcase>'
            xml = f'<testsuites><testsuite tests="{count}" assertions="{total}">{leaves}</testsuite></testsuites>'
            report.write_text(xml)
            self.native["verify"](report, command, False)
            for bad in (xml.replace("</testcase>", "<skipped/></testcase>"),
                        xml.replace(method, "other"), xml.replace('tests="', 'tests="9'),
                        xml.replace(leaves, ""), xml.replace(leaves, leaves * 2),
                        xml.replace('assertions="', 'assertions="0' + '9')):
                report.write_text(bad)
                with self.assertRaises(ValueError):
                    self.native["verify"](report, command, False)
            if count == 3:
                report.write_text(xml.replace("#2", "#0"))
                with self.assertRaises(ValueError):
                    self.native["verify"](report, command, False)
        with patch.object(sys, "argv", ["native-suites.py", str(self.root), "unit", str(report)]):
            (self.root / ".m2t").mkdir()
            (self.root / ".m2t/config.json").write_text(json.dumps({
                "magento_root": "magento-2.4.7", "graphql": {"dump": "db/magento-2.4.7/dump.sql",
                "env_template": ".m2t/templates/magento-2.4.7/env.php.template"}}))
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                self.native["main"]()

    def test_rest_control_restores_only_expected_json_and_uses_literal_method(self):
        path, cls, method = self.native["CASES"]["rest"]
        source = self.root / "magento-2.4.9" / path
        source.parent.mkdir(parents=True)
        original = method.encode() + b"\n'Customer Group already exists.',\n                $errorData['message']"
        source.write_bytes(original)
        (self.root / ".m2t").mkdir()
        (self.root / ".m2t/config.json").write_text(json.dumps({
            "magento_root": "magento-2.4.9", "graphql": {"dump": "db/magento-2.4.9/dump.sql",
            "env_template": ".m2t/templates/magento-2.4.9/env.php.template"}}))
        report = self.root / "junit.xml"

        def execute(command, check):
            self.assertEqual(command[3:], ["rest", path, "--filter", method, "--resource",
                                           "Magento_Customer::group", "--junit", report])
            self.assertEqual(source.read_bytes(), original.replace(b"already exists", b"control mismatch"))
            report.write_text(f'<testsuite><testcase name="{method}" class="{cls}" assertions="5">'
                              '<failure>REST assertion failed</failure></testcase></testsuite>')
            return subprocess.CompletedProcess(command, 1)

        argv = ["native-suites.py", str(self.root), "rest", str(report), "--fail-rest", "--matrix"]
        for interrupted in (False, True):
            report.unlink(missing_ok=True)
            state = b" M .m2t/config.json\n"
            with patch.object(sys, "argv", argv), patch.object(
                    subprocess, "check_output", side_effect=[cell.FIXTURE, state, b"", original, b'{"graphql":{}}', state]), \
                    patch.object(subprocess, "run", side_effect=KeyboardInterrupt if interrupted else execute), \
                    self.assertRaises(KeyboardInterrupt if interrupted else SystemExit) as result:
                self.native["main"]()
            if not interrupted:
                self.assertEqual(result.exception.code, 1)
                self.assertEqual(self.native["verify"](report, "rest", True), 5)
            self.assertEqual(source.read_bytes(), original)

    def test_local_soap_control_changes_only_selected_service_and_restores(self):
        path, _, method = self.native["CASES"]["soap"]
        source = self.root / "magento-2.4.9" / path
        source.parent.mkdir(parents=True)
        service = b"'service' => self::SERVICE_NAME,"
        original = service + method.encode() + service + b"function other()" + service
        source.write_bytes(original)
        (self.root / ".m2t").mkdir()
        (self.root / ".m2t/config.json").write_text(json.dumps({
            "magento_root": "magento-2.4.9", "graphql": {"dump": "db/magento-2.4.9/dump.sql",
            "env_template": ".m2t/templates/magento-2.4.9/env.php.template"}}))
        report = self.root / "soap.xml"

        def execute(command, **kwargs):
            self.assertEqual(command[3:], ["soap", path, "--filter", method, "--resource",
                                           "Magento_Customer::group", "--junit", report])
            self.assertEqual(source.read_bytes(), service + method.encode()
                             + b"'service' => 'missingGroupServiceV1',function other()" + service)
            return subprocess.CompletedProcess(command, 2, b"",
                b"SOAP WSDL unavailable. Check the sandbox service and permission.\nprivate log available\n")

        argv = ["native-suites.py", str(self.root), "soap", str(report), "--fail-soap"]
        for interrupted in (False, True):
            state = b" M .m2t/config.json\n"
            with patch.object(sys, "argv", argv), patch.object(
                    subprocess, "check_output", side_effect=[cell.FIXTURE, state, b"", original, b'{"graphql":{}}', state]), \
                    patch.object(subprocess, "run", side_effect=KeyboardInterrupt if interrupted else execute), \
                    self.assertRaises(KeyboardInterrupt if interrupted else SystemExit):
                self.native["main"]()
            self.assertEqual(source.read_bytes(), original)
        with patch.object(sys, "argv", argv + ["--matrix"]), patch.object(subprocess, "run") as invoke, \
                self.assertRaises(SystemExit):
            self.native["main"]()
        invoke.assert_not_called()

    def test_static_control_requires_exact_failure_and_restores_even_on_interrupt(self):
        path, cls, method = self.native["CASES"]["static"]
        source = self.root / "magento-2.4.9" / path
        source.parent.mkdir(parents=True)
        original = b"<?php\ndeclare(strict_types=1);\n"
        source.write_bytes(original)
        (self.root / ".m2t").mkdir()
        (self.root / ".m2t/config.json").write_text(json.dumps({
            "magento_root": "magento-2.4.9", "graphql": {"dump": "db/magento-2.4.9/dump.sql",
            "env_template": ".m2t/templates/magento-2.4.9/env.php.template"}}))
        report = self.root.parent / (self.root.name + ".xml")
        self.addCleanup(report.unlink, missing_ok=True)

        def execute(command, check):
            self.assertNotIn("--filter", command)
            self.assertEqual(command[-1], path)
            self.assertNotIn(b"strict_types", source.read_bytes())
            report.write_text(f'<testsuite><testcase name="{method}" class="{cls}" assertions="1">'
                              '<failure>Following files are missing strict type declaration:\n'
                              f'/app/src/{path}\n</failure></testcase></testsuite>')
            return subprocess.CompletedProcess(command, 1)

        argv = ["native-suites.py", str(self.root), "static", str(report), "--fail-static"]
        for interrupted in (False, True):
            report.unlink(missing_ok=True)
            state = b" M .m2t/config.json\n"
            with patch.object(sys, "argv", argv), patch.object(
                    subprocess, "check_output", side_effect=[cell.FIXTURE, state, b"", state]), \
                    patch.object(subprocess, "run", side_effect=KeyboardInterrupt if interrupted else execute):
                if interrupted:
                    with self.assertRaises(KeyboardInterrupt):
                        self.native["main"]()
                else:
                    self.native["main"]()
                    report.write_text(report.read_text().replace(path, "another.php"))
                    with self.assertRaises(ValueError):
                        self.native["verify"](report, "static", True)
            self.assertEqual(source.read_bytes(), original)

    def test_timeout_and_exercise_scope(self):
        self.assertEqual(cell.native([sys.executable, "-c", "import time;time.sleep(10)"],
                                     self.root / "timeout", .05), 124)
        with patch.dict(os.environ, GITHUB_EVENT_NAME="workflow_dispatch", MATRIX_EXERCISE="true",
                        GITHUB_REF="refs/heads/issue-122-matrix"):
            self.assertTrue(cell.exercise("2.4.9", "unit", 1))
            self.assertFalse(cell.exercise("2.4.9", "unit", 2))
            os.environ["GITHUB_REF"] = "refs/heads/main"
            self.assertFalse(cell.exercise("2.4.9", "unit", 1))

    def test_missing_executor_auth_stops_before_native(self):
        checker = ROOT / "skills/m2t-integration-tests/scripts/lib/composer_credentials.py"
        result = subprocess.run([sys.executable, "-I", checker, "check"],
                                env={"HOME": str(self.root)}, capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", b""))

    def test_only_functional_child_excludes_host_browser_and_tool_settings(self):
        # Exercise the actual cell -> native -> child boundary without provisioning.
        probe = self.root / "probe.py"
        probe.write_text('''import os, sys
from pathlib import Path
root, command = sys.argv[1:3]
assert Path(os.environ["HOME"]) == Path(root).parent / "home"
assert os.environ["PATH"] and os.environ["GIT_TERMINAL_PROMPT"] == "0"
assert os.environ["DOCKER_DEFAULT_PLATFORM"] == "linux/amd64"
assert os.environ["GITHUB_ACTIONS"] == "true" and os.environ["GITHUB_RUN_ID"] == "10"
assert os.environ["MATRIX_SHA"] == "a"*40
if command == "functional":
    assert os.environ["LC_ALL"] == "C.UTF-8"
    for key in ("SELENIUM_JAR_PATH", "CHROMEDRIVER_DIR", "CHROME_BIN", "BROWSER",
                "WEBDRIVER_HOST", "MFTF_CONFIG", "HTTPS_PROXY", "GITHUB_TOKEN", "UNRELATED_TOOL"):
        assert key not in os.environ
else:
    assert "SELENIUM_JAR_PATH" in os.environ
sys.exit(73)
''')
        (self.root / "catalog.json").write_text("{}")
        ambient = dict(SELENIUM_JAR_PATH="/usr/share/java/selenium-server.jar", CHROME_BIN="synthetic",
                       CHROMEDRIVER_DIR="synthetic", BROWSER="synthetic", WEBDRIVER_HOST="synthetic",
                       MFTF_CONFIG="synthetic", HTTPS_PROXY="synthetic", UNRELATED_TOOL="synthetic")
        for suite in ("functional", "unit"):
            work = self.root / suite
            with self.subTest(suite=suite), patch.dict(
                    os.environ, ambient, clear=True, PATH=os.environ["PATH"], DOCKER_DEFAULT_PLATFORM="linux/amd64",
                    GITHUB_ACTIONS="true", GITHUB_TOKEN="synthetic", GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="1",
                    MATRIX_SHA="a"*40, CATALOG="b"*64, BUILD_ATTEMPT="1"), \
                    patch.object(cell, "run", return_value=""), patch.object(cell, "validate", return_value={
                        "opensearch3": {"id": "id"}}), patch.object(cell, "initialize"), \
                    patch.object(cell, "identities"), patch.object(cell, "inspect", return_value="id"), \
                    patch.object(cell, "NATIVE", probe):
                self.assertEqual(cell.cell(work, self.root, "2.4.7", suite), 73)
                self.assertTrue(ambient.items() <= os.environ.items())
                self.assertFalse((work / "active").exists())

    def test_runtime_identity_rejected_before_cli(self):
        selection = {"runner": "php83"}
        fake = {"Id": "sha256:"+"a"*64, "Os": "linux", "Architecture": "amd64",
                "Config": {"Labels": producer.metadata("php84")["labels"]}}
        with patch.object(cell.images, "inspect", return_value=fake), self.assertRaises(ValueError):
            cell.identities(selection, "unit", {"php83": {"id": fake["Id"]}})

    def test_cli_failure_cannot_be_overridden_by_valid_xml(self):
        report = self.root / "native.xml"
        path, cls, method = self.native["CASES"]["unit"]
        source = self.root / "magento-2.4.9" / path
        source.parent.mkdir(parents=True)
        source.write_text("test")
        (self.root / ".m2t").mkdir()
        (self.root / ".m2t/config.json").write_text(json.dumps({
            "magento_root": "magento-2.4.9", "graphql": {"dump": "db/magento-2.4.9/dump.sql",
            "env_template": ".m2t/templates/magento-2.4.9/env.php.template"}}))

        def fail(*args, **kwargs):
            report.write_text(f'<testsuite><testcase name="{method}" class="{cls}" assertions="2"/></testsuite>')
            return subprocess.CompletedProcess([], 73)

        with patch.object(sys, "argv", ["native-suites.py", str(self.root), "unit", str(report), "--matrix"]), \
                patch.object(subprocess, "run", side_effect=fail), self.assertRaises(SystemExit) as caught:
            self.native["main"]()
        self.assertEqual(caught.exception.code, 73)

    def test_teardown_is_scoped(self):
        with patch.object(cell, "run") as run:
            cell.cleanup(self.root, "unit", "unused")
            cell.cleanup(self.root, "static", "unused")
            run.assert_not_called()
            cell.cleanup(self.root, "graphql", "own")
            for call, mode in zip(run.call_args_list, ("--dry-run", "--yes"), strict=True):
                self.assertEqual(call.args[2:], (self.root, "down", "--scope", "graphql",
                                                 "--sandbox-id", "own", mode))

    def test_runtime_mismatch_rejects_the_cell_with_expected_versions(self):
        for suite in ("static", "rest", "soap", "functional"):
            with self.subTest(suite=suite):
                self.runtime_mismatch(suite)

    def runtime_mismatch(self, suite):
        work = self.root / suite
        (self.root / "catalog.json").write_text("{}")

        def native(args, log, *, suite):
            (work / "native.xml").touch()
            directory = work / f"home/.local/state/m2t/executions/{suite}-test"
            directory.mkdir(parents=True)
            (directory / "result").write_text(f"execution={suite}-test\nstatus=0\nphase=complete\nlog={directory}/output.log\n")
            (directory / "output.log").write_text("m2t: PHP 8.3.1 Composer 2.10.3 Magento 2.4.9 PHPUnit 12.5.14\n"
                "m2t: SOAP adapter verified; protected schema denied (salesOrderRepositoryV1, 401)")
            return 0

        with patch.dict(os.environ, GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="1",
                        MATRIX_SHA="a"*40, CATALOG="b"*64, BUILD_ATTEMPT="1"), \
                patch.object(cell, "run", return_value=""), patch.object(cell, "validate", return_value={
                    "opensearch3": {"id": "id"}}), patch.object(cell, "initialize", return_value={}), \
                patch.object(cell, "fixture", return_value={}), \
                patch.object(cell, "static_receipt" if suite == "static" else "api_receipt"), \
                patch.object(cell, "guest_receipt"), \
                patch.object(cell, "identities"), patch.object(cell, "inspect", return_value="id"), \
                patch.object(cell.time, "time_ns", return_value=1), \
                patch.object(cell, "native", side_effect=native), redirect_stdout(StringIO()) as output:
            self.assertEqual(cell.cell(work, self.root, "2.4.9", suite), 1)
            self.assertIn("expected Magento 2.4.9, PHP 8.5", output.getvalue())
            if suite == "functional":
                self.assertIn("MFTF 6.0.1, Chromium and ChromeDriver 156.0.8078.149", output.getvalue())
            result = json.loads((work / "result.json").read_bytes())
            self.assertEqual((result["status"], result["executed"]), ("error", 0))
            self.assertFalse((work / "active").exists())

    def test_rest_cleanup_retry_requires_matching_job_and_root(self):
        root = self.root / "fixture"
        directory = self.root / "home/.local/state/m2t/executions/rest-20270101T000000Z-01234567"
        directory.mkdir(parents=True)
        (self.root / "active").write_text("matrix-125")
        (directory / "selection").write_bytes(b"\0".join((directory.name.encode(), os.fsencode(root), b"1", b"")))
        job = "rest-" + "a"*32
        (directory / "job").write_text(job)
        with patch.object(cell, "run") as run:
            with self.assertRaises(ValueError):
                cell.cleanup(root, "rest", "matrix-126")
            with self.assertRaises(ValueError):
                cell.cleanup(self.root / "peer", "rest", "matrix-125")
            run.assert_not_called()
            with self.assertRaises(FileNotFoundError):
                cell.cleanup(root, "rest", "matrix-125")
            run.assert_called_once_with("timeout", "-k", "5", "120", sys.executable, "-I",
                                        ROOT / "skills/m2t-integration-tests/scripts/lib/lifecycle_cli.py",
                                        "dispose-rest", "--state", directory.parent.parent,
                                        "--worktree", root, "--scope", "graphql",
                                        "--job", job, "--execution", directory.name, timeout=135)
            run.side_effect = lambda *args, **kwargs: (directory / "disposed").write_text(job)
            cell.cleanup(root, "rest", "matrix-125")
            (directory / "disposed").write_text(job)
            cell.cleanup(root, "rest", "matrix-125")
            self.assertEqual(run.call_count, 2)

    def test_rest_control_is_local_only(self):
        for event, suite in [("push", "rest"), ("local", "static")]:
            with patch.dict(os.environ, GITHUB_EVENT_NAME=event), self.assertRaises(ValueError):
                cell.cell(self.root, self.root, "2.4.9", suite, fail_rest=True)
        for event, suite in [("push", "functional"), ("local", "rest")]:
            with patch.dict(os.environ, GITHUB_EVENT_NAME=event), self.assertRaises(ValueError):
                cell.cell(self.root, self.root, "2.4.9", suite, fail_functional=True)

    def test_functional_replay_requires_matching_native_and_exported_counts_and_duration(self):
        exported = self.root / "native.xml"
        counts = 'tests="1" failures="0" assertions="1" skipped="0" errors="0"'
        leaf = 'class="GuestCest" name="Guest" assertions="1" time="2.0"'
        exported.write_text(f'<testsuite {counts}><testcase {leaf}/></testsuite>')
        report = (f'<testsuites><testsuite {counts} name="Magento\\FunctionalTestingFramework.functional" '
                  f'useless="0" time="2.0"><testcase {leaf} file="guest.php"/></testsuite></testsuites>')
        args = exported, "guest.php", "GuestCest", "Guest", 0
        cell.guest_reports(report, *args)
        for bad in (report.replace('errors="0"', 'errors="1"'), report.replace("2.0", "3.0"),
                    report.replace("guest.php", "other.php"), report.replace("/></testsuite>", "><error/></testcase></testsuite>")):
            with self.assertRaises(ValueError):
                cell.guest_reports(bad, *args)

    def test_rest_receipt_binds_cleanup_and_control_to_actual_failure(self):
        target, _, method = self.native["CASES"]["rest"]
        source = self.root / "fixture/magento-2.4.9" / target
        source.parent.mkdir(parents=True)
        source.write_text(method + "\n'Customer Group already exists.',\n                $errorData['message']")
        directory = self.root / "execution"
        directory.mkdir()
        (self.root / "active").write_text("current")
        (directory / "disposed").write_text("peer")
        (directory / "native.xml").write_text("<testsuite><failure>other failure</failure></testsuite>")
        args = (directory, self.root / "home", "2.4.9", {}, 1, "current", True, "rest")
        with patch.object(cell, "api_job", return_value="selected"), patch.object(cell, "digest") as digest:
            with self.assertRaises(ValueError):
                cell.api_receipt(*args)
            digest.assert_not_called()
            (directory / "disposed").write_text("selected")
            with self.assertRaises(ValueError):
                cell.api_receipt(*args)
            self.assertTrue(digest.called)

    def test_soap_recovery_rejects_rest_job_and_mismatched_exchange(self):
        root = self.root / "fixture"
        directory = self.root / "home/.local/state/m2t/executions/soap-20270101T000000Z-01234567"
        directory.mkdir(parents=True)
        (self.root / "active").write_text("current")
        (directory / "selection").write_bytes(b"\0".join((directory.name.encode(), os.fsencode(root), b"1", b"")))
        (directory / "job").write_text("rest-" + "a"*32)
        with patch.object(cell, "run") as run:
            with self.assertRaises(ValueError):
                cell.cleanup(root, "soap", "current")
            run.assert_not_called()
            job = "soap-" + "a"*32
            (directory / "job").write_text(job)
            run.side_effect = lambda *args, **kwargs: (directory / "disposed").write_text(job)
            cell.cleanup(root, "soap", "current")
            self.assertIn("dispose-soap", run.call_args.args)
        (directory / "soap.json").write_text(json.dumps({"exchanges": [
            {"job": job, "wsdl": "b"*64, "operation": "customerGroupRepositoryV1Get"}]}))
        with patch.object(cell, "digest"), self.assertRaises(ValueError):
            cell.api_receipt(directory, self.root / "home", "2.4.9", {}, 0, "current", False, "soap")

    def test_failure_preserved_through_cleanup_and_redacted(self):
        work = self.root / "cell"
        with patch.dict(os.environ, GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="1", BUILD_ATTEMPT="1",
                        MATRIX_SHA="a"*40, CATALOG="b"*64, COMPOSER_AUTH="synthetic-secret"), \
                patch.object(cell, "run", return_value=""), patch.object(cell, "validate", return_value={
                    "opensearch3": {"id": "id"}}), patch.object(cell, "initialize"), \
                patch.object(cell, "identities"), patch.object(cell, "inspect", return_value="id"), \
                patch.object(cell, "cleanup", side_effect=RuntimeError("synthetic-secret")), \
                patch.object(cell, "native", return_value=78), redirect_stdout(StringIO()) as output:
            (self.root / "catalog.json").write_text("{}")
            self.assertEqual(cell.cell(work, self.root, "2.4.7", "integration"), 78)
            self.assertNotIn("COMPOSER_AUTH", os.environ)
            self.assertTrue((work / "active").exists())
            self.assertNotIn("synthetic-secret", output.getvalue() + (work / "result.json").read_text())
            self.assertFalse((work / "home/.composer/auth.json").exists())
            with patch.object(cell, "cleanup") as cleanup:
                cell.cell(work, self.root, "2.4.7", "integration", True)
                cleanup.assert_called_once_with(work / "fixture", "integration", "matrix-10-1-2.4.7-integration")
            self.assertFalse((work / "active").exists())


class Gate(unittest.TestCase):
    def setUp(self):
        self.binding = dict(schema=1, sha="a"*40, runId=42, buildAttempt=1, catalog="b"*64)
        self.job = dict(name="Magento 2.4.9 — Unit Tests", run_attempt=1, run_id=42, head_sha="a"*40,
                        status="completed", conclusion="success", started_at="2026-12-30T01:00:00Z",
                        completed_at="2026-12-30T01:30:00Z")
        image = "sha256:" + "e"*64
        self.catalog = {"php85": {"id": image}}
        self.record = dict(**self.binding, line="2.4.9", suite="unit", fixture=cell.FIXTURE, attempt=1,
                           magento="2.4.9", timestamp="2026-12-30T01:20:00Z", executed=1, assertions=2,
                           status="passed", runUrl=cell.RUNS + "42", runtime=dict(
                               php="8.5.14", composer="2.10.3", profile="m249", phpunit="12.5.14",
                               images=dict(runner=image), services={}))

    def state(self, job, record):
        with patch.object(gate, "artifact", return_value=json.dumps(record).encode()):
            return gate.evidence(job, [], "2.4.9", "unit", self.catalog, self.binding)[0]

    def test_twenty_one_jobs_and_independent_static_runtime_checks(self):
        workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.assertEqual(len(gate.CELLS), 21)
        self.assertEqual(set(cell.SUITES), {"unit", "integration", "graphql", "static", "rest", "soap", "functional"})
        for key, (label, *_) in cell.SUITES.items():
            self.assertEqual(workflow.count(f"{{id: {key}, label: {label}}}"), 1)
        states = []
        for line, (version, profile, runner, phpunit) in cell.ROWS.items():
            name = f"Magento {line} — Static Tests"
            self.assertEqual(gate.CELLS[name], (line, "static"))
            job = dict(self.job, name=name)
            runtime = dict(self.record["runtime"], php=f"8.{runner[-1]}.1", profile=profile, phpunit=phpunit)
            catalog = {runner: self.catalog["php85"]}
            record = dict(self.record, suite="static", assertions=1, line=line, magento=version, runtime=runtime)
            self.assertEqual(gate.check(record, line, "static", job, catalog, self.binding), "passed")
            if line == "2.4.8":
                runtime["php"] = "8.5.1"
            with patch.object(gate, "artifact", return_value=json.dumps(record).encode()):
                states.append(gate.evidence(job, [], line, "static", catalog, self.binding)[0])
            with self.assertRaises(ValueError):
                gate.check(record, line, "static", dict(job, run_attempt=2), catalog, self.binding)
        self.assertEqual(states, ["passed", "unavailable", "passed"])

    def test_independent_api_grants_counts_runtime_and_replay(self):
        for suite, count in (("rest", 6), ("soap", 4), ("functional", 1)):
            with self.subTest(suite=suite):
                self.api_checks(suite, count)

    def api_checks(self, suite, count):
        states = []
        for line, (version, profile, runner, phpunit) in cell.ROWS.items():
            name = f"Magento {line} — {cell.SUITES[suite][0]} Tests"
            self.assertEqual(gate.CELLS[name], (line, suite))
            job = dict(self.job, name=name)
            services = dict(db="12.3.4" if profile == "m249" else "11.8.10", amqp="4.3.9",
                            search="3.10.0", cache="9.2.2" if profile == "m249" else "8.1.13")
            ids = {key: "sha256:" + str(i)*64 for i, key in enumerate([*services, "runner"])}
            catalog = {runner: {"id": ids["runner"]}, "opensearch3": {"id": ids["search"]}}
            runtime = dict(self.record["runtime"], php=f"8.{runner[-1]}.1", profile=profile, phpunit=phpunit,
                           services=services, images=ids)
            if suite == "functional":
                runtime["functional"] = cell.guest_runtime(line, cell.GUEST_CONFIG)
            record = dict(self.record, suite=suite, assertions=count, line=line, magento=version, runtime=runtime)
            self.assertEqual(gate.check(record, line, suite, job, catalog, self.binding), "passed")
            if suite == "functional":
                guest = runtime["functional"]
                for bad in [None, {}, dict(guest, extra="secret"), *[dict(guest, **{k: "wrong"}) for k in guest]]:
                    with self.assertRaises(ValueError):
                        gate.check(dict(record, runtime=dict(runtime, functional=bad)), line, suite,
                                   job, catalog, self.binding)
            self.assertEqual(gate.check(dict(record, assertions=max(1, count-1), status="failed"), line, suite,
                                        dict(job, conclusion="failure"), catalog, self.binding), "failed")
            with self.assertRaises(ValueError):
                gate.check(record, line, suite, dict(job, run_attempt=2), catalog, self.binding)
            with self.assertRaises(ValueError):
                gate.check(dict(record, assertions=count-1), line, suite, job, catalog, self.binding)
            with self.assertRaises(ValueError):
                gate.check(dict(record, runtime=dict(runtime, services={})), line, suite, job, catalog, self.binding)
            if line == "2.4.8":
                runtime["php"] = "8.5.1"
            with patch.object(gate, "artifact", return_value=json.dumps(record).encode()):
                states.append(gate.evidence(job, [], line, suite, catalog, self.binding)[0])
        self.assertEqual(states, ["passed", "unavailable", "passed"])

    def test_evidence_is_bound_and_allowlisted(self):
        self.assertEqual(self.state(self.job, self.record), "passed")
        for key, value in (("runId", 3), ("attempt", 2), ("buildAttempt", 2), ("catalog", "0"*64),
                           ("sha", "c"*40), ("magento", "2.4.7-p10"), ("magento", "2.4.9-p1"), ("executed", True),
                           ("timestamp", "2025-01-01T00:00:00Z"), ("text", "<script>"), ("runtime", None),
                           ("runtime", dict(self.record["runtime"], php="8.4.29")),
                           ("runtime", dict(self.record["runtime"], images={"runner": "sha256:"+"f"*64})),
                           ("runUrl", "https://example.invalid")):
            with self.subTest(key=key):
                self.assertEqual(self.state(self.job, dict(self.record, **{key: value})), "unavailable")
        failed = dict(self.job, conclusion="failure")
        self.assertEqual(self.state(failed, self.record), "unavailable")
        self.assertEqual(self.state(failed, dict(self.record, status="failed", assertions=1)), "failed")
        self.assertEqual(self.state(failed, dict(self.record, status="error", runtime=None, magento=None,
                                                executed=0, assertions=0)), "error")

    def test_retry_and_cancellation(self):
        first = dict(jobs=[self.job, dict(self.job, name="test")], total_count=2)
        cancelled = dict(self.job, run_attempt=2, conclusion="cancelled")
        retry = dict(jobs=[cancelled], total_count=1)
        only_gate = dict(jobs=[dict(self.job, run_attempt=3, name="Magento compatibility")], total_count=1)
        with patch.object(gate, "read", side_effect=[first, retry, only_gate]):
            latest = gate.inventory(42, 3, "a"*40)
        self.assertEqual(latest["test"]["run_attempt"], 1)
        self.assertEqual(self.state(latest[self.job["name"]], self.record), "cancelled")
        self.assertEqual(self.state(dict(self.job, status="in_progress", conclusion=None), {}), "running")
        self.assertEqual(self.state(None, {}), "unavailable")
        with patch.object(gate, "read", return_value=dict(jobs=[self.job]*2, total_count=2)):
            with self.assertRaises(ValueError):
                gate.inventory(42, 1, "a"*40)
        with patch.object(gate, "read", return_value=dict(jobs=[self.job], total_count=2)):
            with self.assertRaises(ValueError):
                gate.inventory(42, 1, "a"*40)

    def test_copied_successes_in_partial_retry_inventory(self):
        # Actions run 52676149836, attempt 2: new check IDs for completed
        # peers and producer, with unchanged original runner and times.
        first = dict(self.job, id=10, runner_id=31, created_at="2026-12-30T00:59:59Z")
        producer = dict(first, name="test", id=11, runner_id=32)
        copied = dict(first, id=20, run_attempt=2, created_at="2026-12-30T02:00:00Z")
        build = dict(copied, name="test", id=21, runner_id=32)
        for changes, expected in (({}, 1), (dict(conclusion="cancelled"), 2),
                                  (dict(conclusion="skipped"), 2), (dict(runner_id=33), 2),
                                  (dict(started_at="2026-12-30T02:00:01Z",
                                        completed_at="2026-12-30T02:03:00Z"), 2)):
            pages = [dict(jobs=[first, producer], total_count=2),
                     dict(jobs=[dict(copied, **changes), build], total_count=2)]
            with patch.object(gate, "read", side_effect=pages):
                latest = gate.inventory(42, 2, "a"*40)
            self.assertEqual(latest["test"]["run_attempt"], 1)
            self.assertEqual(latest[first["name"]]["run_attempt"], expected)

    def test_gate_and_report_share_authoritative_build(self):
        context = dict(schema=1, runId=42, sha="a"*40, event="push")
        first = dict(self.job, runner_id=1)
        producer = dict(first, name="test")
        copied = dict(producer, run_attempt=2, created_at="2026-12-30T02:00:00Z")
        raw = b"catalog"
        checksum = hashlib.sha256(raw).hexdigest()
        record = json.dumps(dict(self.record, catalog=checksum)).encode()
        for retry, expected in [([copied], "passed"), ([dict(copied, runner_id=2)], "unavailable"),
                                ([dict(copied, conclusion="skipped")], "unavailable"),
                                ([dict(copied, name=first["name"], conclusion="cancelled")], "cancelled")]:
            pages = [dict(jobs=[first, producer], total_count=2), dict(jobs=retry, total_count=1),
                     dict(artifacts=[], total_count=0)]
            with patch.object(gate, "artifact", side_effect=[raw, record]), \
                    patch.object(gate, "validate", return_value=self.catalog):
                state, checked = gate.results(context, 2, fetch=unittest.mock.Mock(side_effect=pages))[first["name"]]
            self.assertEqual(state, expected)
            self.assertEqual(checked is not None, expected == "passed")
            repo = dict(full_name=gate.REPO)
            meta = dict(repository=repo, head_repository=repo, path=".github/workflows/runner-image.yml",
                        event="push", head_branch="main", head_sha=first["head_sha"], id=42, run_attempt=2)
            with patch.object(gate, "identity", return_value=dict(context, buildAttempt=1)), \
                    patch.dict(os.environ, GITHUB_RUN_ATTEMPT="2", CATALOG=checksum), \
                    patch.object(gate, "read", side_effect=[meta, *pages]), \
                    patch.object(gate, "artifact", side_effect=[raw, record]), \
                    patch.object(gate, "validate", return_value=self.catalog):
                self.assertEqual(gate.reconcile()[first["name"]], expected)

    def test_absent_duplicate_expired(self):
        item = dict(name="magento-v1-42-1-2.4.9-unit", expired=True,
                    workflow_run=dict(id=42, head_sha="a"*40))
        for items in ([], [item], [item, item]):
            self.assertEqual(gate.evidence(self.job, items, "2.4.9", "unit",
                                           self.catalog, self.binding), ("unavailable", None))

    def test_artifact_origin_digest_and_retry(self):
        data = BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("result.json", json.dumps(self.record))
        raw = data.getvalue()
        item = dict(id=99, name="magento-v1-42-1-2.4.9-unit", expired=False,
                    created_at=self.record["timestamp"], expires_at="2099-01-01T00:00:00Z",
                    workflow_run=dict(id=42, head_sha=self.job["head_sha"]),
                    digest="sha256:" + hashlib.sha256(raw).hexdigest(), size_in_bytes=len(raw))
        for change, state in (({}, "passed"), (dict(digest="sha256:"+"0"*64), "unavailable"),
                              (dict(created_at="2025-01-01T01:10:00Z"), "unavailable"),
                              (dict(workflow_run=dict(id=43)), "unavailable")):
            with patch.object(gate, "read", return_value=BytesIO(raw)):
                self.assertEqual(gate.evidence(self.job, [dict(item, **change)], "2.4.9", "unit",
                                               self.catalog, self.binding)[0], state)
        newer = dict(self.job, run_attempt=2)
        self.assertEqual(self.state(newer, self.record), "unavailable")
        self.assertEqual(self.state(newer, dict(self.record, attempt=2)), "passed")
