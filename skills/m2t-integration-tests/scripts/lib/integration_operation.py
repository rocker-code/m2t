"""Host-only integration journal adapter. Caller retains environment locks."""
import argparse
import json
from pathlib import Path
import secrets
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import database_operation as operation
import database_provision as db
from environment import identity
import shared_database as shared


QUIET = r'''
$self=getmypid();
foreach(glob("/proc/[0-9]*",GLOB_ONLYDIR) as $path) {
    $pid=(int)basename($path);
    if($pid===$self) continue;
    $stat=@file_get_contents("$path/stat");
    if($stat===false) {if(is_dir($path)) exit(73); continue;}
    $fields=explode(" ",substr($stat,strrpos($stat,")")+2));
    if(in_array($fields[0],["Z","X"],true)) continue;
    $raw=@file_get_contents("$path/cmdline");
    if($raw===false) exit(73);
    $args=explode("\0",rtrim($raw,"\0"));
    if($pid===1 && $args===["/usr/bin/tini","--","sleep","infinity"]) continue;
    if($fields[1]==="1" && $args===["sleep","infinity"]) continue;
    exit(73);
}
'''


class ReadinessError(RuntimeError):
    """Explicit PHP/helper capability proof failed, distinct from busy."""


class LivenessProbeError(BlockingIOError):
    """Keep legacy callers blocked while distinguishing a failed probe from activity."""


class TerminalReceiptError(ValueError):
    """Missing/invalid terminal authority, never interchangeable with success."""


def readiness(container):
    try:
        probe = subprocess.run(
            ["docker", "exec", container, "php", "/m2t/bin/m2t-operation-receipt.php", "ready"],
            capture_output=True, check=False, timeout=10,
        )
        if probe.returncode:
            raise ReadinessError("runner PHP/helper readiness failed")
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReadinessError("runner PHP/helper readiness unavailable or timed out") from error


def verify_authority(expected, found, container, image, *, service="runner", allow_stopped=False):
    """Check identity and mounts without executing anything in the container."""
    labels = found["Config"].get("Labels", {})
    state = found["State"]
    wanted = {
        "m2t.environment": expected["digest"], "m2t.instance": expected["name"],
        "m2t.worktree": expected["identity"]["worktree"],
        "com.docker.compose.project": expected["name"],
        "com.docker.compose.service": service,
    }
    if (
        found["Id"] != container or found["Image"] != image
        or state.get("Paused") or state.get("Restarting") or state.get("Dead")
        or (not state["Running"] and (not allow_stopped or state["Status"] not in ("created", "exited")))
        or (state["Running"] and state.get("Status", "running") != "running")
        or not all(labels.get(key) == value for key, value in wanted.items())
    ):
        raise ValueError("integration operation immutable runtime conflicts")
    env = dict(item.split("=", 1) for item in found["Config"].get("Env", []) if "=" in item)
    source = [item for item in found["Mounts"] if item["Destination"] == "/src"]
    state_mount = [item for item in found["Mounts"] if item["Destination"] == "/m2t/state"]
    if (
        env.get("M2T_DB_NAME") != expected["database"]
        or env.get("M2T_DB_USER") != expected["account"]
        or env.get("M2T_DB_HOST") != "m2t-database"
        or any(key in env for key in ("MARIADB_ROOT_PASSWORD", "MYSQL_ROOT_PASSWORD"))
        or len(source) != 1 or source[0]["Type"] != "bind" or source[0]["RW"]
        or source[0]["Source"] != expected["identity"]["worktree"]
        or len(state_mount) != 1 or state_mount[0]["Type"] != "volume"
        or not state_mount[0]["RW"] or state_mount[0]["Name"] != expected["name"] + "_state"
    ):
        raise ValueError("integration operation runtime authority/database configuration conflicts")


