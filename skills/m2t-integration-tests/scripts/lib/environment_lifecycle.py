"""Exact, read-only resource inventory shared by lifecycle commands.

Host records select ownership; labels alone never select PHP generations.
Shared infrastructure and dependency volumes are not deletion candidates.
"""
import json
import os
from pathlib import Path
import re
import stat
import subprocess

import database_provision as db
from database_provision import read_private
import database_lifecycle
from environment import checked_record, check_private_directory, digest, list_owned, private_directory
import integration_operation
import php_runtime
from shared_database import docker
import shared_database

APPLICATION = {
    "integration": (("runner", "search", "amqp"),
                    ("app", "generated", "testmodules", "sandbox", "var", "state", "search")),
    "graphql": (("runner", "http", "search", "amqp", "valkey"),
                ("app", "generated", "var", "state", "search")),
    "e2e": (("runner", "http", "relay", "search", "amqp", "valkey"), ("app", "search")),
}


def legacy_name(worktree, scope, job=""):
    import hashlib
    slug = re.sub(b"-+", b"-", re.sub(b"[^a-z0-9-]", b"-",
                  (Path(worktree).name + "\n").encode().lower()))[:20].strip(b"-").decode() or "wt"
    if scope == "integration":
        return "m2t-" + slug + "-" + hashlib.sha256(worktree.encode()).hexdigest()[:8]
    return "m2t-gql-" + slug + "-" + hashlib.sha256((worktree + "\0" + job).encode()).hexdigest()[:16]


def legacy_resources(worktree, known, scope=None, job=""):
    if scope == "e2e":
        return []
    groups = {}
    for kind, command in (
        ("container", ("ps", "-aq", "--no-trunc")),
        ("volume", ("volume", "ls", "-q")),
        ("network", ("network", "ls", "-q", "--no-trunc")),
    ):
        ids = docker(*command, "--filter", "label=m2t.worktree=" + worktree,
                     "--filter", "label=m2t.instance").splitlines()
        for identifier in ids:
            found = inspected(kind, identifier)
            labels = found["Config"].get("Labels", {}) if kind == "container" else found.get("Labels", {})
            if labels.get("m2t.environment"):
                if labels["m2t.environment"] not in known:
                    raise ValueError("v2 resource lacks private environment provenance")
                continue
            project = labels.get("m2t.instance")
            if project == legacy_name(worktree, "integration"):
                selected_scope, selected_job = "integration", ""
                if labels.get("m2t.scope") not in (None, "integration"):
                    raise ValueError("legacy scope labels conflict")
            else:
                token = labels.get("m2t.sandbox-id")
                candidates = ("", "local") if token == "local" else (token,)
                matches = [value for value in candidates if isinstance(value, str)
                           and (not value or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value))
                           and project == legacy_name(worktree, "graphql", value)]
                if labels.get("m2t.scope") != "graphql" or len(matches) != 1:
                    raise ValueError("legacy project identity cannot be verified")
                selected_scope, selected_job = "graphql", matches[0]
            if scope is not None and (scope != selected_scope or job != selected_job):
                continue
            if (
                labels.get("m2t.worktree") != worktree
                or labels.get("com.docker.compose.project") != project
            ):
                raise ValueError("legacy resource ownership conflicts")
            services, roles = APPLICATION[selected_scope]
            if kind == "container":
                role = labels.get("com.docker.compose.service")
                if role not in (*services, "db") or found["Name"] != "/" + project + "-" + role + "-1":
                    raise ValueError("unexpected legacy container")
                if role == "http" and found["State"]["Running"]:
                    raise BlockingIOError("legacy HTTP must be quiesced before migration")
                if role == "runner" and found["State"]["Running"]:
                    try:
                        probe = subprocess.run(["docker", "exec", found["Id"], "php", "-r", integration_operation.QUIET],
                                               capture_output=True, check=False, timeout=10)
                    except subprocess.TimeoutExpired as error:
                        raise BlockingIOError("legacy runner liveness unverifiable") from error
                    if probe.returncode:
                        raise BlockingIOError("legacy runner active or unverifiable")
            elif kind == "volume":
                role = labels.get("com.docker.compose.volume")
                if role not in roles or found["Name"] != project + "_" + role:
                    raise ValueError("unexpected legacy volume")
            else:
                role = "default"
                if found["Name"] != project + "_default":
                    raise ValueError("unexpected legacy network")
            group = groups.setdefault(project, {"project": project, "worktree": worktree,
                                                "scope": selected_scope, "job": selected_job, "resources": []})
            group["resources"].append(resource(kind, found, role))
    return [groups[name] for name in sorted(groups)]


