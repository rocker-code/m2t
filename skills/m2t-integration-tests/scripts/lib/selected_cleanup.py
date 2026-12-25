"""Exact, existing-only GC. A preview is never authority for a later action."""
from contextlib import redirect_stderr
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import database_operation
import database_sql
import environment
import integration_operation
from lifecycle_cli import existing_locks
import logs
import project
import search_ownership
import search_service
from search_runtime import DockerExecutionError, docker


class Preserve(Exception):
    pass


def require(condition, reason="conflict"):
    if not condition:
        raise Preserve(reason)


def arguments(args):
    mode = None
    machine = False
    targets = []
    seen = set()
    tokens = iter(args)
    for option in tokens:
        if option == "--json" and not machine:
            machine = True
        elif option in ("--dry-run", "--yes") and not mode:
            mode = "preview" if option == "--dry-run" else "apply"
        elif option in ("--remove-exec", "--stop-search"):
            identifier = next(tokens, "")
            kind = "exec" if option == "--remove-exec" else "run"
            if (not logs.ID.fullmatch(identifier) or not identifier.startswith(kind + "-")
                    or identifier in seen):
                raise ValueError
            seen.add(identifier)
            targets.append((option[2:], identifier))
        else:
            raise ValueError
    if not targets or not mode:
        raise ValueError
    return mode, machine, targets


def root_for(state, start):
    root, configured = project.locate(start)
    if configured:
        return root
    directory = Path(start).resolve(strict=True)
    # As in exec, a stray .git marker in an ancestor is not a Git checkout.
    tool = environment.selection(directory)
    if project.metadata(root / ".git") and tool["identity"]["project"]["kind"] == "git":
        return root
    # Explicit custom Composer roots can sit inside another Composer tree.
    # Never promote such a selection to its parent.
    if os.path.lexists(state / "environments-v2" / tool["name"]):
        return directory
    for path in (directory, *directory.parents):
        if (path / "src/composer.json").is_file():
            return path
        if (path / "composer.json").is_file():
            return path.parent if path.name == "src" else path
    return directory  # Custom Composer root; still needs exact ownership.


def read(fd, name):
    with logs.private_file(fd, name) as stream:
        data = stream.read(logs.MAX_METADATA + 1)
    require(len(data) <= logs.MAX_METADATA, "unproven")
    return data


def document(fd, name):
    return json.loads(read(fd, name), object_pairs_hook=logs.unique_object)


