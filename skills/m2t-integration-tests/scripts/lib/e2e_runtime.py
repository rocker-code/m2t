"""Evidence required before using or retiring a selected E2E project."""
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time

import database_lifecycle
import database_provision as db
import dependency_store
from environment import digest
import environment_lifecycle as lifecycle
from integration_operation import QUIET
import search_service
import shared_database as shared
from shared_database import docker

HOME = Path(__file__).resolve().parents[1]


def daemon():
    if (not os.environ.get("DOCKER_HOST", "unix:///var/run/docker.sock").startswith("unix:///")
            or not docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}").startswith("unix:///")
            or int(docker("version", "--format", "{{.Server.Version}}").split(".")[0]) < 28
            or docker("version", "--format", "{{.Server.Os}}/{{.Server.Arch}}") != "linux/amd64"):
        raise ValueError("local Docker 28+ required")
    value = docker("info", "--format", "{{.ID}}")
    if not value:
        raise ValueError("unknown daemon")
    return value


def image(source):
    command = '''
        set -euo pipefail
        M2T_HOME=$1 M2T_SOURCE=$2
        source "$M2T_HOME/lib/common.sh"
        source "$M2T_HOME/lib/image.sh"
        m2t_ensure_runner_image
        printf '%s' "$M2T_RUNNER_IMAGE_ID"
    '''
    runner = subprocess.check_output(["bash", "-c", command, "m2t", HOME, source], text=True)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", runner):
        raise ValueError("invalid runner image")
    docker("run", "--rm", "--network", "none", runner, "test", "-x", "/m2t/bin/m2t-e2e")
    return runner


def compose(path, expected, record):
    desired = record["search"]["desired"]
    env = {key: value for key, value in os.environ.items() if not key.startswith(("COMPOSE_", "M2T_"))}
    env.update(M2T_INSTANCE=expected["name"], M2T_WORKTREE=expected["identity"]["worktree"],
               M2T_ENVIRONMENT_DIGEST=expected["digest"], M2T_SANDBOX_ID=expected["identity"]["job"],
               M2T_RUNNER_IMAGE_ID=record["runner"], M2T_VENDOR_VOLUME=record["volume"],
               M2T_VENDOR_KEY=record["vendor"], M2T_DB_ENV_FILE=str(path / "database.env"),
               M2T_SHARED_DB_NETWORK=record["network"], M2T_MINIMUM_IMAGE=desired["reference"],
               M2T_MINIMUM_HEAP=desired["heap"])
    base = ["docker", "compose", "--env-file", "/dev/null", "-f", HOME / "compose/e2e.yaml",
            "-p", expected["name"]]
    # Both application containers mount /app. Docker copies the image tree
    # into a new volume on create; concurrent initial copies race on mkdir.
    subprocess.run([*base, "--parallel", "1", "create"], env=env, cwd=HOME, check=True)
    return base, env


def resources(expected):
    items = lifecycle.application(expected, e2e_owner=True)
    lifecycle.external_references(items)
    return sorted(items, key=lambda item: (item["kind"], item["role"]))


def ids(items):
    return {item["role"]: item["id"] for item in items if item["kind"] == "container"}


def topology(expected, record, items, *, started):
    project = expected["name"]
    private, public = project + "_default", project + "_publication"
    roles = ids(items)
    if (set(roles) != set(lifecycle.APPLICATION["e2e"][0]) or len(items) != 10
            or record.get("resources", items) != items):
        raise ValueError("incomplete or changed topology")
    internal = lifecycle.inspected("network", private)
    if internal["Driver"] != "bridge" or not internal["Internal"] or internal.get("Options"):
        raise ValueError("unsafe application network")
    publication = lifecycle.inspected("network", public)
    if (publication["Driver"] != "bridge" or publication["Internal"] or publication.get("Options")
            or set(publication.get("Containers", {})) - {roles["relay"]}
            or started and roles["relay"] not in publication.get("Containers", {})):
        raise ValueError("unexpected publisher network")
    port = None
    for role, identifier in roles.items():
        found = lifecycle.inspected("container", identifier)
        host, settings = found["HostConfig"], found["NetworkSettings"]
        config, status = found["Config"], found["State"]
        networks = {private}
        if role in ("runner", "http"):
            networks.add(record["network"])
            mounts = {(m["Destination"], m.get("Name"), m["RW"]) for m in found["Mounts"]}
            env = dict(kv.split("=", 1) for kv in config["Env"])
            if (mounts != {("/app", project + "_app", True), ("/app/src/vendor", record["volume"], False)}
                    or env.get("M2T_DB_NAME") != expected["database"] or env.get("M2T_DB_USER") != expected["account"]
                    or env.get("M2T_DB_HOST") != "m2t-database" or config["User"] != "m2t"
                    or config["Cmd"] != (["m2t-e2e", "serve"] if role == "http" else ["sleep", "infinity"])):
                raise ValueError("invalid application authority")
            if role == "http" and "e2e-http" not in settings["Networks"][private]["Aliases"]:
                raise ValueError("unexpected HTTP target")
        if role == "relay":
            networks.add(public)
            bindings = host["PortBindings"]
            if (found["Mounts"] or config["Cmd"] != ["php", "/m2t/bin/m2t-relay.php"]
                    or host["Sysctls"].get("net.ipv4.ip_forward") != "0"
                    or list(bindings) != ["8080/tcp"] or len(bindings["8080/tcp"]) != 1
                    or bindings["8080/tcp"][0]["HostIp"] != "127.0.0.1"):
                raise ValueError("publisher authority changed")
            if started:
                bound = settings["Ports"]
                if list(bound) != ["8080/tcp"] or len(bound["8080/tcp"]) != 1:
                    raise ValueError("ambiguous port")
                address = bound["8080/tcp"][0]
                port = int(address["HostPort"])
                if address["HostIp"] != "127.0.0.1" or not 1 <= port <= 65535 or record.get("port", port) != port:
                    raise ValueError("port changed")
        elif host.get("PortBindings") or any((settings.get("Ports") or {}).values()):
            raise ValueError("unexpected publication")
        if (host.get("PublishAllPorts") or host.get("Privileged") or set(settings["Networks"]) != networks
                or role in ("relay", "runner", "http") and found["Image"] != record["runner"]
                or status["Paused"] or status["Restarting"] or status["Dead"]
                or started and role != "http" and (not status["Running"]
                    or status.get("Health", {}).get("Status", "healthy") != "healthy")):
            raise ValueError("invalid service")
    return port


