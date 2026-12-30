"""Existing-only SQL adapter: fixed private verification, separate scoped client.

The shell caller holds admission and execution locks until this process returns.
There is deliberately no SQL argument, provisioning or recovery action.
"""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import database_operation as operation
import database_provision as db
import environment
import integration_operation as integration
from logs import MAX_METADATA, open_private, unique_object
import runtime_environment
import shared_database as shared


def activity_query(expected):
    return ("SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID<>CONNECTION_ID() AND (DB="
            + db.literal(expected["database"]) + " OR USER=" + db.literal(expected["account"]) + ");")


def assert_sessions_quiet(admin, expected):
    if admin.query(activity_query(expected)) != "0":
        raise BlockingIOError("selected database has live scoped sessions")


def client_labels(record):
    expected = record["environment"]
    return {"m2t.kind": "database-sql-client", "m2t.invocation": record["token"],
            "m2t.environment": expected["digest"], "m2t.worktree": expected["identity"]["worktree"],
            "m2t.infrastructure": record["infrastructure"]}


def read_invocation(path, limit):
    # Validate the opened descriptor without waiting for a FIFO writer under lock.
    with open_private(None, path) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized SQL invocation record")
    return data.decode()


def read_cid(path):
    cid = read_invocation(path, 65).removesuffix("\n")
    if not re.fullmatch(r"[a-f0-9]{64}", cid):
        raise ValueError("SQL invocation immutable ID invalid")
    return cid


def assert_clients_quiet(path, expected, docker=None):
    """Read-only orphan admission; locks alone cannot attest Docker workload loss."""
    docker = shared.docker if docker is None else docker
    observed = docker("ps", "-aq", "--no-trunc", "--filter",
                             "label=m2t.kind=database-sql-client", "--filter",
                             "label=m2t.environment=" + expected["digest"]).splitlines()
    if observed:
        raise BlockingIOError("selected SQL client still exists; preserve it")
    base = path / "sql-invocations"
    if not base.exists() and not base.is_symlink():
        return
    info = base.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("SQL invocation directory unverifiable")
    files = set(base.iterdir())
    if any(p.with_suffix(".json") not in files for p in files if p.name.endswith(".cid")):
        raise ValueError("SQL invocation receipt missing")
    for receipt in sorted(p for p in files if p.name.endswith(".json")):
        record = json.loads(read_invocation(receipt, MAX_METADATA), object_pairs_hook=unique_object)
        token = record.get("token", "")
        if (not re.fullmatch(r"[a-f0-9]{64}", token) or receipt.name != token + ".json"
                or record.get("version") != 1 or record.get("environment") != expected
                or not re.fullmatch(r"[a-f0-9]{64}", record.get("infrastructure", ""))
                or not re.fullmatch(r"sha256:[a-f0-9]{64}", record.get("image", ""))
                or record.get("state") not in ("prepared", "finished")
                or record.get("name") != "m2t-shared-" + record["infrastructure"][:24] + "-sql-" + token[:16]):
            raise ValueError("SQL invocation identity conflicts")
        cidfile = base / (token + ".cid")
        if cidfile not in files:
            # A lost host in the create/CID gap cannot prove that Docker will
            # never finish a pending launch. Never guess success or replay SQL.
            raise BlockingIOError("SQL launch completion is unverifiable")
        cid = read_cid(cidfile)
        if docker("ps", "-aq", "--no-trunc", "--filter", "id=" + cid):
            raise BlockingIOError("recorded SQL client still exists")
        # An absent immutable CID cannot be restarted later. Keep the original
        # prepared/unknown-exit receipt; liveness absence is not SQL success,
        # catalog reconciliation, cleanup or permission to replay statements.


def check_activity(state, expected):
    path = state / "environments-v2" / expected["name"]
    assert_clients_quiet(path, expected)
    if not (path / "database.json").exists():
        return
    infrastructure = shared.existing(state, require_running=False, engine=expected["identity"].get("engine"))
    if infrastructure["observed_state"].get("Status") == "running":
        verifier = Verifier(infrastructure, expected)
        assert_sessions_quiet(verifier, expected)