def verify_manifest(fd, raw, artifacts):
    names = ["output.log", "junit.xml", "timings.tsv"]
    require([item["name"] for item in artifacts] == names, "unproven")
    hashes = {"run.json": hashlib.sha256(raw).hexdigest()}
    for item in artifacts:
        name = item["name"]
        require(item["partial"] is False, "unproven")
        if name == "junit.xml" and item["status"] == "absent":
            try:
                os.stat(name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise Preserve("conflict")
        require(item["status"] == "present" and type(item["bytes"]) is int, "unproven")
        with logs.private_file(fd, name) as stream:
            require(os.fstat(stream.fileno()).st_size == item["bytes"], "unproven")
            checksum = hashlib.sha256()
            for block in iter(lambda: stream.read(logs.BLOCK), b""):
                checksum.update(block)
        require(checksum.hexdigest() == item["sha256"], "unproven")
        hashes[name] = item["sha256"]
    manifest = "".join(f"{value}  {key}\n" for key, value in hashes.items())
    require(read(fd, "SHA256SUMS") == manifest.encode(), "unproven")


def locked_proof(state, expected, identifier):
    root = expected["identity"]["worktree"]
    with logs.directory(state.parent, "environments-v2", expected["name"], sealed_state=True) as fd:
        require(document(fd, "ownership.json") == expected)
        for name in ("lifecycle-deletion.json", "database-deletion.json"):
            try:
                os.stat(name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise Preserve("conflict")
        if identifier.startswith("run-"):
            use = search_service.read_use(state / "environments-v2" / expected["name"], expected)
            require(use, "unproven")
            require(use["run"] == identifier, "superseded")
            host = document(fd, "database.json")
            namespace = environment.digest({"version": 2, "state": str(state), "daemon": use["daemon"]})
            require(host["version"] == 2 and host["environment"] == expected
                    and host["infrastructure"] == namespace and host["state"] == "ready"
                    and re.fullmatch("[a-f0-9]{64}", host["token"]))
            operation = database_operation.validate(document(fd, "database-operation.json"), expected, host)
            require(operation["state"] == "published" and operation["status"] == 0
                    and operation["invocation"] == identifier)

    with logs.directory(state.parent, logs.store_for(identifier), identifier, sealed_state=True) as fd:
        if identifier.startswith("exec-"):
            role, saved, digest, namespace, daemon, token, image, end = read(fd, "helper").decode().split("\n")
            require(role == "exec-tool" and saved == identifier and digest == expected["digest"] and not end
                    and namespace == hashlib.sha256(os.fsencode(state)).hexdigest()[:32]
                    and re.fullmatch("[a-f0-9]{32}", token) and re.fullmatch("sha256:[a-f0-9]{64}", image))
            require(logs.association(fd, identifier)[1] == Path(root))
            cid = read(fd, "helper.cid").decode().removesuffix("\n")
            require(re.fullmatch("[a-f0-9]{64}", cid), "unproven")
            log = state / "executions" / identifier / "output.log"
            result = re.fullmatch(rb"execution=" + identifier.encode() +
                                  rb"\nstatus=([0-9]{1,3})\nphase=[^\n]*\nduration=(?:[0-9]+ms|unavailable)\nlog="
                                  + re.escape(os.fsencode(log)) + rb"\n", read(fd, "result"))
            require(result and int(result[1]) <= 255, "unproven")
            with logs.private_file(fd, "output.log"):
                pass
            return dict(daemon=daemon, token=token, namespace=namespace, image=image, cid=cid)

        raw = read(fd, "run.json")
        kind, owner, _ = logs.run_start(raw, identifier)
        require(kind == "test", "unsupported")
        run = json.loads(raw)
        require(owner == root and run["process"]["instance"] == expected["name"]
                and run["terminal"] is True and run["state"] == "passed"
                and type(run["exit_code"]) is int and run["exit_code"] == 0
                and run["verification"]["source"] == "final-record"
                and run["environment"]["runner_image_id"] == operation["image"]
                and run["environment"]["search"] == use["search"])
        verify_manifest(fd, raw, run["artifacts"])
        return {**use, "cid": use["search"]["container_id"], "operation": operation,
                "record": hashlib.sha256(raw).hexdigest()}


def probe(*args):
    return docker(*args, timeout=15)


def inactive(state, statuses):
    return (state["Status"] in statuses and state["Running"] is False
            and type(state["Pid"]) is int and state["Pid"] == 0
            and all(state[key] is False for key in ("Paused", "Restarting", "Dead")))


def helper_present(proof):
    cid, token = proof["cid"], proof["token"]
    name = "/m2t-exec-" + token
    matches = []
    for selector in ("id=" + cid, "name=^" + name + "$", "label=m2t.invocation=" + token):
        matches.append(probe("ps", "-aq", "--no-trunc", "--filter", selector).splitlines())
    if not any(matches):
        return False
    require(all(ids == [cid] for ids in matches))
    found = search_ownership.inspect("container", cid)
    labels = found["Config"]["Labels"]
    require(found["Id"] == cid and found["Name"] == name and found["Image"] == proof["image"]
            and labels["m2t.kind"] == "exec-tool" and labels["m2t.namespace"] == proof["namespace"]
            and labels["m2t.invocation"] == token and found["HostConfig"]["AutoRemove"] is True
            and found["HostConfig"]["NetworkMode"] == "none")
    require(inactive(found["State"], ("created", "exited")), "active")
    return True


def search_running(state, expected, proof):
    operation, search = proof["operation"], proof["search"]
    database_sql.assert_clients_quiet(state / "environments-v2" / expected["name"], expected, docker=probe)
    require(integration_operation.runner_ids(expected, probe) == {operation["runtime"]})
    integration_operation.runtime(expected, operation["runtime"], operation["image"], docker=probe)
    current = search_ownership.observe(expected, search, search_service.checked_image(search),
                                       original=search, runner=operation["runtime"])
    require(current and current["container_id"] == proof["cid"])
    found = search_ownership.inspect("container", proof["cid"])
    host, process = found["HostConfig"], found["State"]
    require(found["Id"] == proof["cid"] and process["StartedAt"] == proof["started"]
            and host["AutoRemove"] is False and host["RestartPolicy"]["Name"] in ("", "no"))
    if inactive(process, ("exited",)):
        return False
    require(process["Status"] == "running" and process["Running"] is True
            and type(process["Pid"]) is int and process["Pid"] > 0
            and all(process[k] is False for k in ("Paused", "Restarting", "Dead"))
            and process["Health"]["Status"] == "healthy", "active")
    return True


def observe(state, expected, proof):
    require(search_service.daemon_id() == proof["daemon"])
    if "token" in proof:
        eligible = helper_present(proof)
    else:
        eligible = search_running(state, expected, proof)
    require(search_service.daemon_id() == proof["daemon"])
    return eligible


def decide(state, root, selection, identifier, apply):
    helper = identifier.startswith("exec-")
    scope = "tool" if helper else "integration"
    expected = environment.record_for({**selection(root)["identity"], "scope": scope})
    locks = state / "locks"
    with logs.directory(state.parent, "locks", sealed_state=True) as fd:
        require(not os.fstat(fd).st_mode & 0o077, "unproven")
    with logs.directory(state.parent, logs.store_for(identifier), identifier, sealed_state=True) as fd:
        if helper:
            fields = read(fd, "helper").decode().splitlines()
            require(fields not in (["persistent"], ["preflight"]), "unsupported")
            token = fields[5]
            require(re.fullmatch("[a-f0-9]{32}", token), "unproven")
            paths = [locks / (token + ".lock")]
        else:
            paths = [state / "runs" / identifier / "lock"]
    paths.extend([locks / ("v2-admission-" + expected["worktree_id"] + ".lock"),
                  locks / (expected["name"] + ".lock")])
    if not helper:
        paths.append(state / "runs" / identifier / "update.lock")
    require(all(os.path.lexists(path) for path in paths), "unproven")
    with existing_locks(paths) as descriptors:
        proof = None
        for _ in range(2 if apply else 1):
            require(selection(root)["worktree_id"] == expected["worktree_id"])
            require(all(os.path.samestat(os.fstat(fd), path.lstat()) for fd, path in zip(descriptors, paths)))
            current = locked_proof(state, expected, identifier)
            require(not helper or current["token"] == token)
            require(proof is None or current == proof)
            proof = current
            if not observe(state, expected, proof):
                return ("absent", "not_found") if helper else ("already_stopped", "already_stopped")
        if not apply:
            return ("would_remove" if helper else "would_stop"), "verified"
        # Bound the client, never ask the daemon to escalate a slow stop to KILL.
        action = ("rm",) if helper else ("stop", "--signal", "TERM", "--timeout", "-1")
        try:
            docker(*action, proof["cid"], timeout=30)
        except subprocess.TimeoutExpired:
            return "failed", "unconfirmed"
        except (RuntimeError, OSError):
            return "failed", "action_failed"
        try:
            if not observe(state, expected, proof):
                return ("removed" if helper else "stopped"), "verified"
        except (Preserve, *INSPECTION_ERRORS):
            pass
        return "failed", "unconfirmed"


INSPECTION_ERRORS = (KeyError, TypeError, IndexError, AttributeError, OSError, ValueError,
                     RuntimeError, subprocess.SubprocessError, SystemExit)


def main(selection, explicit, start, *args):
    try:
        mode, machine, targets = arguments(args)
    except ValueError:
        print("m2t gc selected: expected distinct --remove-exec/--stop-search IDs and --dry-run or --yes", file=sys.stderr)
        return 64
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "m2t"
    try:
        root = root_for(state, start if explicit == "1" else os.getcwd())
    except (OSError, RuntimeError, ValueError, project.Problem):
        root = None
    results = []
    code = 0
    for action, identifier in targets:
        try:
            require(root and state.is_absolute() and ".." not in state.parts, "unproven")
            # The existing log reader has its own CLI diagnostics and exit codes.
            with redirect_stderr(io.StringIO()):
                status, reason = decide(state, root, selection, identifier, mode == "apply")
        except Preserve as error:
            status, reason = "preserved", str(error)
        except (integration_operation.LivenessProbeError, DockerExecutionError,
                RuntimeError, subprocess.SubprocessError):
            status, reason = "failed", "inspection_failed"
        except BlockingIOError:
            status, reason = "preserved", "busy"
        except INSPECTION_ERRORS:
            status, reason = "preserved", "unproven"
        if status in ("preserved", "failed"):
            code = max(code, 73 if reason in ("busy", "active") else 78)
        results.append(dict(id=identifier, action=action, status=status, reason=reason))
    if machine:
        print(json.dumps(dict(mode=mode, results=results)))
    else:
        for result in results:
            print(mode, result["id"], result["action"], result["status"], result["reason"])
    return code