def quiet(identifier):
    if subprocess.run(["docker", "exec", identifier, "php", "-r", QUIET], timeout=10).returncode:
        raise BlockingIOError("runner has live processes")


def check_retirement(path, expected, items):
    if not items and not (path / "e2e.json").exists():
        return
    record = json.loads(db.read_private(path / "e2e.json"))
    if record["environment"] != expected["digest"] or record["daemon"] != daemon():
        raise ValueError("wrong environment")
    original = record.get("resources")
    if original is None and items:
        if not record.get("network") or any(lifecycle.inspected("container", cid)["State"]["Running"]
                                            for cid in ids(items).values()):
            raise ValueError("unverified active resources")
    if original and any(item not in original for item in items):
        raise ValueError("changed resources")
    runner = ids(items).get("runner")
    if runner and lifecycle.inspected("container", runner)["State"]["Running"]:
        quiet(runner)


def database(state, path, expected, record):
    infrastructure = shared.existing(state)
    if infrastructure["name"] + "-network" != record["network"]:
        raise ValueError("database network changed")
    with db.infrastructure_lock(state, infrastructure) as private:
        host, row, comment, auth = database_lifecycle.preflight(
            db.Admin(infrastructure), private, path, expected, infrastructure)
        if not (host["state"] == row["state"] == "ready" and comment and auth):
            raise ValueError("incomplete database")


def verify(state, path, expected, record):
    items = resources(expected)
    topology(expected, record, items, started=True)
    if search_service.check(expected, record["search"], ready=True) != record["minimum"]:
        raise ValueError("search backing changed")
    database(state, path, expected, record)
    quiet(ids(items)["runner"])
    verify_vendor(state, expected, record)


def verify_vendor(state, expected, record, *, current=False):
    # Existing-only path: status must not construct a Store or start a helper.
    namespace = digest({"version": 2, "state": str(state), "daemon": record["daemon"]})
    base = state / "dependencies-v2" / namespace
    key = record["vendor"]
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("invalid vendor key")
    revision = json.loads(db.read_private(base / "revisions" / (key + ".json")))
    volume = lifecycle.inspected("volume", record["volume"])
    labels = volume.get("Labels") or {}
    marker = json.loads(docker("exec", ids(record["resources"])["runner"], "cat",
                               "/app/src/vendor/" + dependency_store.MARKER))
    if (revision["inputs"]["composer_directory"] != record.get("magento_root", "src")
            or revision["volume"] != record["volume"] or revision["image"] != record["runner"]
            or marker != {"format": 2, "namespace": namespace, "image": record["runner"],
                          "digest": key, "token": revision["token"]}
            or labels.get("m2t.namespace") != namespace or labels.get("m2t.revision") != key
            or labels.get("m2t.build") != revision["token"]):
        raise ValueError("unverified vendor")
    if current:
        association = json.loads(db.read_private(base / "worktrees" / (expected["worktree_id"] + ".json")))
        return association["references"].get(expected["digest"]) == {
            "volume": record["volume"], "digest": key, "token": revision["token"]}
    return True


def probe(port, attempts=1):
    for attempt in range(attempts):
        if attempt:
            time.sleep(0.3)
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request("POST", "/graphql", '{"query":"{storeConfig{store_code}}"}',
                               {"Content-Type": "application/json", "Connection": "close"})
            response = connection.getresponse()
            data = response.read(65537)
            if response.status != 200 or len(data) > 65536:
                continue
            value = json.loads(data)
            code = value["data"]["storeConfig"]["store_code"]
            if "errors" not in value and isinstance(code, str) and code.strip():
                return True
        except (OSError, http.client.HTTPException, KeyError, ValueError, TypeError):
            pass
        finally:
            connection.close()
    return False