class Verifier:
    """Only this exact metadata vocabulary can reach the existing admin helper.

    Values are derived from a freshly computed, checked environment identity,
    never from SQL input. Reused strict ownership/journal readers receive this
    interface rather than an unrestricted Admin instance.
    """

    def __init__(self, infrastructure, expected):
        self.admin = db.Admin(infrastructure)
        self.allowed = {
            "SELECT JSON_OBJECT('comment',SCHEMA_COMMENT) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME="
            + db.literal(name) + ";" for name in (db.CATALOG, expected["database"])
        }
        self.allowed.update((
            "SELECT CONCAT(Host,':',plugin,':',authentication_string) FROM mysql.user WHERE User="
            + db.literal(expected["account"]) + " ORDER BY Host;",
            f"SELECT JSON_OBJECT('environment_id',environment_id,'token',ownership_token,"
            "'identity',identity_json,'database',database_name,'account',account_name,'state',state)"
            f" FROM {db.TABLE} WHERE environment_id=" + db.literal(expected["digest"])
            + " OR database_name=" + db.literal(expected["database"])
            + " OR account_name=" + db.literal(expected["account"]) + ";",
            "SHOW GRANTS FOR " + db.literal(expected["account"]) + "@'%';",
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA="
            + db.literal(db.CATALOG) + " AND TABLE_NAME='operations';",
            f"SELECT document FROM {operation.TABLE} WHERE environment_id="
            + db.literal(expected["digest"]) + ";",
            self.activity_query(expected),
        ))

    @staticmethod
    def activity_query(expected):
        return activity_query(expected)

    def query(self, sql):
        if sql not in self.allowed:
            raise ValueError("SQL verifier rejected non-metadata operation")
        return self.admin.query(sql)


def verify(state, expected):
    path = state / "environments-v2" / expected["name"]
    for directory in (path.parent, path):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid environment directory")
    infrastructure = shared.existing(state, engine=expected["identity"].get("engine"))
    verifier = Verifier(infrastructure, expected)
    host, _, _ = operation.owner(verifier, path, expected, infrastructure, allow_empty=False)
    assert_clients_quiet(path, expected)
    operation.assert_idle(verifier, path, expected)
    # No recovery, process signalling or HTTP shutdown is allowed in admission.
    runtime_environment.verify(expected)
    runner = integration.selected_runtime(expected, allow_missing=True)
    http = shared.docker("ps", "-aq", "--filter", "label=m2t.environment=" + expected["digest"],
                         "--filter", "label=com.docker.compose.service=http").splitlines()
    for container in http:
        found = json.loads(shared.docker("inspect", container))[0]
        if found["State"]["Running"]:
            raise BlockingIOError("functional HTTP is not quiescent")
    assert_sessions_quiet(verifier, expected)
    return infrastructure, host, runner


def remove_client(record, cidfile):
    ids = shared.docker("ps", "-aq", "--no-trunc", "--filter", "name=^/" + record["name"] + "$",
                        "--filter", "label=m2t.invocation=" + record["token"]).splitlines()
    if not cidfile.exists() and not cidfile.is_symlink():
        if ids:
            raise ValueError("SQL launch lacks immutable CID; preserve client")
        return
    cid = read_cid(cidfile)
    if any(value != cid for value in ids):
        raise ValueError("SQL client immutable identity changed")
    for container in ids:
        found = json.loads(shared.docker("inspect", container))[0]
        if (found["Id"] != cid or found["Image"] != record["image"]
                or found["Name"] != "/" + record["name"]
                or not all(found["Config"].get("Labels", {}).get(key) == value
                           for key, value in client_labels(record).items())):
            raise ValueError("SQL client identity changed")
        shared.docker("rm", "-f", container)


def scoped_run(infrastructure, expected, path, config, arguments, **kwargs):
    base = path / "sql-invocations"
    environment.private_directory(base)
    token = secrets.token_hex(32)
    record = {"version": 1, "environment": expected, "infrastructure": infrastructure["namespace"],
              "token": token, "image": infrastructure["configuration"]["image"], "state": "prepared",
              "name": infrastructure["name"] + "-sql-" + token[:16]}
    receipt, cidfile = base / (token + ".json"), base / (token + ".cid")
    # Durable intent and exact environment labels precede any Docker launch.
    db.atomic_json(receipt, record)
    command = ["docker", "run", "--rm", "-i", "--name", record["name"], "--cidfile", str(cidfile)]
    for key, value in client_labels(record).items():
        command += ["--label", key + "=" + value]
    command += ["--log-driver", "none", "--read-only", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--user", str(os.getuid()),
                "--network", infrastructure["name"] + "-network",
                "--mount", f"type=bind,src={config},dst=/run/client.cnf,readonly",
                "--entrypoint", "mariadb", infrastructure["configuration"]["image"],
                "--defaults-extra-file=/run/client.cnf", "--skip-ssl", "--binary-mode",
                "--local-infile=0", "--connect-timeout=10", *arguments]
    status = None
    try:
        result = subprocess.run(command, check=False, umask=0o077, **kwargs)
        status = result.returncode if result.returncode >= 0 else 128 - result.returncode
        return result
    except Interrupted as error:
        status = error.status
        raise
    finally:
        failed = sys.exc_info()[0] is not None
        try:
            remove_client(record, cidfile)
            db.atomic_json(receipt, {**record, "state": "finished", "status": status})
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
            print("m2t: db:sql: invocation client cleanup unverifiable; preserve receipt and inspect liveness",
                  file=sys.stderr)
            if not failed and status == 0:
                raise RuntimeError("SQL client cleanup incomplete") from None


