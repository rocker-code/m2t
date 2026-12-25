"""Pure protocol tests; real public SQL/privileges/output are in live/db-sql.py."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import io
from contextlib import redirect_stderr
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/m2t-integration-tests/scripts/lib"))
import database_sql as sql
import database_provision as db
import environment


class SQLTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name)
        root = self.state / "project"
        root.mkdir()
        (root / "composer.json").write_text("{}")
        self.expected = environment.identity(root, "integration", "")
        self.path = environment.ensure(self.state, self.expected)
        self.infra = {"path": str(self.state), "namespace": "a" * 64}
        self.host = {"version": 2, "environment": self.expected, "state": "ready",
                     "infrastructure": self.infra["namespace"], "token": "b" * 64, "password": "c" * 64}
        db.atomic_json(self.path / "database.json", self.host)
        db.atomic_json(self.state / "catalog.json", {
            "version": 2, "namespace": self.infra["namespace"], "state": "ready", "token": "d" * 64,
        })
        self.grants = [
            "GRANT USAGE ON *.* TO `user`@`%`",
            "GRANT ALL PRIVILEGES ON `" + self.expected["database"].replace("_", "\\_") + "`.* TO `user`@`%`",
        ]
        self.queries = []
        self.comment = "m2t-v2:" + self.expected["digest"] + ":" + self.host["token"]
        self.catalog = {
            "environment_id": self.expected["digest"], "token": self.host["token"],
            "identity": sql.operation.encoded(self.expected["identity"]),
            "database": self.expected["database"], "account": self.expected["account"], "state": "ready",
        }
        self.account = "%:mysql_native_password:" + db.password_hash(self.host["password"])
        self.activity = "0"
        self.operation = None

    def query(self, query):
        self.queries.append(query)
        if "SCHEMA_COMMENT" in query:
            comment = ("m2t-v2:" + self.infra["namespace"] + ":" + "d" * 64
                       if db.literal(db.CATALOG) in query else self.comment)
            return json.dumps({"comment": comment})
        if "mysql.user" in query:
            return self.account
        if "SHOW GRANTS" in query:
            return "\n".join(self.grants)
        if "information_schema.TABLES" in query:
            return "1" if self.operation is not None else "0"
        if "SELECT document" in query:
            return json.dumps(self.operation)
        if "PROCESSLIST" in query:
            return self.activity
        if "JSON_OBJECT('environment_id'" in query:
            return json.dumps(self.catalog)
        raise AssertionError(query)

    def verify(self):
        with patch.object(sql.shared, "existing", return_value=self.infra), \
                patch.object(db.Admin, "query", side_effect=self.query), \
                patch.object(sql.runtime_environment, "verify"), \
                patch.object(sql.integration, "selected_runtime", return_value=None), \
                patch.object(sql.shared, "docker", return_value=""):
            return sql.verify(self.state, self.expected)

    def test_fixed_queries_only_no_caller_or_mutation(self):
        self.verify()
        verifier = sql.Verifier(self.infra, self.expected)
        for query in ("SELECT sentinel-secret", "GRANT ALL ON *.* TO 'x'", "DROP DATABASE x",
                      "SELECT * FROM mysql.user", "CALL repair()", "\\! touch /tmp/bad"):
            with self.assertRaises(ValueError):
                verifier.query(query)
        self.assertTrue(self.queries)
        self.assertTrue(all(q.startswith(("SELECT ", "SHOW GRANTS ")) for q in self.queries))

    def test_original_extra_schema_global_role_wildcard_and_grant_option_denials(self):
        valid = list(self.grants)
        bad = ("GRANT SELECT ON *.* TO `user`@`%`",
               "GRANT ALL PRIVILEGES ON `other`.* TO `user`@`%`",
               "GRANT `writer`@`%` TO `user`@`%`")
        for grant in bad:
            self.grants = valid + [grant]
            with self.assertRaises(ValueError):
                self.verify()
        for grant in (valid[1].replace("\\_", "_"), valid[1] + " WITH GRANT OPTION"):
            self.grants = [valid[0], grant]
            with self.assertRaises(ValueError):
                self.verify()

    def test_changed_auth_host_variant_catalog_and_marker_refused(self):
        old = self.account
        for account in (old + "\nlocalhost:mysql_native_password:other", "%:mysql_native_password:foreign"):
            self.account = account
            with self.assertRaises(ValueError):
                self.verify()
        self.account = old
        self.catalog["token"] = "e" * 64
        with self.assertRaises(ValueError):
            self.verify()
        self.catalog["token"] = self.host["token"]
        for comment in ("", "foreign", None):
            self.comment = comment
            with self.assertRaises(ValueError):
                self.verify()

    def test_pending_deletion_no_repair_and_no_backing_writes(self):
        for name in ("database-deletion.json", "lifecycle-deletion.json"):
            (self.path / name).write_text("{}")
            before = {p.name: p.read_bytes() for p in self.path.iterdir() if p.is_file()}
            with self.assertRaises(ValueError):
                self.verify()
            self.assertEqual(before, {p.name: p.read_bytes() for p in self.path.iterdir() if p.is_file()})
            (self.path / name).unlink()
        self.activity = "1"
        with self.assertRaises(BlockingIOError):
            self.verify()
        (self.path / "database.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_pending_journal_never_reconciled(self):
        value = {"version": 1, "environment": self.expected["digest"], "owner": self.host["token"],
                 "invocation": "run-20261125T000000Z-12345678", "runtime": "e" * 64,
                 "image": "sha256:" + "f" * 64, "nonce": "1" * 64, "state": "authorized"}
        self.operation = value
        db.atomic_json(self.path / "database-operation.json", value)
        with self.assertRaises(ValueError):
            self.verify()
        self.assertEqual(json.loads((self.path / "database-operation.json").read_text()), value)

    def test_missing_catalog_and_unverifiable_runtime_refuse_without_writes(self):
        (self.state / "catalog.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()
        self.assertFalse((self.state / "catalog.json").exists())
        with patch.object(sql.environment, "identity", return_value=self.expected), \
                patch.object(sql, "verify", side_effect=RuntimeError("root-secret catalog-secret owner-secret")), \
                patch.object(sys, "argv", ["database_sql", "--state", str(self.state),
                                           "--worktree", str(self.state), "--scope", "integration",
                                           "--environment", self.expected["digest"]]):
            output = io.StringIO()
            with redirect_stderr(output):
                self.assertEqual(sql.main(), 78)
            self.assertNotIn("root-secret", output.getvalue())
            self.assertNotIn("catalog-secret", output.getvalue())
            self.assertNotIn("owner-secret", output.getvalue())

    def test_identity_cannot_move_to_another_scope_after_shell_locks(self):
        with patch.object(sql.environment, "identity", return_value={**self.expected, "digest": "0" * 64}), \
                patch.object(sql, "verify") as verify, \
                patch.object(sys, "argv", ["database_sql", "--state", str(self.state),
                                           "--worktree", str(self.state), "--scope", "integration",
                                           "--environment", self.expected["digest"]]), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(sql.main(), 78)
            verify.assert_not_called()

    def test_scoped_transport_has_only_scoped_config_and_never_admin_sql(self):
        calls = []
        self.infra.update(name="m2t-shared-" + self.infra["namespace"][:24],
                          configuration={"image": "sha256:" + "f" * 64})
        def run(command, **kwargs):
            calls.append((command, kwargs))
            mount = command[command.index("--mount") + 1]
            source = mount.split("src=", 1)[1].split(",dst=", 1)[0]
            content = Path(source).read_text()
            self.assertIn("user=" + self.expected["account"], content)
            self.assertIn("password=" + self.host["password"], content)
            self.assertNotIn("user=root", content)
            self.assertNotIn(self.host["token"], content)
            self.assertNotIn(self.host["password"], " ".join(command))
            self.assertIn("--binary-mode", command)
            self.assertIn("--local-infile=0", command)
            self.assertIn("--xml", command)
            self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
            cidfile = Path(command[command.index("--cidfile") + 1])
            cidfile.write_text("e" * 64)
            cidfile.chmod(0o600)
            return subprocess.CompletedProcess(command, 17)
        import subprocess
        with patch.object(sql.subprocess, "run", side_effect=run), \
                patch.object(sql, "remove_client") as cleanup:
            self.assertEqual(sql.client(self.infra, self.expected, self.host, environment_path=self.path), 17)
            cleanup.assert_called_once()
        self.assertEqual(len(calls), 1)
        self.assertNotIn("input", calls[0][1], "caller SQL must remain separate stdin, not elevated query input")
        with patch.object(sql.subprocess, "run", side_effect=run), \
                patch.object(sql, "remove_client", side_effect=RuntimeError("cleanup-secret")), \
                redirect_stderr(io.StringIO()) as output:
            self.assertEqual(sql.client(self.infra, self.expected, self.host, environment_path=self.path), 17)
        self.assertNotIn("cleanup-secret", output.getvalue())

    def test_orphan_clients_and_unknown_launches_refuse_without_receipt_reconciliation(self):
        base = self.path / "sql-invocations"
        base.mkdir(mode=0o700)
        token = "1" * 64
        record = {"version": 1, "environment": self.expected, "infrastructure": self.infra["namespace"],
                  "token": token, "image": "sha256:" + "f" * 64, "state": "prepared",
                  "name": "m2t-shared-" + self.infra["namespace"][:24] + "-sql-" + token[:16]}
        receipt = base / (token + ".json")
        db.atomic_json(receipt, record)
        original = receipt.read_bytes()
        with patch.object(sql.shared, "docker", return_value=""):
            with self.assertRaises(BlockingIOError):
                sql.assert_clients_quiet(self.path, self.expected)
        cidfile = base / (token + ".cid")
        cidfile.write_text("e" * 64)
        cidfile.chmod(0o600)
        def docker(*args):
            return "e" * 64 if "id=" + "e" * 64 in args else ""
        with patch.object(sql.shared, "docker", side_effect=docker):
            with self.assertRaises(BlockingIOError):
                sql.assert_clients_quiet(self.path, self.expected)
        with patch.object(sql.shared, "docker", return_value=""):
            sql.assert_clients_quiet(self.path, self.expected)
        self.assertEqual(receipt.read_bytes(), original, "quiet absence must not attest exit or replay SQL")
        with patch.object(sql.shared, "docker", return_value="unreceipted-helper"):
            with self.assertRaises(BlockingIOError):
                sql.assert_clients_quiet(self.path, self.expected)
        for path in (receipt, cidfile):
            data = path.read_bytes()
            with self.subTest(path=path.suffix), patch.object(sql.shared, "docker", return_value=""):
                path.chmod(0o644)
                with self.assertRaises(ValueError):
                    sql.assert_clients_quiet(self.path, self.expected)
                path.chmod(0o600)
                alias = base / "alias"
                alias.hardlink_to(path)
                with self.assertRaises(ValueError):
                    sql.assert_clients_quiet(self.path, self.expected)
                alias.unlink()
                # Whitespace keeps the original JSON and CID parseable.
                path.write_bytes(data + b" " * (2 * 1024 * 1024))
                with self.assertRaises(ValueError):
                    sql.assert_clients_quiet(self.path, self.expected)
                path.write_bytes(data)
        receipt.unlink()
        with patch.object(sql.shared, "docker", return_value=""), self.assertRaises(ValueError):
            sql.assert_clients_quiet(self.path, self.expected)

    def test_unattributed_scoped_sessions_block_preparation_and_deletion_preflight(self):
        class Admin:
            def query(inner, query):
                self.assertEqual(query, sql.activity_query(self.expected))
                return "1"
        with self.assertRaises(BlockingIOError):
            sql.assert_sessions_quiet(Admin(), self.expected)


if __name__ == "__main__":
    unittest.main()
