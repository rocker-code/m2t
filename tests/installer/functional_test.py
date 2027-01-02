"""Correlate private native, browser and process observations before export."""
import base64
import hashlib
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import project
from image_catalog import BROWSER_VERSION


class Functional(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = root / "store"
        self.project.mkdir()
        self.directory = root / "functional-20270101T010101Z-abcdef01"
        self.directory.mkdir(mode=0o700)
        self.export = root / "report.xml"
        name = project.STOREFRONT
        self.enterContext(patch.dict(os.environ, M2T_SUITE_RUNTIME="{}"))
        self.enterContext(redirect_stdout(io.StringIO()))
        filename = f"/tmp/m2t-functional/dev/tests/acceptance/tests/functional/Magento/_generated/default/{name}Cest.php"
        cls = "Magento\\AcceptanceTest\\_default\\Backend\\" + name + "Cest"
        job = "functional-" + "b"*32
        (self.directory / "job").write_text(job)
        xml = (ROOT / f"runner/bin/{name}.xml").read_bytes()
        steps = project.guest_steps(xml, name)
        self.proof = dict(name=name, path=filename, generated="a"*64, xml=hashlib.sha256(xml).hexdigest(),
                          steps=steps)
        self.report = f'''<testsuites><testsuite name="Magento\\FunctionalTestingFramework.functional"
            tests="1" assertions="1" errors="0" failures="0" skipped="0" time="1.2">
            <testcase name="{name}" class="{cls}" file="{filename}" time="1.2" assertions="1">
            <system-out>SENTINEL</system-out></testcase></testsuite></testsuites>'''
        ready, session = "1"*64, "2"*64
        caps = dict(name="chrome", browser=BROWSER_VERSION, driver=BROWSER_VERSION)
        self.browser = [dict(caps, session=ready), dict(closed=ready), dict(caps, session=session),
                        dict(click=session, element="3"*64), dict(closed=session)]
        origin = "http://m2t.test:8080"
        detail = dict(session=session, windows=1, failed=False)
        product = origin + "/joust-duffle-bag.html"
        self.events = [
            dict(event="start", identity=cls+":"+name, generated="a"*64),
            dict(detail, event="amOnPage", args=steps[:1], url=origin + steps[0]),
            dict(detail, event="click", args=steps[1:2], url=product,
                 anchor=dict(session=session, element="3"*64, text=steps[1], href=product)),
            dict(detail, event="see", args=steps[2:], url=product, visible=1, matched=1, exact=True),
            dict(event="success"), dict(event="end", identity=cls+":"+name, assertions=1)]
        for item in self.events:
            item.update(job=job, execution=self.directory.name)

    def verify(self, status="0", target=project.STOREFRONT, hashes="a"*64+":-"):
        def lines(rows):
            return b"\n".join(json.dumps(item).encode() for item in rows)
        (self.directory / "functional.report").write_bytes(b"\n".join((
            json.dumps(self.proof).encode(), base64.b64encode(lines(self.events)), self.report.encode())))
        if self.browser is not None:
            (self.directory / "browser.jsonl").write_bytes(lines(self.browser))
        project.functional_report(self.project, self.directory, status, target, str(self.export), hashes)

    def test_success_and_no_clobber(self):
        self.verify()
        self.assertNotIn(b"SENTINEL", self.export.read_bytes())
        self.assertEqual(self.export.stat().st_mode & 0o777, 0o600)
        (self.directory / "functional.json").unlink()
        self.export.write_text("keep")
        with self.assertRaises(project.Problem) as error:
            self.verify()
        self.assertEqual(error.exception.status, 74)
        self.assertEqual(self.export.read_text(), "keep")

    def test_failure_requires_native_and_visible_mismatch(self):
        self.report = self.report.replace('failures="0"', 'failures="1"').replace(
            "</testcase>", "<failure>SENTINEL</failure></testcase>")
        self.events[3].update(failed=True, matched=0, exact=False)
        self.events[4].update(event="failure", assertion=True)
        with self.assertRaises(project.Problem):
            self.verify()
        self.verify("1")
        self.assertIn(b"<failure>", self.export.read_bytes())
        self.assertNotIn(b"SENTINEL", self.export.read_bytes())

    def test_contradictory_or_partial(self):
        for rows, index, change in (
                (self.events, 0, dict(generated="c"*64)), (self.events, 1, dict(job="peer")),
                (self.events, 2, dict(url="http://localhost/")), (self.events, 2, dict(windows=2)),
                (self.events[2], "anchor", dict(text="")), (self.events[2], "anchor", dict(text="Joust")),
                (self.events[2], "anchor", dict(href="http://m2t.test:8080/another")),
                (self.events[2], "anchor", dict(session="1"*64)), (self.browser, 3, dict(element="4"*64)),
                (self.events, 3, dict(visible=0)), (self.events, 3, dict(exact=False)),
                (self.events, 4, dict(event="error")), (self.events, 5, dict(assertions=0)),
                (self.browser, 2, dict(driver="old")), (self.browser, 3, dict(click="1"*64))):
            with patch.dict(rows[index], change), self.assertRaises(project.Problem):
                self.verify()
        for rows in (self.events, self.browser):
            original = deepcopy(rows)
            for invalid in ([], original[:2], original + original, original[:-1]):
                rows[:] = invalid
                with self.assertRaises(project.Problem):
                    self.verify()
            rows[:] = original
        with self.assertRaises(project.Problem):
            self.verify("1")
        for change in ('class="wrong', 'file="wrong', 'name="wrong'):
            original = self.report
            self.report = original.replace(change.split("=")[0]+'="', change)
            with self.assertRaises(project.Problem):
                self.verify()
            self.report = original
        self.report = "<bad"
        with self.assertRaises(project.Problem):
            self.verify()
        self.assertFalse(self.export.exists())

    def assert_no_verdict(self, expected, *args, **kwargs):
        with self.assertRaises(project.Problem) as error:
            self.verify(*args, **kwargs)
        self.assertEqual(error.exception.status, expected)
        if expected == 64:
            self.assertEqual(str(error.exception), "No matching tests ran. Check the selected functional target.")
        self.assertFalse(self.export.exists())
        self.assertFalse((self.directory / "functional.json").exists())

    def test_runner_empty_packet_needs_zero_exit_and_no_test_events(self):
        self.report = "<testsuites/>\n"
        self.browser = self.browser[:2]
        self.assert_no_verdict(78)
        self.events.clear()
        self.assert_no_verdict(64)
        self.assert_no_verdict(78, "1")
        for report in ("<testsuites>", '<testsuites tests="1"/>', "<testsuites>error</testsuites>"):
            self.report = report
            self.assert_no_verdict(78)

    def test_empty_requires_matching_generation(self):
        self.report = "<testsuites/>"
        self.events.clear()
        self.browser = self.browser[:2]
        for change in (dict(name="BagTest"), dict(path="wrong"), dict(steps=[]),
                       dict(xml="0"*64), dict(generated="bad"), dict(extra=True)):
            with self.subTest(change=change), patch.dict(self.proof, change):
                self.assert_no_verdict(78)
        for incomplete in ({}, {"name": "BagTest"}):
            with patch.dict(self.proof, incomplete, clear=True):
                self.assert_no_verdict(78)
        self.assert_no_verdict(78, hashes="a"*64 + ":" + "b"*64)
        with patch.dict(os.environ, M2T_SUITE_RUNTIME="null"):
            self.assert_no_verdict(78)

    def test_empty_project_selection_requires_the_selected_xml_digest(self):
        self.report = "<testsuites/>"
        self.events.clear()
        self.browser = self.browser[:2]
        target = "app/code/Example/Module/Test/Mftf/Test/BagTest.xml"
        source = self.project / "src" / target
        source.parent.mkdir(parents=True)
        xml = (ROOT / f"runner/bin/{project.STOREFRONT}.xml").read_bytes().replace(
            project.STOREFRONT.encode(), b"BagTest")
        source.write_bytes(xml)
        self.proof.update(name="BagTest", xml=hashlib.sha256(xml).hexdigest(),
                          path=self.proof["path"].replace(project.STOREFRONT, "BagTest"))
        with patch.dict(os.environ, M2T_MAGENTO_ROOT="src"):
            hashes = "a"*64 + ":" + self.proof["xml"]
            self.assert_no_verdict(64, target=target, hashes=hashes)
            self.assert_no_verdict(78, target=target, hashes="a"*64 + ":" + "b"*64)
            source.write_bytes(xml.replace(b"24-MB01", b"OTHER"))
            self.assert_no_verdict(78, target=target, hashes=hashes)

    def test_empty_requires_only_one_complete_readiness_session(self):
        self.events.clear()
        trace = self.browser
        self.browser = None
        self.report = "<testsuites/>"
        self.assert_no_verdict(78)
        for rows in ([], trace[:1], trace, trace[:2] + trace[3:4], trace[:2] * 2,
                     trace[:2] + [dict(denied=True)], [trace[0], trace[4]],
                     [dict(trace[0], driver="old"), trace[1]],
                     [dict(trace[0], session="bad"), dict(closed="bad")]):
            with self.subTest(rows=rows):
                self.browser = rows
                self.assert_no_verdict(78)

    def test_matching_report_and_generation_cannot_change_scratch_path(self):
        original = self.proof["path"]
        self.proof["path"] = original.replace("default/", "default/../default/")
        self.report = self.report.replace(original, self.proof["path"])
        with self.assertRaises(project.Problem):
            self.verify()

    def test_empty_and_skipped(self):
        self.events.clear()
        trace = self.browser
        for body, total in (("", "0"), ("<testcase><skipped/></testcase>", "1")):
            self.report = (f'<testsuites><testsuite name="Magento\\FunctionalTestingFramework.functional" '
                           f'tests="{total}" failures="0" errors="0" skipped="{total}">{body}</testsuite></testsuites>')
            self.browser = trace
            self.assert_no_verdict(78)
            self.browser = trace[:2]
            self.assert_no_verdict(64)
            self.report = self.report.replace('errors="0"', 'errors="0" assertions="1"')
            self.assert_no_verdict(78)

    def test_skipped_must_not_contradict_selection_or_counts(self):
        self.events.clear()
        self.browser = self.browser[:2]
        skipped = self.report.replace('skipped="0"', 'skipped="1"').replace(
            'assertions="1"', 'assertions="0"').replace('<system-out>SENTINEL</system-out>', '<skipped/>')
        self.report = skipped
        self.assert_no_verdict(64)
        prefix, case = skipped.split("<testcase ")
        for field in ("name", "class", "file", "time", "assertions"):
            with self.subTest(field=field):
                self.report = prefix + "<testcase " + case.replace(f'{field}="', f'{field}="wrong-')
                self.assert_no_verdict(78)