def inspected(kind, identifier):
    args = ("inspect", "--type", "container", identifier) if kind == "container" else (kind, "inspect", identifier)
    return json.loads(docker(*args))[0]


def resource(kind, value, role):
    labels = value["Config"].get("Labels", {}) if kind == "container" else value.get("Labels", {})
    name = value["Name"].lstrip("/") if kind == "container" else value["Name"]
    identifier = value["Id"] if kind in ("container", "network") else name
    return {
        "kind": kind, "id": identifier, "name": name, "role": role,
        "fingerprint": digest({
            "id": identifier, "created": value.get("Created", value.get("CreatedAt")),
            "labels": labels, "image": value.get("Image"),
            "driver": value.get("Driver"), "options": value.get("Options"),
        }),
    }


def verify_snapshot(item):
    found = inspected(item["kind"], item["id"])
    current = resource(item["kind"], found, item["role"])
    if current != item:
        raise ValueError("selected lifecycle resource identity changed")
    return found


def verify_browser(found, project):
    host = found["HostConfig"]
    config = found["Config"]
    mounts = [m for m in found["Mounts"] if m["Type"] != "tmpfs"]
    if (host["NetworkMode"] != "none" or host.get("PortBindings") or host.get("Privileged")
            or not host["ReadonlyRootfs"] or host["CapDrop"] != ["ALL"] or host.get("CapAdd")
            or not set(host["SecurityOpt"] or ()).intersection({"no-new-privileges:true", "no-new-privileges"})
            or config["User"] != "10001:10001" or config["Entrypoint"] != ["sleep"]
            or config["Cmd"] != ["infinity"] or host["PidsLimit"] != 256
            or host["NanoCpus"] != 2_000_000_000 or host["Memory"] != 1536 * 1024**2
            or host["ShmSize"] != 512 * 1024**2 or len(mounts) != 1
            or mounts[0]["Type"] != "volume" or mounts[0]["Name"] != project + "_channels"
            or mounts[0]["Destination"] != "/etc/chromium/policies/managed"
            or any(key.startswith(("M2T_DB_", "COMPOSER_AUTH=")) for key in config["Env"])):
        raise ValueError("unsafe browser configuration")


