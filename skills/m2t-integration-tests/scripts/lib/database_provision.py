"""Exact database ownership and recoverable provisioning on shared MariaDB.

Callers hold environment execution locks. This module takes the short-lived
infrastructure lock last. SQL/credentials never go into argv, environment or
Docker logs; administrative access exists only in invocation-scoped helpers.
"""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from environment import checked_record, digest, identity, private_directory
import shared_database as shared


CATALOG = "m2t_private_catalog_v2"
TABLE = f"`{CATALOG}`.`environments`"


def read_private(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid private provisioning record")
        return stream.read()


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(prefix=".receipt-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(name).unlink(missing_ok=True)


def literal(value):
    # Admin explicitly selects NO_BACKSLASH_ESCAPES on every connection. DDL
    # account names/comments require text literals, not expression/hex literals.
    return "'" + value.replace("'", "''") + "'"


def identifier(value):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", value):
        raise ValueError("invalid SQL identifier")
    return "`" + value + "`"


def password_hash(password):
    first = hashlib.sha1(password.encode()).digest()
    return "*" + hashlib.sha1(first).hexdigest().upper()


class Admin:
    """One short-lived, secret-file-only client container per statement batch."""

    def __init__(self, infrastructure):
        self.infrastructure = infrastructure

    def query(self, sql):
        record = self.infrastructure
        shared.verify_resources(record)
        password = read_private(Path(record["path"]) / "root-password").strip()
        if not re.fullmatch(r"[a-f0-9]{64}", password):
            raise ValueError("invalid administrative credential")
        name = record["name"] + "-admin-" + secrets.token_hex(8)
        label = "m2t.invocation=" + name
        with tempfile.TemporaryDirectory(prefix=".admin-", dir=record["path"]) as scratch:
            config = Path(scratch) / "client.cnf"
            fd = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as stream:
                stream.write("[client]\nuser=root\npassword=" + password + "\nhost=db\nprotocol=tcp\n")
            try:
                result = subprocess.run(
                    ["docker", "run", "--rm", "-i", "--name", name,
                     "--label", label, "--label", "m2t.kind=database-admin-helper",
                     "--log-driver", "none", "--read-only", "--cap-drop", "ALL",
                     "--security-opt", "no-new-privileges", "--user", str(os.getuid()),
                     "--network", record["name"] + "-network",
                     "--mount", f"type=bind,src={config},dst=/run/client.cnf,readonly",
                     "--entrypoint", "mariadb", record["configuration"]["image"],
                     "--defaults-extra-file=/run/client.cnf", "--batch", "--raw",
                     "--skip-column-names", "--connect-timeout=10"],
                    input="SET SESSION sql_mode='NO_BACKSLASH_ESCAPES';\n" + sql,
                    capture_output=True, text=True, check=False,
                )
                if result.returncode:
                    # MariaDB errors may echo SQL, which may contain credentials.
                    code = re.search(r"\bERROR ([0-9]{1,5})\b", result.stderr)
                    detail = " (MariaDB " + code[1] + ")" if code else ""
                    raise RuntimeError("administrative operation failed" + detail + "; intent retained")
                return result.stdout.rstrip("\n")
            finally:
                found = subprocess.run(
                    ["docker", "ps", "-aq", "--filter", "name=^/" + name + "$",
                     "--filter", "label=" + label],
                    capture_output=True, text=True, check=False,
                )
                for container in found.stdout.splitlines():
                    inspected = json.loads(shared.docker("inspect", container))[0]
                    if inspected.get("Config", {}).get("Labels", {}).get("m2t.invocation") != name:
                        raise ValueError("administrative helper identity changed")
                    shared.docker("rm", "-f", container)


@contextmanager
def infrastructure_lock(state, infrastructure):
    base = state / "shared-infrastructure-v2"
    private_directory(base)
    fd = os.open(base / ".lock", os.O_RDWR | os.O_NOFOLLOW)
    with os.fdopen(fd, "w") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid infrastructure lock")
        fcntl.flock(lock, fcntl.LOCK_EX)
        private = base / infrastructure["name"]
        private_directory(private)
        expected = {key: infrastructure[key] for key in (
            "version", "namespace", "name", "configuration", "config_digest",
        )}
        checked_record(private / "ownership.json", expected)
        shared.verify_resources(expected)
        yield private


def schema_comment(admin, database):
    raw = admin.query(
        "SELECT JSON_OBJECT('comment',SCHEMA_COMMENT) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME="
        + literal(database) + ";"
    )
    return json.loads(raw)["comment"] if raw else None


def account_evidence(admin, account):
    return admin.query(
        "SELECT CONCAT(Host,':',plugin,':',authentication_string) FROM mysql.user WHERE User="
        + literal(account) + " ORDER BY Host;"
    )


def initialize_catalog(admin, private, namespace):
    path = private / "catalog.json"
    exists = path.exists() or path.is_symlink()
    if exists:
        record = json.loads(read_private(path))
        if (
            record.get("version") != 2 or record.get("namespace") != namespace
            or record.get("state") not in ("pending", "ready")
            or not re.fullmatch(r"[a-f0-9]{64}", record.get("token", ""))
        ):
            raise ValueError("catalog provenance mismatch")
    else:
        if schema_comment(admin, CATALOG) is not None:
            raise ValueError("catalog exists without host provenance")
        record = {"version": 2, "namespace": namespace, "token": secrets.token_hex(32), "state": "pending"}
        atomic_json(path, record)
    marker = "m2t-v2:" + namespace + ":" + record["token"]
    comment = schema_comment(admin, CATALOG)
    if comment is None:
        if record["state"] != "pending":
            raise ValueError("owned server catalog is missing")
        admin.query(f"CREATE DATABASE `{CATALOG}` COMMENT " + literal(marker) + ";")
    elif comment != marker:
        raise ValueError("server catalog ownership mismatch")
    # Only an unfinished bootstrap may create the table. A missing ready catalog
    # is lost evidence, not permission to recreate/adopt database ownership.
    table = admin.query(
        "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA="
        + literal(CATALOG) + " AND TABLE_NAME='environments';"
    )
    if table == "0":
        if record["state"] != "pending":
            raise ValueError("owned server catalog table is missing")
        admin.query(
            f"CREATE TABLE {TABLE} (environment_id CHAR(64) PRIMARY KEY,"
            " ownership_token CHAR(64) NOT NULL, identity_json LONGTEXT NOT NULL,"
            " database_name VARCHAR(64) NOT NULL UNIQUE, account_name VARCHAR(32) NOT NULL UNIQUE,"
            " state ENUM('pending','ready') NOT NULL) ENGINE=InnoDB;"
        )
    if record["state"] != "ready":
        atomic_json(path, {**record, "state": "ready"})


def catalog_entry(admin, expected):
    raw = admin.query(
        f"SELECT JSON_OBJECT('environment_id',environment_id,'token',ownership_token,"
        "'identity',identity_json,'database',database_name,'account',account_name,'state',state)"
        f" FROM {TABLE} WHERE environment_id=" + literal(expected["digest"])
        + " OR database_name=" + literal(expected["database"])
        + " OR account_name=" + literal(expected["account"]) + ";"
    )
    return json.loads(raw) if raw else None


def provision_locked(admin, private, environment_path, expected, infrastructure, checkpoint=lambda stage: None):
    """Reconcile durable host intent with server catalog and intrinsic markers.

    CREATE DATABASE and CREATE USER are not transactional. Schema comments and
    random credential hashes written by their *atomic DDL* prove ownership even
    if the helper dies before recording the next step.
    """
    checked_record(environment_path / "ownership.json", expected)
    if (environment_path / "lifecycle-deletion.json").exists() or (environment_path / "lifecycle-deletion.json").is_symlink():
        raise ValueError("environment deletion pending; finish teardown before database preparation")
    if (environment_path / "database-deletion.json").exists() or (environment_path / "database-deletion.json").is_symlink():
        raise ValueError("database deletion is pending; finish scoped teardown before preparing again")
    if expected["identity"]["scope"] not in ("integration", "graphql", "e2e"):
        raise ValueError("tool/unit environments do not have databases")
    from database_sql import assert_clients_quiet, assert_sessions_quiet
    assert_clients_quiet(environment_path, expected)
    assert_sessions_quiet(admin, expected)
    initialize_catalog(admin, private, infrastructure["namespace"])
    path = environment_path / "database.json"
    host_exists = path.exists() or path.is_symlink()
    host = json.loads(read_private(path)) if host_exists else None
    row = catalog_entry(admin, expected)
    if host is None:
        if row or schema_comment(admin, expected["database"]) is not None or account_evidence(admin, expected["account"]):
            raise ValueError("database/account exists without host provenance")
        host = {
            "version": 2, "environment": expected, "infrastructure": infrastructure["namespace"],
            "token": secrets.token_hex(32), "password": secrets.token_hex(32), "state": "pending",
        }
        atomic_json(path, host)
        checkpoint("host-intent")
    if (
        host.get("version") != 2 or host.get("environment") != expected
        or host.get("infrastructure") != infrastructure["namespace"]
        or host.get("state") not in ("pending", "ready")
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("token", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("password", ""))
    ):
        raise ValueError("database host ownership mismatch")
    evidence = {
        "environment_id": expected["digest"], "token": host["token"],
        "identity": json.dumps(expected["identity"], sort_keys=True, separators=(",", ":")),
        "database": expected["database"], "account": expected["account"],
    }
    if row is None:
        if host["state"] != "pending":
            raise ValueError("server ownership entry is missing")
        if schema_comment(admin, expected["database"]) is not None or account_evidence(admin, expected["account"]):
            raise ValueError("unreserved existing database/account")
        admin.query(
            f"INSERT INTO {TABLE} VALUES ("
            + ",".join(literal(evidence[key]) for key in (
                "environment_id", "token", "identity", "database", "account",
            )) + ",'pending');"
        )
        row = {**evidence, "state": "pending"}
        checkpoint("server-intent")
    if {key: row.get(key) for key in evidence} != evidence or row.get("state") not in ("pending", "ready"):
        raise ValueError("server ownership entry conflicts")
    if host["state"] == "ready" and row["state"] != "ready":
        raise ValueError("server ownership readiness regressed")
    from database_operation import assert_idle
    assert_idle(admin, environment_path, expected)
    marker = "m2t-v2:" + expected["digest"] + ":" + host["token"]
    comment = schema_comment(admin, expected["database"])
    authentication = account_evidence(admin, expected["account"])
    if comment is not None and comment != marker:
        raise ValueError("database name belongs to another owner")
    wanted_auth = "%:mysql_native_password:" + password_hash(host["password"])
    if authentication and authentication != wanted_auth:
        raise ValueError("account name belongs to another owner")
    if row["state"] == "ready" and (comment is None or not authentication):
        raise ValueError("owned database/account is missing; explicit recovery required")
    if comment is None:
        admin.query("CREATE DATABASE " + identifier(expected["database"]) + " COMMENT " + literal(marker) + ";")
        checkpoint("database-created")
    if not authentication:
        admin.query("CREATE USER " + literal(expected["account"]) + "@'%' IDENTIFIED BY " + literal(host["password"]) + ";")
        checkpoint("account-created")
    # Escape SQL LIKE metacharacters in database grants, not just identifier
    # quoting: MariaDB treats underscores in grants as wildcards.
    grant_database = expected["database"].replace("_", "\\_")
    admin.query(f"GRANT ALL PRIVILEGES ON `{grant_database}`.* TO " + literal(expected["account"]) + "@'%';")
    verify_grants(admin, expected)
    checkpoint("granted")
    admin.query(f"UPDATE {TABLE} SET state='ready' WHERE environment_id=" + literal(expected["digest"]) + ";")
    checkpoint("server-ready")
    atomic_json(path, {**host, "state": "ready"})
    checkpoint("host-ready")
    runtime = environment_path / "database.env"
    fd, name = tempfile.mkstemp(prefix=".runtime-", dir=environment_path)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(
                "M2T_DB_HOST=m2t-database\nM2T_DB_NAME=" + expected["database"]
                + "\nM2T_DB_USER=" + expected["account"]
                + "\nM2T_DB_ID=" + digest({"environment": expected["digest"], "token": host["token"]})
                + "\nM2T_DB_PASSWORD=" + host["password"] + "\n"
            )
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, runtime)
    finally:
        Path(name).unlink(missing_ok=True)
    # Credential values stay in private state; only their locations are returned.
    return {
        "environment_id": expected["digest"], "database": expected["database"],
        "account": expected["account"], "credential_path": str(path),
        "runtime_env_path": str(runtime), "state": "ready",
    }


def verify_grants(admin, expected, allow_pending=False):
    grants = admin.query("SHOW GRANTS FOR " + literal(expected["account"]) + "@'%';").splitlines()
    target = "`" + expected["database"].replace("_", "\\_") + "`.*"
    usage = False
    owned = False
    for grant in grants:
        if grant.startswith("GRANT USAGE ON *.* TO ") and " WITH " not in grant:
            usage = True
        elif grant.startswith("GRANT ALL PRIVILEGES ON " + target + " TO ") and " WITH " not in grant:
            owned = True
        else:
            raise ValueError("account has unexpected effective privileges")
    if allow_pending and len(grants) == 1 and usage and not owned:
        return
    if len(grants) != 2 or not usage or not owned:
        raise ValueError("account privileges cannot be verified")


def provision(state, expected, infrastructure, checkpoint=lambda stage: None):
    path = state / "environments-v2" / expected["name"]
    for directory in (path.parent, path):
        private_directory(directory)
    with infrastructure_lock(state, infrastructure) as private:
        return provision_locked(Admin(infrastructure), private, path, expected, infrastructure, checkpoint)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--job", default="")
    parser.add_argument("--composer-dir")
    parser.add_argument("--infrastructure", required=True, type=Path)
    args = parser.parse_args()
    try:
        expected = identity(args.worktree, args.scope, args.job, args.composer_dir)
        infrastructure = json.loads(read_private(args.infrastructure))
        print(json.dumps(provision(args.state, expected, infrastructure), sort_keys=True))
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        print("m2t: error: database ownership/provisioning could not be verified; private intent retained, no foreign state adopted", file=sys.stderr)
        return 78
    return 0


if __name__ == "__main__":
    sys.exit(main())
