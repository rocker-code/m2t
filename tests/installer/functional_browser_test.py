"""Exercise the private browser boundary without a browser or daemon."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest


BIN = Path(__file__).resolve().parents[2] / "runner/bin"
DRIVER = runpy.run_path(str(BIN / "m2t-functional-browser.py"))


class BrowserBoundary(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.launcher = root / "m2t-functional-browser.py"
        self.settings = root / "m2t-functional.json"
        self.proof = root / "browser.jsonl"
        for path in (self.launcher, self.settings):
            path.write_bytes((BIN / path.name).read_bytes())
            path.chmod(0o400)

    def test_pinned_settings_and_exclusive_proof(self):
        options, proof = DRIVER["private_files"](self.launcher)
        with proof:
            self.assertEqual(options, json.loads(self.settings.read_bytes()))
            self.assertEqual(self.proof.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                DRIVER["private_files"](self.launcher)
        self.proof.unlink()
        self.proof.symlink_to(self.settings)
        with self.assertRaises(FileExistsError):
            DRIVER["private_files"](self.launcher)

    def test_unsafe_or_changed_settings_prevent_startup(self):
        for mode in (0o600, 0o444):
            self.settings.chmod(mode)
            with self.assertRaises(ValueError):
                DRIVER["private_files"](self.launcher)
        self.settings.chmod(0o600)
        self.settings.write_text("{}")
        self.settings.chmod(0o400)
        with self.assertRaises(ValueError):
            DRIVER["private_files"](self.launcher)
        self.settings.unlink()
        self.settings.symlink_to(BIN / self.settings.name)
        with self.assertRaises(OSError):
            DRIVER["private_files"](self.launcher)
        self.assertFalse(self.proof.exists())

    def test_only_canonical_commands_for_the_active_session(self):
        route = DRIVER["driver_route"]
        sid = "a" * 32
        base = "/session/" + sid
        element = "f." + "B"*32 + ".d." + "C"*32 + ".e.12"
        click = base + "/element/" + element + "/click"
        self.assertEqual(route("POST", "/session", None), ("/session", None))
        self.assertEqual(route("GET", "/status", None), ("/status", None))
        self.assertEqual(route("POST", click, sid), (click, element))
        self.assertEqual(route("DELETE", base, sid), (base, None))
        for path in ("/session/", "//session", "/status/../session", "/session/./", "/session?x",
                     base + "/../session", base + "/url#fragment", base + "/element/../click",
                     base + "/element/%2e%2e/click", base + "/goog/cdp/execute", click + "/"):
            for current in (None, sid):
                with self.subTest(path=path, current=current), self.assertRaises(ValueError):
                    route("POST", path, current)
        for method, path, current in (("GET", click, sid), ("POST", "/session", sid),
                                      ("POST", "/status", None), ("GET", "/session", None),
                                      ("POST", click, "b"*32), ("DELETE", base + "/url", sid)):
            with self.assertRaises(ValueError):
                route(method, path, current)