def application(expected, *, e2e_owner=False, api_images=None):
    project = expected["name"]
    services, roles = APPLICATION[expected["identity"]["scope"]]
    browser = api_images is not None and "browser" in api_images
    if browser:
        if expected["identity"]["scope"] != "graphql" or not re.fullmatch("functional-[a-f0-9]{32}", expected["identity"]["job"]):
            raise ValueError("wrong browser scope")
        services += ("browser",)
        roles += ("channels",)
    wanted = {
        "m2t.instance": project, "m2t.environment": expected["digest"],
        "m2t.worktree": expected["identity"]["worktree"],
        "com.docker.compose.project": project,
    }
    values = []
    e2e = expected["identity"]["scope"] == "e2e"
    if e2e or api_images is not None:
        wanted.update({"m2t.scope": expected["identity"]["scope"], "m2t.sandbox-id": expected["identity"]["job"]})
    containers = set(docker("ps", "-aq", "--no-trunc", "--filter",
                            "label=com.docker.compose.project=" + project).splitlines())
    for service in services:
        containers.update(docker("ps", "-aq", "--no-trunc", "--filter",
                                 "name=^/" + project + "-" + service + "-1$").splitlines())
    for identifier in sorted(containers):
        found = inspected("container", identifier)
        labels = found["Config"].get("Labels", {})
        service = labels.get("com.docker.compose.service")
        if (
            not all(labels.get(key) == value for key, value in wanted.items())
            or service not in services or found["Name"] != "/" + project + "-" + service + "-1"
        ):
            raise ValueError("application lifecycle container ownership conflicts")
        if e2e and found["State"]["Running"] and not e2e_owner:
            raise BlockingIOError("active E2E service requires exact confirmed retirement")
        if api_images is not None:
            role = {"http": "runner", "valkey": "cache"}.get(service, service)
            image = api_images[role]["id"]
            if (not re.fullmatch("[a-f0-9]{64}", identifier) or identifier != found["Id"]
                    or not re.fullmatch("sha256:[a-f0-9]{64}", image) or found["Image"] != image):
                raise ValueError("API service identity changed")
            if service == "browser":
                verify_browser(found, project)
            if service in ("runner", "http"):
                integration_operation.verify_authority(expected, found, identifier, image,
                                                       service=service, allow_stopped=True)
                mounts = {m["Destination"]: m for m in found["Mounts"]}
                if mounts["/app"]["Name"] != project + "_app" or mounts["/app/src/vendor"]["RW"]:
                    raise ValueError("API service mounts changed")
                if browser and service == "runner":
                    channel = mounts["/m2t/channels"]
                    if channel["Type"] != "volume" or not channel["RW"] or channel["Name"] != project + "_channels":
                        raise ValueError("Functional channel changed")
        elif not e2e and service == "runner" and found["State"]["Running"]:
            # Verifies immutable runtime, scoped configuration, source authority
            # and absence of unclassified/attributed active processes.
            integration_operation.runtime(expected, found["Id"], found["Image"])
        elif not e2e and service == "http" and found["State"]["Running"]:
            # Do not guess whether a PHP server currently has an in-flight
            # request. New coordinator runs leave HTTP quiesced after hygiene.
            raise BlockingIOError("HTTP liveness must be quiesced before deletion")
        values.append(resource("container", found, service))
    filters = ("--filter", "name=^" + project + "_") if api_images is not None else ()
    existing_volumes = set(docker("volume", "ls", "--format", "{{.Name}}", *filters).splitlines())
    existing_networks = set(docker("network", "ls", "--format", "{{.Name}}", *filters).splitlines())
    for kind, names, existing in (
        ("volume", (project + "_" + role for role in roles), existing_volumes),
        ("network", (project + "_default", project + "_publication") if e2e else (project + "_default",), existing_networks),
    ):
        for name in names:
            if name not in existing:
                continue
            found = inspected(kind, name)
            if not all(found.get("Labels", {}).get(key) == value for key, value in wanted.items()):
                raise ValueError("application lifecycle storage ownership conflicts")
            role = name.removeprefix(project + "_")
            if kind == "volume" and role == "search":
                search_containers = {item["id"] for item in values
                                     if item["kind"] == "container" and item["role"] == "search"}
                references = set(docker("ps", "-aq", "--no-trunc", "--filter",
                                        "volume=" + name).splitlines())
                if references - search_containers:
                    raise BlockingIOError("selected search backing has a non-search reference")
            values.append(resource(kind, found, role))
    return values


