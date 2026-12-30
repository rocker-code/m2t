"""Read-only v2 observations; cached readiness is never backing validation."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import database_provision as db
import environment
import shared_database as shared


def state_file(container, name, limit=4096):
    """Read a fixed state-volume file without starting a container/process."""
    if name not in ("phase", "phases-v2/setup.json", "phases-v2/di.json",
                    "phases-v2/index.json", "phases-v2/application.json", "phases-v2/integration.json"):
        raise ValueError("unrecognized diagnostic state file")
    process = subprocess.Popen(
        ["docker", "cp", container + ":/m2t/state/" + name, "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            member = archive.next()
            if member is None or not member.isfile() or member.size > limit:
                return None
            return archive.extractfile(member).read(limit).decode("utf-8")
    except (OSError, UnicodeError, tarfile.TarError):
        return None
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def runtime_state(expected):
    ids = shared.docker("ps", "-aq", "--no-trunc", "--filter",
                        "label=m2t.environment=" + expected["digest"],
                        "--filter", "label=com.docker.compose.service=runner").splitlines()
    if not ids:
        return {"runtime": "absent", "application": "unknown"}
    if len(ids) != 1:
        return {"runtime": "conflict", "application": "unknown"}
    found = json.loads(shared.docker("inspect", "--type", "container", ids[0]))[0]
    labels = found["Config"].get("Labels", {})
    wanted = {"m2t.environment": expected["digest"], "m2t.instance": expected["name"],
              "m2t.worktree": expected["identity"]["worktree"],
              "com.docker.compose.project": expected["name"],
              "com.docker.compose.service": "runner"}
    e2e = expected["identity"]["scope"] == "e2e"
    target, suffix = ("/app", "_app") if e2e else ("/m2t/state", "_state")
    mounts = [mount for mount in found.get("Mounts", []) if mount["Destination"] == target]
    if (found["Id"] != ids[0] or found["Name"] != "/" + expected["name"] + "-runner-1"
            or not all(labels.get(key) == value for key, value in wanted.items())
            or len(mounts) != 1 or mounts[0]["Type"] != "volume"
            or mounts[0]["Name"] != expected["name"] + suffix):
        return {"runtime": "conflict", "application": "unknown"}
    result = {"runtime": found["State"]["Status"], "application": "unknown"}
    if e2e:
        return {**result, "upgrade_readiness": "verify-with-e2e-status"}
    if expected["identity"]["scope"] == "graphql":
        value = state_file(ids[0], "phase", 128)
        result["application"] = value.strip() if value and value.strip() in (
            "READY", "DIRTY", "RUNNING", "PREPARING", "FAILED"
        ) else "unknown"
    result["phase_receipts"] = {}
    phases = ("integration", "di") if expected["identity"]["scope"] == "integration" else (
        "setup", "di", "index", "application")
    for phase in phases:
        value = state_file(ids[0], "phases-v2/" + phase + ".json")
        try:
            record = json.loads(value) if value else None
            result["phase_receipts"][phase] = (
                "absent" if record is None else
                "recorded-unverified" if isinstance(record, dict)
                and record.get("version") == 2 and record.get("phase") == phase
                and record.get("success") is True
                and all(isinstance(record.get(field), str) and record[field]
                        for field in ("input", "vendor", "database", "backing"))
                else "invalid"
            )
        except ValueError:
            result["phase_receipts"][phase] = "invalid"
    result["upgrade_readiness"] = "validate-current-source-and-database-on-next-command"
    return result


def preparation(entry):
    """Report explicit known blockers, never promote cached receipts to READY."""
    if entry["pending_deletion"]:
        return "pending-deletion"
    if entry.get("database_host_state") not in (None, "ready"):
        return "database-preparation-required"
    if entry.get("last_operation") in ("prepared", "authorized", "completed", "invalid"):
        return "operation-pending-or-unverifiable"
    if entry.get("application") in ("DIRTY", "RUNNING", "PREPARING", "FAILED"):
        return "application-" + entry["application"].lower()
    receipts = entry.get("phase_receipts", {})
    if "invalid" in receipts.values():
        return "invalid-phase-receipt"
    if not receipts or any(value == "absent" for value in receipts.values()):
        return "preparation-unverified-or-incomplete"
    return "recorded-success-requires-current-input-and-backing-validation"


def collect(state, worktree=None):
    result = {"version": 2, "shared_database": {"state": "absent"}, "environments": [],
              "readiness_note": "Recorded phases are observations, not proof of valid current backing state."}
    try:
        infra = shared.existing(state, require_running=False)
        result["shared_database"] = {"state": infra["observed_state"].get("Status", "absent"),
                                     "health": infra["observed_state"].get("Health", {}).get("Status", "unknown"),
                                     "ownership": "verified-host-and-docker",
                                     "disk_usage": "unknown"}
        volumes = infra["resources"]["volume"]
        if len(volumes) == 1:
            # One read-only engine inventory, one shared volume size, never a
            # throwaway du container or one duplicated size per application.
            usage = json.loads(shared.docker("system", "df", "-v", "--format", "{{json .}}"))
            sizes = [volume.get("Size", "unknown") for volume in usage.get("Volumes", [])
                     if volume.get("Name") == volumes[0]]
            result["shared_database"]["disk_usage"] = sizes[0] if len(sizes) == 1 else "unknown"
    except FileNotFoundError:
        infra = None
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        infra = None
        result["shared_database"] = {"state": "unavailable-or-conflicting", "disk_usage": "unknown"}
    servers = {None: infra}
    for stored in environment.registry(state):
        expected = {key: value for key, value in stored.items() if key != "path"}
        if worktree is not None and expected["identity"]["worktree"] != worktree:
            continue
        path = Path(stored["path"])
        entry = {"name": expected["name"], "scope": expected["identity"]["scope"],
                 "job": expected["identity"]["job"], "worktree": expected["identity"]["worktree"],
                 "host_ownership": "verified", "pending_deletion": False,
                 "logical_database": "not-applicable", "server_catalog": "not-queried"}
        try:
            entry["pending_deletion"] = any((path / name).exists() or (path / name).is_symlink()
                                            for name in ("lifecycle-deletion.json", "database-deletion.json"))
            if expected["identity"]["scope"] in ("integration", "graphql", "e2e"):
                receipt = path / "database.json"
                entry["logical_database"] = expected["database"]
                if receipt.exists() or receipt.is_symlink():
                    host = json.loads(db.read_private(receipt))
                    if (host.get("version") != 2 or host.get("environment") != expected
                            or not re.fullmatch(r"[a-f0-9]{64}", host.get("token", ""))
                            or not re.fullmatch(r"[a-f0-9]{64}", host.get("password", ""))
                            or not re.fullmatch(r"[a-f0-9]{64}", host.get("infrastructure", ""))):
                        raise ValueError("database identity mismatch")
                    entry["database_host_state"] = host.get("state") if host.get("state") in ("pending", "ready") else "invalid"
                    engine = expected["identity"].get("engine")
                    if engine not in servers:
                        servers[engine] = shared.existing(state, require_running=False, engine=engine)
                    infra = servers[engine]
                    entry["infrastructure_binding"] = (
                        "matched" if infra and host.get("infrastructure") == infra["namespace"] else "unverified")
                else:
                    entry["database_host_state"] = "absent"
                entry.update(runtime_state(expected))
            else:
                entry["runtime"] = "PHP-generations-recorded" if (path / "php-runtimes").is_dir() else "absent"
                entry["application"] = "not-applicable"
            journal = path / "database-operation.json"
            if journal.exists() or journal.is_symlink():
                operation = json.loads(db.read_private(journal))
                entry["last_operation"] = operation.get("state") if operation.get("state") in (
                    "prepared", "authorized", "completed", "attested", "published"
                ) else "invalid"
                entry["last_operation_status"] = operation.get("status") if type(operation.get("status")) is int else None
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
            entry["host_ownership"] = "conflict-or-unavailable"
            entry["application"] = "unknown"
        if expected["identity"]["scope"] in ("integration", "graphql", "e2e"):
            entry["preparation_readiness"] = preparation(entry)
        result["environments"].append(entry)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--worktree")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not any((args.state / name).exists() or (args.state / name).is_symlink()
               for name in ("environments-v2", "shared-infrastructure-v2")):
        return 0
    try:
        report = collect(args.state, args.worktree)
        if args.json:
            print(json.dumps(report, sort_keys=True))
        else:
            shared_state = report["shared_database"]
            print("v2 shared MariaDB: " + shared_state["state"] + "; disk (once): "
                  + str(shared_state.get("disk_usage", "unknown")))
            for entry in report["environments"]:
                print("v2 environment: " + json.dumps(entry, sort_keys=True))
            print("v2 readiness: " + report["readiness_note"])
        return 78 if (
            any(entry["host_ownership"] != "verified" or entry.get("runtime") == "conflict"
                for entry in report["environments"])
            or report["shared_database"]["state"] == "unavailable-or-conflicting"
        ) else 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        print("m2t: v2 diagnostics unavailable; preserve private ownership and inspect locally", file=sys.stderr)
        return 78


if __name__ == "__main__":
    sys.exit(main())
