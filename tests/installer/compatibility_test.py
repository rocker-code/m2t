"""Offline compatibility contract, with synthetic Magento metadata."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

LIB = Path(__file__).resolve().parents[2] / "skills/m2t-integration-tests/scripts/lib"
sys.path.insert(0, str(LIB))
import compatibility as compat
import project

CE, EE = sorted(compat.PRODUCTS)


TARGETS = {
    "2.4.7-p10": ("m247", "php83", "mariadb118", "valkey81"),
    "2.4.8-p5": ("m248", "php84", "mariadb118", "valkey81"),
    "2.4.9": ("m249", "php85", "mariadb123", "valkey9"),
}


class PolicyTest(unittest.TestCase):
    def test_all_targets(self):
        index = compat.matrix(compat.POLICY.read_bytes())
        self.assertEqual(index.keys(), TARGETS.keys())
        for pin, (profile, runner, db, cache) in TARGETS.items():
            self.assertEqual(index[pin], dict(
                schema=1, revision=1, magento=pin, profile=profile, runner=runner,
                services=dict(db=db, search="opensearch3", amqp="rabbitmq43", cache=cache)))

    def test_reject_entire_policy(self):
        data = compat.POLICY.read_bytes()
        with self.assertRaises(project.Problem) as error:
            compat.matrix(b'{"schema":1,' + data[1:])
        self.assertEqual(error.exception.code, "invalid_matrix")
        for path, value in [
            (("schema",), True), (("schema",), 2), (("revision",), 1.0),
            (("variants", "db", "mariadb118"), None), (("variants", "runner"), []),
            (("profiles", 2, "services", "db"), "valkey9"),
            (("profiles", 2, "runner"), "unknown"), (("profiles", 2, "id"), "m247"),
            (("profiles", 2, "versions"), ["2.4.9", "2.4.7-p10"]),
            (("profiles", 2, "versions"), ["2.4.9", "2.4.*"]),
            (("profiles", 2, "fixture"), "2.4.8"), (("profiles", 2, "services"), {}),
            (("profiles", 2, "composer"), []), (("profiles", 2, "digest"), "extra"),
        ]:
            policy = json.loads(data)
            parent = policy
            for part in path[:-1]:
                parent = parent[part]
            parent[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(project.Problem) as error:
                compat.matrix(json.dumps(policy).encode())
            self.assertEqual(error.exception.code, "invalid_matrix")


class ResolutionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.root / "nested/store"
        self.markers(self.app)
        self.manifest = self.app / "composer.json"
        self.lock = self.app / "composer.lock"

    def markers(self, directory):
        for marker in project.MARKERS:
            path = directory / marker
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")

    def test_selected_source(self):
        self.markers(self.root / "other")
        (self.root / ".git").mkdir()
        (self.root / ".m2t").mkdir()
        (self.root / project.CONFIG).write_text('{"version":1,"magento_root":"nested/store"}')
        self.lock.write_text('{"packages":[{"name":"magento/framework","version":"103.0.0"}]}')
        for pin, target in TARGETS.items():
            self.manifest.write_text(json.dumps(dict(name="magento/magento2ce", version=pin)))
            self.assertEqual(compat.resolve(self.app)["profile"], target[0])

    def test_product_installations(self):
        for pin in TARGETS:
            self.manifest.write_text(json.dumps(dict(name="example/app", version="1.0.0",
                                                      require={CE: pin})))
            self.assertEqual(compat.resolve(self.root)["magento"], pin)
            self.manifest.write_text('{"version":"2.4.6"}')
            for names in ([CE], [EE], [CE, EE], [EE, CE]):
                packages = [dict(name=name, version=pin) for name in names]
                self.lock.write_text(json.dumps(dict(packages=packages)))
                self.assertEqual(compat.resolve(self.root)["magento"], pin)
            self.lock.unlink()

    def resolve_offline(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and not p.is_symlink()}
        try:
            with patch("socket.socket", side_effect=AssertionError), \
                    patch("subprocess.Popen", side_effect=AssertionError), \
                    patch("os.system", side_effect=AssertionError):
                return compat.resolve(self.root)
        finally:
            after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and not p.is_symlink()}
            self.assertEqual(before, after)

    def fails(self, code):
        with self.assertRaises(project.Problem) as error:
            self.resolve_offline()
        self.assertEqual(error.exception.code, code)
        self.assertTrue(str(error.exception))
        self.assertNotIn("SECRET", str(error.exception))

    def test_coverage_and_insufficient_evidence(self):
        for version in ("2.4.7", "2.4.7-p9", "2.4.7-p11", "2.4.8-p4", "2.4.8-p6",
                        "2.4.8", "2.4.9-p1", "2.5.0"):
            self.manifest.write_text(json.dumps(dict(require={CE: version})))
            self.fails("unsupported_version")
        for requirements in ({}, {"magento/module-catalog": "2.4.9"}, {CE: "^2.4.8"},
                             {EE: ">=2.4.7-p10 <2.4.8"}, {CE: "2.4.9 || 2.4.8-p5"}):
            self.manifest.write_text(json.dumps(dict(require=requirements, version="2.4.9")))
            self.fails("ambiguous_version")

    def test_constraints(self):
        self.lock.write_text(json.dumps(dict(packages=[dict(name=EE, version="2.4.7-p10")])))
        for value in ("> 2.4.7-p9, <=2.4.7-p10", "^2.4.7", "~2.4.7", "2.4.*", "*",
                      "2.4.9 || >=2.4.7 <2.4.8", "== 2.4.7-p10"):
            self.manifest.write_text(json.dumps(dict(require={CE: value, EE: "^2.4"})))
            self.assertEqual(self.resolve_offline()["profile"], "m247")
        for value in ("2.4.7", "<2.4.7-p10", "!=2.4.7-p10", "^2.4.8", "~2.3.0", "2.3.*"):
            self.manifest.write_text(json.dumps(dict(require={CE: value, EE: "*"})))
            self.fails("conflicting_version")
        for value in (None, "", "2.4.7-p10 || SECRET", "dev-main", ">=", "2.4.7-p01"):
            self.manifest.write_text(json.dumps(dict(require={CE: value})))
            self.fails("invalid_metadata")

    def test_conflicting_evidence(self):
        self.manifest.write_text('{"name":"magento/magento2ce","version":"2.4.9"}')
        self.lock.write_text(json.dumps(dict(packages=[dict(name=CE, version="2.4.8-p5")])))
        self.fails("conflicting_version")
        self.manifest.write_text("{}")
        self.lock.write_text(json.dumps(dict(packages=[dict(name=CE, version="2.4.9"),
                                                       dict(name=EE, version="2.4.8-p5")])))
        self.fails("conflicting_version")

    def test_invalid_documents_never_fall_back(self):
        for data in (b"{", b'{"require":{},"require":{}}', b'{"require":[]}', b'{"name":NaN}', b"\xff"):
            self.manifest.write_bytes(data)
            self.fails("invalid_metadata")
        self.manifest.write_text(json.dumps(dict(require={CE: "2.4.9"})))
        for data in ("SECRET", "{}", "[]", '{"packages":null}', '{"packages":[{}]}',
                     json.dumps(dict(packages=[dict(name=CE, version="*")]))):
            self.lock.write_text(data)
            self.fails("invalid_metadata")
        self.lock.unlink()
        self.lock.symlink_to(self.manifest)
        self.fails("invalid_metadata")
        self.lock.unlink()
        self.lock.mkdir()
        self.fails("invalid_metadata")