def php_generations(path, expected):
    base = path / "php-runtimes"
    if not base.exists() and not base.is_symlink():
        return []
    info = base.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("invalid PHP runtime catalog")
    values = []
    for record_path in sorted(base.glob("*.json")):
        if record_path.name.endswith(".invocation.json"):
            continue
        record = json.loads(read_private(record_path))
        config = record["config"]
        key = digest(config)
        name = expected["name"] + "-php-" + key[:16]
        volume = name + "-workspace"
        if (
            set(config) != {"version", "environment", "image", "vendor", "directory", "uid", "gid", "protocol"}
            or config["version"] != 2 or config["protocol"] not in (2, 3)
            or config["environment"] != expected["digest"] or record_path.name != key + ".json"
            or record["name"] != name or record["volume"] != volume
            or not re.fullmatch(r"[a-f0-9]{64}", record.get("token", ""))
        ):
            raise ValueError("PHP lifecycle host provenance conflicts")
        wanted = {
            "m2t.kind": "php-runtime-v2", "m2t.environment": expected["digest"],
            "m2t.worktree": expected["identity"]["worktree"],
            "m2t.runtime": key, "m2t.ownership": record["token"],
        }
        found = php_runtime.inspect("container", name)
        if found is not None:
            labels = found["Config"].get("Labels", {})
            if (
                not all(labels.get(k) == v for k, v in wanted.items())
                or record["container_id"] not in (None, found["Id"])
                or found["Image"] != config["image"]
            ):
                raise ValueError("PHP lifecycle runtime identity conflicts")
            if found["State"]["Running"]:
                # check never signals anything; unknown processes block all
                # selected deletion before the first resource is removed.
                try:
                    probe = subprocess.run(
                        ["docker", "exec", "-u", f'{config["uid"]}:{config["gid"]}', found["Id"],
                         "m2t-php-process", "check", "0" * 32],
                        capture_output=True, check=False, timeout=10,
                    )
                    # The invocation helper deliberately checks only its UID
                    # and never signals another user's processes. Teardown
                    # additionally requires the whole container to be quiet:
                    # a root/other-UID exec is not permission to remove it.
                    if not probe.returncode:
                        probe = subprocess.run(
                            ["docker", "exec", "-u", "0:0", found["Id"],
                             "php", "-r", integration_operation.QUIET],
                            capture_output=True, check=False, timeout=10,
                        )
                except subprocess.TimeoutExpired as error:
                    raise BlockingIOError("PHP runtime liveness unverifiable") from error
                if probe.returncode:
                    raise BlockingIOError("PHP runtime has active or unclassified processes")
            values.append(resource("container", found, "php-runtime"))
        found = php_runtime.inspect("volume", volume)
        if found is not None:
            if found.get("Labels") != wanted:
                raise ValueError("PHP lifecycle workspace identity conflicts")
            values.append(resource("volume", found, "php-workspace"))
    return values


def external_references(resources):
    owned = {value["id"] for value in resources if value["kind"] == "container"}
    for item in resources:
        if item["kind"] == "volume":
            references = set(docker("ps", "-aq", "--no-trunc", "--filter", "volume=" + item["id"]).splitlines())
            if references - owned:
                raise BlockingIOError("selected workspace has an external container reference")
        elif item["kind"] == "network":
            references = set(inspected("network", item["id"]).get("Containers", {}))
            if references - owned:
                raise BlockingIOError("selected network has an external container reference")


def plan(state, worktree, scope=None, job=""):
    return plan_catalog(state, list_owned(state, worktree), scope, job)


def plan_catalog(state, catalog, scope=None, job="", *, api_images=None):
    """Validated private catalog entrypoint also used for orphan GC."""
    records = []
    resources = []
    for selected in catalog["records"]:
        expected = {key: value for key, value in selected.items() if key != "path"}
        identity = expected["identity"]
        if scope is not None and (identity["scope"] != scope or identity["job"] != job):
            continue
        path = Path(selected["path"])
        if api_images is not None:
            check_private_directory(path.parent)
            check_private_directory(path)
        checked_record(path / "ownership.json", expected)
        if identity["scope"] in APPLICATION:
            from database_sql import assert_clients_quiet
            assert_clients_quiet(path, expected, docker=docker)
        journal = path / "database-operation.json"
        if journal.exists() or journal.is_symlink():
            value = json.loads(read_private(journal))
            if not (value.get("state") == "published"
                    or value.get("state") == "attested" and value.get("status") != 0):
                raise BlockingIOError("integration operation must be reconciled before lifecycle mutation")
        database = None
        receipt = path / "database.json"
        if receipt.exists() or receipt.is_symlink():
            host = json.loads(read_private(receipt))
            if host.get("environment") != expected:
                raise ValueError("lifecycle database host identity conflicts")
            database = {
                "name": expected["database"], "account": expected["account"],
                "host_fingerprint": digest(host),
                "pending_deletion": (path / "database-deletion.json").exists(),
                "server_validation": "required-before-delete",
            }
        selected_resources = (application(expected, e2e_owner=scope == "e2e", api_images=api_images)
                              if identity["scope"] in APPLICATION
                              else php_generations(path, expected))
        if identity["scope"] == "e2e":
            from e2e_runtime import check_retirement
            check_retirement(path, expected, selected_resources)
        known = {item["id"] for item in selected_resources}
        for kind, command in (
            ("container", ("ps", "-aq", "--no-trunc")),
            ("volume", ("volume", "ls", "-q")),
            ("network", ("network", "ls", "-q", "--no-trunc")),
        ):
            observed = set(docker(*command, "--filter", "label=m2t.environment=" + expected["digest"]).splitlines())
            if observed - known:
                raise ValueError("environment has unreceipted or unexpected lifecycle resources")
        resources.extend(selected_resources)
        records.append({"environment": expected, "database": database, "resources": selected_resources})
    legacy = [] if api_images is not None else legacy_resources(
        catalog["selected"]["identity"]["worktree"], {value["digest"] for value in catalog["records"]}, scope, job)
    for group in legacy:
        resources.extend(group["resources"])
    external_references(resources)
    return {"version": 1, "selected": catalog["selected"], "records": records,
            "legacy": legacy, "resources": resources, "shared_infrastructure": "preserved",
            "dependencies_and_evidence": "preserved"}