def client(infrastructure, expected, host, runner=None, environment_path=None):
    # Only scoped credentials enter this new helper. It shares no config, state
    # mount or environment with the administrative verifier.
    if environment_path is None:
        raise ValueError("SQL invocation requires owned environment receipt path")
    with tempfile.TemporaryDirectory(prefix=".sql-client-", dir=infrastructure["path"]) as scratch:
        config = Path(scratch) / "client.cnf"
        fd = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write("[client]\nuser=" + expected["account"] + "\npassword=" + host["password"]
                         + "\nhost=db\nprotocol=tcp\n")
        if expected["identity"]["scope"] == "graphql":
            if runner is None:
                raise ValueError("functional runner missing")
            probe = scoped_run(
                infrastructure, expected, environment_path, config,
                ["--batch", "--skip-column-names", expected["database"]],
                input="SELECT COUNT(*) FROM setup_module;", text=True,
                capture_output=True,
            )
            if not probe.returncode and probe.stdout.strip() == "0":
                probe = scoped_run(
                    infrastructure, expected, environment_path, config,
                    ["--batch", "--skip-column-names", expected["database"]],
                    input="SELECT COUNT(patch_name) FROM patch_list;", text=True, capture_output=True,
                )
            if probe.returncode or not probe.stdout.strip().isdigit() or int(probe.stdout.strip()) < 1:
                raise ValueError("functional installation unavailable")
            result = subprocess.run(
                ["docker", "exec", runner, "bash", "-c", DIRTY],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
            if result.returncode:
                raise ValueError("functional baseline unavailable")
        result = scoped_run(
            infrastructure, expected, environment_path, config,
            ["--xml", "--default-character-set=utf8mb4", expected["database"]],
            stdin=sys.stdin, stdout=sys.stdout, stderr=subprocess.DEVNULL,
        )
        return result.returncode if result.returncode >= 0 else 128 - result.returncode


class Interrupted(Exception):
    def __init__(self, number):
        self.status = 128 + number


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--scope", required=True, choices=("integration", "graphql"))
    parser.add_argument("--job", default="")
    parser.add_argument("--environment", required=True)
    parser.add_argument("--check-idle", action="store_true")
    parser.add_argument("--composer-dir")
    args = parser.parse_args()
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda number, frame: (_ for _ in ()).throw(Interrupted(number)))
    started = False
    try:
        expected = environment.identity(args.worktree, args.scope, args.job, args.composer_dir)
        if not args.check_idle:
            expected = environment.selected_database(args.state, expected, args.composer_dir)
        if expected["digest"] != args.environment:
            raise ValueError("SQL identity moved after lock selection")
        if args.check_idle:
            check_activity(args.state, expected)
            return 0
        infrastructure, host, runner = verify(args.state, expected)
        started = True
        return client(infrastructure, expected, host, runner,
                      args.state / "environments-v2" / expected["name"])
    except Interrupted as error:
        return error.status
    except BlockingIOError:
        print("m2t: db:sql: selected environment busy or quiescence unverifiable; no SQL sent", file=sys.stderr)
        return 73
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError,
            RuntimeError, subprocess.SubprocessError):
        print("m2t: db:sql: existing ownership, effective grants, service or baseline unverifiable; "
              "refusing SQL without repair or fallback", file=sys.stderr)
        return 78
    finally:
        if started:
            print("m2t: db:sql: DML/DDL effects may persist; no SQL log retained", file=sys.stderr)


DIRTY = r'''
set -e
cd /m2t/state
test "$(cat phase 2>/dev/null)" = READY
test -s inputs && test -s baseline.sql && test -s baseline.sha256 && test -s search.sha256
sha256sum -c baseline.sha256 >/dev/null 2>&1
grep -Eq "^[a-f0-9]{64}$" search.sha256
printf "DIRTY\n" >phase.tmp
mv -f phase.tmp phase
'''


if __name__ == "__main__":
    sys.exit(main())