def runtime(expected, container, image, allow_stopped=False, *, docker=None):
    found = json.loads((docker or shared.docker)("inspect", "--type", "container", container))[0]
    verify_authority(expected, found, container, image, allow_stopped=allow_stopped)
    if not found["State"]["Running"]:
        return
    # Compose running is not PHP/helper readiness. This selected-lock probe
    # completes before the strict quiet probe; no periodic activity is exempted.
    readiness(container)
    try:
        probe = subprocess.run(["docker", "exec", container, "php", "-r", QUIET],
                               capture_output=True, check=False, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LivenessProbeError("integration operation liveness unverifiable") from error
    if probe.returncode == 73:
        raise BlockingIOError("integration operation runtime active or liveness ambiguous")
    if probe.returncode:
        raise LivenessProbeError("integration operation liveness probe failed")


def runner_ids(expected, docker):
    ids = docker("ps", "-aq", "--no-trunc", "--filter",
                 "label=m2t.environment=" + expected["digest"],
                 "--filter", "label=com.docker.compose.service=runner").splitlines()
    # A same-name or project-owned runner with conflicting labels is not absent.
    project = expected["name"]
    ids = set(ids)
    ids.update(docker("ps", "-aq", "--no-trunc", "--filter",
                      "name=^/" + project + "-runner-1$").splitlines())
    ids.update(docker("ps", "-aq", "--no-trunc", "--filter",
                      "label=com.docker.compose.project=" + project,
                      "--filter", "label=com.docker.compose.service=runner").splitlines())
    return ids


def selected_runtime(expected, image=None, allow_missing=False):
    ids = runner_ids(expected, shared.docker)
    if not ids and allow_missing:
        return None
    if len(ids) != 1:
        raise BlockingIOError("integration operation runtime selection ambiguous")
    container, = ids
    if image is None:
        image = json.loads(shared.docker("inspect", "--type", "container", container))[0]["Image"]
    runtime(expected, container, image, allow_stopped=allow_missing)
    return container


def completion(expected, value):
    runtime(expected, value["runtime"], value["image"])
    try:
        probe = subprocess.run(
            ["docker", "exec", value["runtime"], "php", "/m2t/bin/m2t-operation-receipt.php", "read"],
            capture_output=True, check=False, timeout=10,
        )
        if probe.returncode or len(probe.stdout) > 4096:
            raise TerminalReceiptError("durable terminal receipt missing/invalid")
        result = json.loads(probe.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise TerminalReceiptError("durable terminal receipt missing/invalid") from error
    if (
        not isinstance(result, dict)
        or set(result) != {"version", "environment", "invocation", "nonce", "runtime", "image", "status"}
        or type(result.get("version")) is not int or result["version"] != 1
        or any(result.get(key) != value[key] for key in
               ("environment", "invocation", "nonce", "runtime", "image"))
        or type(result.get("status")) is not int or not 0 <= result["status"] <= 255
    ):
        raise TerminalReceiptError("integration operation lacks attributed completion; intent alone is insufficient")
    return {**operation.binding(value), "status": result["status"]}


def finish(state, expected, infrastructure, value, observed_status=None):
    # Probe/read the exact runtime outside the short-lived administrative lock.
    if value["state"] in ("completed", "attested", "published"):
        runtime(expected, value["runtime"], value["image"])
        result = {**operation.binding(value), "status": value["status"]}
    else:
        result = completion(expected, value)
    if observed_status is not None and result["status"] != observed_status:
        raise ValueError("integration observed exit differs from attributed completion")
    path = state / "environments-v2" / expected["name"]
    publish_command = [
        "docker", "exec", "-e", "M2T_DB_OPERATION=" + value["nonce"],
        "-e", "M2T_RUN_ID=" + value["invocation"], value["runtime"], "m2t-integration-publish",
    ]
    if result["status"] == 0 and value["state"] != "published":
        # Verify staged inputs/schema/generated backing before reconciling even
        # an authorized empty marker. This mode publishes no success receipts.
        subprocess.run([*publish_command, "--verify-only"], check=True, timeout=60)
        runtime(expected, value["runtime"], value["image"])
    with db.infrastructure_lock(state, infrastructure) as private:
        admin = db.Admin(infrastructure)
        if value["state"] == "published":
            operation.published(admin, path, expected, infrastructure, value)
            return
        # Attestation is not a claim of successful tests or application setup.
        attested = operation.attest(admin, path, expected, infrastructure, result)
    if result["status"] != 0:
        return
    # No PHP test execution is replayed by finalization/recovery.
    runtime(expected, value["runtime"], value["image"])
    subprocess.run(publish_command, check=True, timeout=60)
    with db.infrastructure_lock(state, infrastructure):
        operation.published(db.Admin(infrastructure), path, expected, infrastructure, attested)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("begin", "finish", "recover", "idle"))
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--composer-dir")
    parser.add_argument("--infrastructure", type=Path, required=True)
    parser.add_argument("--invocation")
    parser.add_argument("--image")
    parser.add_argument("--status", type=int)
    args = parser.parse_args()
    try:
        expected = identity(args.worktree, "integration", "", args.composer_dir)
        path = args.state / "environments-v2" / expected["name"]
        infrastructure = json.loads(db.read_private(args.infrastructure))
        journal = path / "database-operation.json"
        if args.action == "recover":
            # Check existing liveness before Compose may replace or refresh any
            # runtime. A completed prior journal does not authorize killing it.
            selected_runtime(expected, allow_missing=True)
        if args.action in ("begin", "idle"):
            if not args.image:
                raise ValueError("candidate runner image is required")
            container = selected_runtime(expected, args.image)
            if args.action == "idle":
                return 0
            nonce = secrets.token_hex(32)
            with db.infrastructure_lock(args.state, infrastructure):
                value = operation.authorize(db.Admin(infrastructure), path, expected, infrastructure,
                                            args.invocation, container, args.image, nonce)
            print(value["nonce"])
        elif journal.exists() or journal.is_symlink():
            value = json.loads(db.read_private(journal))
            host = json.loads(db.read_private(path / "database.json"))
            operation.validate(value, expected, host)
            if args.action == "finish" and value["invocation"] != args.invocation:
                raise ValueError("integration operation invocation changed")
            with db.infrastructure_lock(args.state, infrastructure):
                _, local, remote = operation.pair(db.Admin(infrastructure), path, expected, host)
                if local == remote and (
                    local["state"] == "published"
                    or local["state"] == "attested" and local["status"] != 0
                ):
                    return 0
            # A receipt from a different/stale invocation can never authorize
            # recovery. A crash without attributable completion remains blocked.
            finish(args.state, expected, infrastructure, value,
                   args.status if args.action == "finish" else None)
        return 0
    except TerminalReceiptError:
        print("m2t: durable terminal receipt missing/invalid/conflicting; preserve exact invocation", file=sys.stderr)
        return 78
    except ReadinessError:
        print("m2t: runner PHP/helper readiness failed or timed out; preserve runtime", file=sys.stderr)
        return 69
    except BlockingIOError:
        print("m2t: integration ownership operation busy; liveness must be reconciled", file=sys.stderr)
        return 73
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        print("m2t: integration ownership operation incomplete/unverifiable; preserve journal and reconcile exact invocation", file=sys.stderr)
        return 78


if __name__ == "__main__":
    sys.exit(main())