def dispose_api(state, selected, owner, images, captured=()):
    """Caller holds shared admission and this disposable job's exclusive lock."""
    def inventory():
        snapshot = plan_catalog(state, {"selected": selected, "records": [owner]},
                                "graphql", owner["identity"]["job"], api_images=images)
        entry, = snapshot["records"]
        if entry["resources"] and entry["database"] is None:
            raise ValueError("API services lack database provenance")
        if captured:
            current = {(v["kind"], v["name"]): v for v in entry["resources"]}
            for item in captured:
                found = current.get((item["kind"], item["name"]))
                if found is not None and item != found:
                    raise ValueError("Functional resource replaced")
        return snapshot

    snapshot = inventory()
    # Stop the whole disposable service, including surviving exec children.
    # Never execute a privileged helper or resolve a Compose name to signal it.
    targets = [item for item in snapshot["resources"]
               if item["kind"] == "container" and item["role"] in ("http", "runner", "browser")]
    for item in targets:
        if verify_snapshot(item)["State"]["Running"]:
            docker("stop", "--time", "10", item["id"])
    if inventory() != snapshot:
        raise ValueError("API selection changed during quiescence")
    for item in targets:
        if verify_snapshot(item)["State"]["Running"]:
            raise BlockingIOError("API service still active")
    return remove(state, snapshot)


def deletion_record(state, entry):
    expected = entry["environment"]
    path = state / "environments-v2" / expected["name"]
    journal = path / "lifecycle-deletion.json"
    database = entry["database"]
    owner = {"environment": expected,
             "database_fingerprint": database["host_fingerprint"] if database is not None else None}
    if journal.exists() or journal.is_symlink():
        value = json.loads(read_private(journal))
        if (
            value.get("version") != 1 or value.get("state") not in ("pending", "complete")
            or value.get("owner") != owner or not re.fullmatch(r"[a-f0-9]{32}", value.get("token", ""))
        ):
            raise ValueError("environment deletion intent conflicts")
        original = {(item["kind"], item["id"]): item for item in value["resources"]}
        if any(original.get((item["kind"], item["id"])) != item for item in entry["resources"]):
            raise ValueError("environment resources changed during pending deletion")
    else:
        import secrets
        value = {"version": 1, "state": "pending", "owner": owner,
                 "token": secrets.token_hex(16), "resources": entry["resources"]}
        db.atomic_json(journal, value)
    return path, journal, value


