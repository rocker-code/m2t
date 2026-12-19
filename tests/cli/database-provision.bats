#!/usr/bin/env bats

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  export PYTHONDONTWRITEBYTECODE=1
}

@test "E2E stored identity never aliases a default job or another database scope" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
import environment as e
identity=dict(e.selection(sys.argv[2])["identity"],scope="e2e",job="one")
expected=e.record_for(identity)
assert "_e2e_" in expected["database"]
for job in (None, "", ".", "other/job", "a"*129):
    try: e.record_for(dict(identity, job=job))
    except ValueError: continue
    raise AssertionError("invalid stored selection")
for scope,job in (("integration",""), ("graphql","one"), ("e2e","two")):
    other=e.record_for(dict(identity, scope=scope, job=job))
    assert all(other[k]!=expected[k] for k in ("account","database","name","digest"))
PY
}

@test "database grant validation rejects global wildcard role and grant-option authority" {
  python3 - "$M2T_HOME/lib" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
class Admin:
    def __init__(self, grants):
        self.grants = grants
    def query(self, sql):
        return "\n".join(self.grants)
expected = {"account": "m2t_account", "database": "m2t_project_scope"}
usage = "GRANT USAGE ON *.* TO `m2t_account`@`%` IDENTIFIED BY PASSWORD '*HASH'"
owned = r"GRANT ALL PRIVILEGES ON `m2t\_project\_scope`.* TO `m2t_account`@`%`"
db.verify_grants(Admin([usage, owned]), expected)
for grants in ([usage], [owned], [usage, owned, "GRANT `other_role` TO `m2t_account`@`%`"],
               [usage, owned + " WITH GRANT OPTION"],
               [usage, "GRANT ALL PRIVILEGES ON `m2t_project_scope`.* TO `m2t_account`@`%`"],
               [usage, owned, "GRANT SELECT ON *.* TO `m2t_account`@`%`"]):
    try:
        db.verify_grants(Admin(grants), expected)
    except ValueError:
        pass
    else:
        raise AssertionError("unrestricted or unverified account accepted")
PY
}

@test "administrative helper confines secrets to private invocation file and SQL stdin" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
from types import SimpleNamespace
import os
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
root = Path(sys.argv[2])
secret = "a" * 64
password = root / "root-password"
password.write_text(secret + "\n")
password.chmod(0o600)
record = {"name": "m2t-shared-fixture", "path": str(root),
          "configuration": {"image": "sha256:" + "1" * 64}}
db.shared.verify_resources = lambda record: None
calls = []
def run(argv, **kwargs):
    calls.append(argv)
    assert secret not in repr(argv) and secret not in repr(kwargs.get("env", {}))
    if argv[:2] == ["docker", "run"]:
        assert "--rm" in argv and "--log-driver" in argv
        assert argv[argv.index("--log-driver") + 1] == "none"
        mount = argv[argv.index("--mount") + 1]
        config = Path(mount.split("src=")[1].split(",dst=")[0])
        assert config.stat().st_mode & 0o777 == 0o600
        assert secret in config.read_text()
        assert kwargs["input"] == "SET SESSION sql_mode='NO_BACKSLASH_ESCAPES';\nSELECT 1;"
        assert not any(arg in ("-e", "--env", "--env-file") for arg in argv)
        return SimpleNamespace(returncode=0, stdout="1\n", stderr="")
    return SimpleNamespace(returncode=0, stdout="", stderr="")
db.subprocess.run = run
assert db.Admin(record).query("SELECT 1;") == "1"
assert len(calls) == 2
assert not list(root.glob(".admin-*")), "secret scratch survived"
PY
}

@test "private provisioning receipts reject symlinks public files and invalid identifiers" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
root = Path(sys.argv[2])
path = root / "receipt"
db.atomic_json(path, {"value": "private"})
assert path.stat().st_mode & 0o777 == 0o600
assert '"private"' in db.read_private(path)
link = root / "link"
link.symlink_to(path)
for target in (link, path):
    if target == path:
        path.chmod(0o644)
    try:
        db.read_private(target)
    except (ValueError, OSError):
        pass
    else:
        raise AssertionError("unsafe receipt accepted")
for value in ("", "UPPER", "x`", "a" * 65, "../database"):
    try:
        db.identifier(value)
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe database identifier accepted")
assert db.identifier("m2t_safe") == "`m2t_safe`"
PY
}