def remove(state, snapshot):
    """Caller holds selected execution locks and admission (shared only for exact API disposal)."""
    records = snapshot["records"]
    # Server sessions may have no runner/container provenance (for example an
    # external scoped client). Admit the entire selection before any new intent
    # or selected-resource mutation. Stopped-server retries still retain intents.
    databases = [entry for entry in records if entry["database"] is not None]
    servers = {}
    for entry in databases:
        engine = entry["environment"]["identity"].get("engine")
        if engine not in servers:
            servers[engine] = shared_database.existing(state, require_running=False, engine=engine)
        observed = servers[engine]
        if observed["observed_state"].get("Status") == "running":
            from database_sql import assert_sessions_quiet
            admin = db.Admin(observed)
            assert_sessions_quiet(admin, entry["environment"])
    intents = [(entry, *deletion_record(state, entry)) for entry in records]
    legacy_intents = []
    if snapshot["legacy"]:
        legacy_base = state / "legacy-deletions-v2"
        private_directory(legacy_base)
        for group in snapshot["legacy"]:
            journal = legacy_base / (group["project"] + ".json")
            if journal.exists() or journal.is_symlink():
                value = json.loads(read_private(journal))
                if any(value.get(key) != group[key] for key in ("project", "worktree", "scope", "job")):
                    raise ValueError("legacy deletion intent identity changed")
                original = {(item["kind"], item["id"]): item for item in value["resources"]}
                if any(original.get((item["kind"], item["id"])) != item for item in group["resources"]):
                    raise ValueError("legacy resource changed during deletion")
            else:
                value = {**group, "state": "pending"}
                db.atomic_json(journal, value)
            legacy_intents.append((journal, value))
    application_entries = [value for value in intents
                           if value[0]["environment"]["identity"]["scope"] in APPLICATION
                           and (value[0]["database"] is not None or value[0]["resources"])]
    groups = {}
    for item in application_entries:
        entry = item[0]
        if entry["database"] is None:
            raise ValueError("application resources lack database host provenance; preserve them")
        groups.setdefault(entry["environment"]["identity"].get("engine"), []).append(item)
    for engine, entries in groups.items():
        # Read-only lookup never starts or provisions shared infrastructure.
        # A stopped server still permits durable intents before a failed check.
        infrastructure = servers[engine]
        for entry, path, _, _ in entries:
            database_lifecycle.intent(path, entry["environment"], infrastructure)
        if infrastructure["observed_state"].get("Status") != "running":
            raise RuntimeError("shared database stopped; exact deletion intents retained")
        with db.infrastructure_lock(state, infrastructure) as private:
            admin = db.Admin(infrastructure)
            # Validate every selected DB before the first selected DB/resource
            # deletion. An absent host receipt can never select a server name.
            for entry, path, _, _ in entries:
                expected = entry["environment"]
                deletion = json.loads(read_private(path / "database-deletion.json"))
                database_lifecycle.preflight(admin, private, path, expected, infrastructure, deletion)
    for item in snapshot["resources"]:
        verify_snapshot(item)
    external_references(snapshot["resources"])
    for engine, entries in groups.items():
        infrastructure = servers[engine]
        with db.infrastructure_lock(state, infrastructure) as private:
            admin = db.Admin(infrastructure)
            for entry, path, _, _ in entries:
                database_lifecycle.remove_locked(admin, private, path, entry["environment"], infrastructure)
    # No broad Compose down, label sweep, anonymous-volume removal or host path
    # deletion. Snapshot identities are revalidated immediately before use.
    for kind in ("container", "network", "volume"):
        for item in snapshot["resources"]:
            if item["kind"] != kind:
                continue
            verify_snapshot(item)
            if kind == "container":
                docker("rm", "-f", item["id"])
            else:
                docker(kind, "rm", item["id"])
    archive = state / "removed-environments-v2"
    if intents:
        private_directory(archive)
    for entry, path, journal, value in intents:
        checked_record(path / "ownership.json", entry["environment"])
        if entry["environment"]["identity"]["scope"] == "e2e":
            # Keep receipts, not the installed application and test database.
            (path / "installed.tar").unlink(missing_ok=True)
        db.atomic_json(journal, {**value, "state": "complete"})
        destination = archive / (entry["environment"]["name"] + "-" + value["token"])
        if destination.exists() or destination.is_symlink():
            raise ValueError("environment deletion archive identity conflicts")
        os.rename(path, destination)
    for journal, value in legacy_intents:
        db.atomic_json(journal, {**value, "state": "complete"})
    return {"removed_environments": len(records), "removed_resources": len(snapshot["resources"]),
            "removed_legacy_projects": len(snapshot["legacy"]),
            "shared_infrastructure": "preserved", "dependencies_and_evidence": "preserved",
            "worktree": "unchanged"}
