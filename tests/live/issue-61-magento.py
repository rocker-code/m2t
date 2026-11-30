#!/usr/bin/env python3
"""Focused #61 acceptance on a fresh GitHub-hosted VM; emit metadata only."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import monotonic, sleep
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_SHA = "4262823d4b9887d59a69fcae0de34fdaa92cf97c"
BASE_SHA = "b2585db20f0f7a6387d0afc812bd6672f9c76f2f"
# #59's Full/512m default-CPU control.
FULL = "opensearchproject/opensearch@sha256:02d6d6e40c820ae08233b60540aa5d3d9364d64e2dc724e38d6c8c794879b2a0"
RUNNER_BASES = {
    "php:8.4-cli-bookworm": "0492c81c09517864dce04ab729961fe6df0aa549cfb57f22ce7022fdef132577",
    "mlocati/php-extension-installer:2": "43945535a8dd4ce22c923cb685f0679b9cad8f79f317e2c49d8d3770959b3bfb",
    "composer:2": "00c34bf107ea859ce808b598ac1edad6ad3879136fc4425c8c8ab3cfb45b1b83",
}
SERVICE_IMAGES = {
    "M2T_DB_IMAGE": "mariadb@sha256:1e6006c6d5ba9e11d067d6ec31b745cee59032bad44f151353aed0a98830e85a",
    "M2T_AMQP_IMAGE": "rabbitmq@sha256:85908ad0de1dc0668114e9549c4a0ade7af92351c7b0e5608bdcc1e016fe1d26",
    "M2T_VALKEY_IMAGE": "valkey/valkey@sha256:bba7a8ff03d38e61a98c3ce3d37ababcff29ff73b8e0ee06a1b14a22a1fa1005",
}
QUICK = "dev/tests/integration/testsuite/Magento/Elasticsearch/Controller/QuickSearchTest.php"
ADAPTER = "dev/tests/integration/testsuite/Magento/Elasticsearch/SearchAdapter/AdapterTest.php"
PRODUCT = "dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php"
GRAPHQL_CASES = {
    "testSearchAndFilterByCustomAttribute",
    "testSearchAndSortByRelevance",
    "testSearchWithFilterWithPageSizeEqualTotalCount",
}
JOB = "issue61"  # The same token on separate fixture checkouts selects separate jobs.


class ProofError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ProofError(message)


def command(*args, timeout=120, umask=-1, payload=None):
    proc = subprocess.run(args, capture_output=True, timeout=timeout, umask=umask, input=payload)
    require(proc.returncode == 0, f"{Path(args[0]).name}: unexpected exit {proc.returncode}")
    return proc.stdout.decode().strip()


def docker(*args):
    return command("docker", *args)


def inspect(container):
    item, = json.loads(docker("inspect", "--type", "container", container))
    return item


def image_id(ref):
    value = docker("image", "inspect", "--format", "{{.Id}}", ref)
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", value), "Missing content-addressed image ID")
    return value


def describe(**fields):
    print(json.dumps(fields, sort_keys=True), flush=True)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        summary.write("```json\n" + json.dumps(fields, sort_keys=True) + "\n```\n")


def git(repo, *args, umask=-1):
    return command("git", "-C", repo, *args, umask=umask)


def fixture_check(fixture):
    require(git(fixture, "rev-parse", "HEAD") == FIXTURE_SHA, "Fixture SHA mismatch")
    require(not git(fixture, "status", "--porcelain", "--untracked-files=all"), "Fixture not clean")
    require(command("findmnt", "-T", fixture, "-n", "-o", "FSTYPE") == "ext4", "Fixture needs ext4")
    for relative in (
        "docker/db/dump.sql", "src/app/etc/env.php.template", "src/composer.json", "src/composer.lock",
        "src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist",
        "src/dev/tests/api-functional/config/install-config-mysql.php.dist",
        f"src/{QUICK}", f"src/{ADAPTER}", f"src/{PRODUCT}",
    ):
        git(fixture, "ls-files", "--error-unmatch", "--", relative)
        require((fixture / relative).stat().st_size > 0, "Missing tracked fixture or test input")


def baseline_checkouts(lab, fixture, base_fixture):
    # Keep the lab parent private. Preserve normal source modes inside the
    # checkouts: rsync preserves them, and Docker directly bind-mounts CLI
    # helpers as files read by the unprivileged runner UID.
    command("git", "clone", "--local", "--no-hardlinks", "--no-checkout", fixture, base_fixture, umask=0o022)
    git(base_fixture, "checkout", "--detach", FIXTURE_SHA, umask=0o022)
    baseline = lab / "baseline-cli"
    git(ROOT, "worktree", "add", "--detach", baseline, BASE_SHA, umask=0o022)
    for cli_root in (ROOT, baseline):
        lib = cli_root / "skills/m2t-integration-tests/scripts/lib"
        for name in ("dependency_build.sh", "autoload_inventory.php"):
            helper = lib / name
            require(helper.is_file() and not helper.is_symlink() and helper.stat().st_mode & 0o004,
                    "Runner bind helper must be a regular file readable by the container UID")


def prepare(lab, fixture, base_fixture, revision):
    lab.mkdir(mode=0o700)
    require(not docker("ps", "-aq") and not docker("volume", "ls", "-q"),
            "Required a fresh VM Docker daemon with no containers or volumes")
    require(docker("version", "--format", "{{.Server.Os}}/{{.Server.Arch}}") in
            {"linux/amd64", "linux/x86_64"}, "Expected Linux amd64 daemon")
    compose_version = docker("compose", "version", "--short")
    server_version = docker("version", "--format", "{{.Server.Version}}")
    versions = {}
    for name, value in (("compose_version", compose_version), ("docker_server_version", server_version)):
        versions[name] = value if re.fullmatch(r"v?[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", value) else "unavailable"
    docker("buildx", "version")
    info = json.loads(docker("info", "--format", "{{json .}}"))
    docker_root = Path(info["DockerRootDir"])
    # Ubuntu's Docker root is typically root-only; measure its containing filesystem.
    disk_root = next(path for path in [docker_root, *docker_root.parents] if path.is_dir())
    available = {p: shutil.disk_usage(p).free // 2**20 for p in (lab, disk_root)}
    require(info["CgroupVersion"] == "2" and info["MemTotal"] >= 7 * 2**30
            and min(available.values()) >= 10 * 1024, "Inadequate cgroup/RAM/disk headroom")
    if int(Path("/proc/sys/vm/max_map_count").read_text()) < 262144:
        # Old Full's bootstrap prerequisite on this disposable VM only.
        command("sudo", "sysctl", "-w", "vm.max_map_count=262144")
    swap_kib = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                    if line.startswith("SwapTotal:"))
    describe(head=revision, fixture=FIXTURE_SHA, baseline=BASE_SHA, cgroup=2,
             vm_cpus=info["NCPU"], vm_ram_mib=info["MemTotal"] // 2**20, vm_swap_mib=swap_kib // 1024,
             free_disk_mib=min(available.values()), **versions)

    fixture_check(fixture)
    baseline_checkouts(lab, fixture, base_fixture)
    fixture_check(base_fixture)
    # Share exactly one runner image across the arms only while their recipe/inputs are identical.
    require(not git(ROOT, "diff", "--name-only", BASE_SHA, revision, "--", "runner", ".dockerignore",
                    "skills/m2t-integration-tests/scripts/lib/common.sh"), "Runner inputs differ by arm")
    dockerfile = (ROOT / "runner/Dockerfile").read_text()
    for image, digest in RUNNER_BASES.items():
        dockerfile, count = re.subn(r"(?<=\s|=)" + re.escape(image) + r"(?=\s|$)",
                                    f"{image}@sha256:{digest}", dockerfile)
        require(count == 1, "Runner image pin did not match its reviewed recipe")
    refs = re.findall(r"(?:^FROM |--from=)(\S+)", dockerfile, flags=re.MULTILINE)
    require(len(refs) == 3 and all("@sha256:" in ref for ref in refs), "Unpinned runner base")
    pinned = lab / "Runner.Dockerfile"
    pinned.write_text(dockerfile)
    command("docker", "build", "--platform", "linux/amd64", "-f", pinned, "-t",
            "m2t-runner:issue61", ROOT, timeout=1200)

    skill = "skills/m2t-integration-tests"
    recipe_tree = git(ROOT, "rev-parse", f"{revision}:{skill}/search")
    minimum = f"m2t-opensearch:{recipe_tree}"
    command("docker", "build", "--platform", "linux/amd64", "--label", f"m2t.search.recipe-tree={recipe_tree}",
            "-t", minimum, ROOT / skill / "search", timeout=900)
    for ref in (FULL, *SERVICE_IMAGES.values()):
        command("docker", "pull", "--platform", "linux/amd64", ref, timeout=600)
    images = {"runner": image_id("m2t-runner:issue61"), "minimum": image_id(minimum), "full": image_id(FULL)}
    (lab / "images.json").write_text(json.dumps(images))
    describe(images=images, minimum_recipe_tree=recipe_tree, full_ref=FULL)


def cli(lab, label, binary, fixture, *args, legacy=False, expected=0, heap=128):
    env = dict(os.environ)
    if legacy:
        env["M2T_SEARCH_IMAGE"] = FULL
    else:
        env["M2T_SEARCH_HEAP"] = f"{heap}m"
    log = lab / f"{label}.log"
    with log.open("wb") as output:
        proc = subprocess.run([binary, "--worktree", fixture, *args], env=env, stdout=output,
                              stderr=subprocess.STDOUT, timeout=1200)
    output = log.read_bytes().decode(errors="replace")
    if proc.returncode != expected and args[0] in ("test", "graphql"):
        native_failure(label, binary, fixture, args[0], output, proc.returncode)
    require(proc.returncode == expected, f"{label}: exit {proc.returncode}, expected {expected}")
    return output


def selected(fixture, scope, service=None, *, running=False):
    labels = [f"m2t.worktree={fixture}", "m2t.environment", "com.docker.compose.project"]
    if scope == "graphql":
        labels.extend(("m2t.scope=graphql", f"m2t.sandbox-id={JOB}"))
    if service:
        labels.append(f"com.docker.compose.service={service}")
    args = [arg for label in labels for arg in ("--filter", f"label={label}")]
    ids = docker("ps", "-q" if running else "-aq", "--no-trunc", *args).splitlines()
    if scope == "integration":
        # Integration's Compose resources have no m2t.scope label.
        return [cid for cid in ids if "m2t.scope" not in inspect(cid)["Config"]["Labels"]]
    return ids


def runtime(fixture, scope, runner_id):
    container, = selected(fixture, scope, "runner", running=True)
    details = inspect(container)
    source, = [mount for mount in details["Mounts"] if mount["Destination"] == "/src"]
    require(details["Image"] == runner_id and source["Source"] == str(fixture) and not source["RW"],
            "Runner image or read-only fixture mount mismatch")
    require(not any("auth.json" in m["Destination"] for m in details["Mounts"]),
            "Unexpected auth mount on application runner")
    return container


def search_details(fixture, scope, image, heap_mib, cpus):
    cid, = selected(fixture, scope, "search", running=True)
    data = inspect(cid)
    project = data["Config"]["Labels"]["com.docker.compose.project"]
    require(data["Image"] == image and data["State"]["Health"]["Status"] == "healthy"
            and not data["State"]["OOMKilled"] and data["RestartCount"] == 0
            and not data["HostConfig"]["PortBindings"]
            and set(data["NetworkSettings"]["Networks"]) == {project + "_default"}
            and data["HostConfig"]["NanoCpus"] == cpus * 10**9, "Search image, isolation or runtime state mismatch")
    if cpus:
        backing, = [mount for mount in data["Mounts"] if mount["Destination"] == "/usr/share/opensearch/data"]
        require(backing["Name"] == project + "_search" and backing["RW"], "Unexpected Minimum search backing")
    nodes = json.loads(docker("exec", cid, "curl", "-fsS", "http://localhost:9200/_nodes/jvm,os"))["nodes"]
    node, = nodes.values()
    memory = node["jvm"]["mem"]
    require(memory["heap_init_in_bytes"] == memory["heap_max_in_bytes"] == heap_mib * 2**20
            and (not cpus or node["os"]["allocated_processors"] == cpus), "Unexpected JVM heap/CPU settings")
    return cid


def counters(path):
    return {key: int(value) for key, value in
            (line.split() for line in path.read_text().splitlines())}


def memory_samples(select_search, stop):
    """Same Docker working-set formula and cgroup-v2 counters as the #59 smoke."""
    cgroup = None
    samples = []
    while not stop.is_set():
        if cgroup is None:
            ids = select_search()
            if not ids:
                stop.wait(1)
                continue
            cid, = ids
            pid = inspect(cid)["State"]["Pid"]
            line, = Path(f"/proc/{pid}/cgroup").read_text().splitlines()
            require(line.startswith("0::/") and cid in line, "Unverified search cgroup identity")
            cgroup = Path("/sys/fs/cgroup") / line.removeprefix("0::/")

        charge = int((cgroup / "memory.current").read_text())
        inactive = counters(cgroup / "memory.stat")["inactive_file"]
        working_set = charge - inactive if inactive < charge else charge
        swap = int((cgroup / "memory.swap.current").read_text())
        events = counters(cgroup / "memory.events")
        samples.append((working_set, charge, swap, events["oom"], events["oom_kill"]))
        stop.wait(1)
    require(len(samples) >= 3, "Insufficient search cgroup samples")
    return {"samples": len(samples), "peak_working_set_bytes": max(row[0] for row in samples),
            "peak_charge_bytes": max(row[1] for row in samples), "peak_swap_bytes": max(row[2] for row in samples),
            "oom_events": max(row[3] for row in samples), "oom_kills": max(row[4] for row in samples)}


def run_id(output):
    ids = set(re.findall(r"\bm2t: run (run-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8})\b", output))
    require(len(ids) == 1, "Missing or ambiguous CLI run ID")
    return ids.pop()



RUN_FAILURE_PHASES = {
    "prerequisites", "runner image", "environment lock", "instance lock", "vendor cache", "services",
    "snapshot sync", "preparation", "phpunit", "runner", "ownership attestation", "data hygiene",
    "http readiness", "config import and upgrade", "targeted index recovery", "baseline restore",
}
FAILURE_SIGNALS = {
    "search_inspection": r"m2t: Docker search inspection failed; check the Docker server and preserve the selection",
    "search_startup_timeout": r"m2t: error: instance m2t-v2-[a-f0-9]{24} exhausted its startup timeout waiting for search",
    "search_not_ready": r"m2t: search did not pass its Compose healthcheck",
    "search_legacy": r"m2t: search image is legacy or differs from the packaged Minimum",
    "search_backing_changed": r"m2t: selected search container, backing or network changed",
    "runner_readiness": r"m2t: runner PHP/helper readiness failed or timed out; preserve runtime",
    "runtime_ownership": r"m2t: error: application resource ownership mismatch; preserve resources and inspect provenance",
    "runtime_busy": r"m2t: application runner active or liveness unverifiable; preserve it and refuse replacement/refresh",
    "shared_database": r"m2t: error: shared database unavailable or incompatible; preserve owned state, "
                       r"use its original image/configuration and inspect private ownership; no automatic upgrade",
    "database_provisioning": r"m2t: error: database ownership/provisioning could not be verified; "
                             r"private intent retained, no foreign state adopted",
    "integration_operation": r"m2t: integration ownership operation incomplete/unverifiable; "
                              r"preserve journal and reconcile exact invocation",
    "graphql_database_unavailable": r"m2t: error: owned functional database is unavailable",
    "graphql_dump_import": r"m2t: error: source dump import failed; reset GraphQL sandbox",
    "graphql_schema": r"m2t: error: (?:cannot verify (?:scoped schema state|upgraded schema|final application schema)|"
                      r"upgraded database has no verified Magento setup schema|final application installation backing state invalid)",
    "graphql_valkey_reset": r"m2t: error: Valkey reset before baseline preparation failed",
    "graphql_search_reset": r"m2t: error: (?:cannot clear functional search indexes|functional search reset failed|"
                            r"functional search cleanup returned HTTP [0-9]{3})",
    "graphql_config_import": r"m2t: error: Magento config import failed; reset --scope graphql",
    "graphql_upgrade": r"m2t: error: Magento upgrade failed; reset --scope graphql",
    "graphql_base_url": r"m2t: error: Magento (?:secure )?base URL setup failed",
    "graphql_di": r"m2t: error: Magento DI compile failed; generated phase invalid",
    "graphql_index_mode": r"m2t: error: (?:GraphQL index mode transition failed; .+|"
                          r"cannot verify (?:scoped GraphQL index modes|realtime GraphQL modes after transition|"
                          r"GraphQL modes after index recovery))",
    "graphql_reindex": r"m2t: error: (?:targeted Magento reindex failed|Magento indexes remain invalid after targeted recovery)",
    "graphql_cache_flush": r"m2t: error: Magento cache flush failed during phase preparation",
    "graphql_baseline_capture": r"m2t: error: cannot capture verified GraphQL database/search baseline",
    "graphql_baseline_restore": r"m2t: error: (?:baseline hygiene recovery failed; .+|baseline restore failed; reset GraphQL sandbox)",
    "graphql_digest_http": r"functional search digest failed at \S+ \(HTTP [0-9]{1,3}\)",
    "graphql_digest_refresh": r"functional search refresh incomplete; cannot prove hygiene",
    "graphql_digest_limit": r"functional search index exceeds bounded full-digest limit; cannot prove hygiene",
    "graphql_digest_namespace": r"unexpected functional index name",
    "integration_schema": r"m2t: error: (?:cannot verify integration schema|cannot observe integration database backing|"
                          r"integration bootstrap did not leave a verified Magento setup schema|"
                          r"integration setup/module schema is empty|cannot verify completed integration schema)",
    "container_unhealthy": r"(?:dependency failed to start: )?[Cc]ontainer "
                           r"(?:m2t-v2-[a-f0-9]{24}-(?:search|runner|amqp|valkey|http)|m2t-shared-[a-f0-9]{24}-db)-1 "
                           r"(?:is unhealthy|Unhealthy)",
    "compose_daemon_error": r"(?:Error response from daemon: .+|Cannot connect to the Docker daemon at .+)",
    # Compose v2's waitDependencies errors can be colourized or folded into one progress line.
    "compose_no_healthcheck": r"(?:dependency failed to start: )?[Cc]ontainer [^ ]+ has no healthcheck configured",
    "compose_container_exited": r"(?:dependency failed to start: )?[Cc]ontainer [^ ]+ exited \([0-9]+\)",
    "compose_wait_timeout": r"application not healthy after [0-9hms.]+",
    "compose_context": r"(?:.+: )?context (?:canceled|deadline exceeded)",
    "compose_missing_container": r"(?:Error response from daemon: )?[Nn]o such container: .+",
    "compose_missing_service": r"(?:no such service: .+|service [^ ]+ (?:is not running|has no container to start))",
    "compose_dependency_failed": r"(?:dependency failed to start: .+|[Cc]ontainer [^ ]+ Error dependency [^ ]+ failed to start)",
    "compose_readiness": r"m2t: error: (?:instance m2t-v2-[a-f0-9]{24} did not become healthy within [0-9]+s;.*|"
                         r"services phase failed \(status [0-9]+\))",
    "daemon_unreachable": r"m2t: error: services phase failed after .+; cause: Docker daemon became unreachable during readiness; "
                          r"recovery attempted: (?:none|amqp restart x1)",
    "amqp_cookie": r"m2t: warning: services: AMQP Erlang cookie unreadable \(eacces\); "
                   r"restarting only AMQP of instance m2t-v2-[a-f0-9]{24} \(1/1\)",
}


def failure_signals(log):
    # Report classification tokens, never matched text, even for Compose's variable diagnostics.
    # CSI codes can be embedded in words; CR only rewrites the display line.
    lines = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", log).splitlines()
    return [name for name, pattern in FAILURE_SIGNALS.items()
            if any(re.fullmatch(pattern, line.strip()) for line in lines)]


GRAPHQL_STAGE_LABELS = {
    "application phase inputs": "inputs",
    "source dump import": "dump",
    "config import and upgrade": "upgrade",
    "DI compile": "di",
    "GraphQL realtime index modes": "modes",
    "targeted index recovery": "reindex",
    "baseline capture": "baseline_capture",
    "baseline restore": "baseline_restore",
}
GRAPHQL_STAGE_LINE = re.compile(
    r"m2t: ([^:]+): (started|done in [0-9]+\.[0-9]+s|done \(duration unavailable\)|"
    r"failed (?:after (?P<elapsed>[0-9]{1,5}\.[0-9]{1,3})s \(status (?P<status>[0-9]{1,3})\)|"
    r"\(duration unavailable; status (?P<untimed>[0-9]{1,3})\)))"
)


def graphql_preparation(log):
    phases = {}
    for line in log.splitlines():
        m = GRAPHQL_STAGE_LINE.fullmatch(line)
        if not m or m[1] not in GRAPHQL_STAGE_LABELS:
            continue
        result = m[2].split(" ", 1)[0]
        observation = {"result": result}
        if result == "failed":
            observation["exit"] = int(m["status"] or m["untimed"])
            if m["elapsed"]:
                whole, fraction = m["elapsed"].split(".")
                observation["elapsed_ms"] = int(whole) * 1000 + int(fraction.ljust(3, "0"))
        phases[GRAPHQL_STAGE_LABELS[m[1]]] = observation
    return phases


def search_failure_metadata(cid):
    # Exact selected search ID from the filtered service inventory. Read only fixed API fields.
    response = json.loads(command("docker", "exec", cid, "curl", "-fsS", "--max-time", "5",
                                  "http://localhost:9200/_nodes/jvm,os", timeout=10))
    node, = response["nodes"].values()
    metadata = {}
    if isinstance(node["version"], str) and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}", node["version"]):
        metadata["version"] = node["version"]
    for key, value in (
        ("heap_bytes", node["jvm"]["mem"]["heap_max_in_bytes"]),
        ("allocated_cpus", node["os"]["allocated_processors"]),
    ):
        if type(value) is int and 0 < value <= 2**50:
            metadata[key] = value
    return metadata


def selected_service_states(binary, fixture, scope, state):
    # Compute the normal selected IDs without using arbitrary values from output.log.
    library = binary.resolve().parent / "lib"
    args = ("--job", JOB) if scope == "graphql" else ()
    env = json.loads(command("python3", "-I", library / "environment.py", "identity",
                             "--state", state, "--worktree", fixture, "--scope", scope, *args, timeout=10))
    project = env["name"]
    digest = env["digest"]
    require(re.fullmatch(r"m2t-v2-[a-f0-9]{24}", project) and re.fullmatch(r"[a-f0-9]{64}", digest),
            "Invalid selected project identity")
    # The shared database is executor-owned: match only this private state/daemon's namespace.
    daemon = command("docker", "info", "--format", "{{.ID}}", timeout=10)
    require(bool(daemon), "Docker daemon identity unavailable")
    namespace = hashlib.sha256(json.dumps({"version": 2, "state": str(state.resolve()), "daemon": daemon},
                                         sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    searches = (
        (("runner", "search", "amqp", "valkey", "http") if scope == "graphql" else ("runner", "search", "amqp"),
         (f"m2t.worktree={fixture}", f"m2t.environment={digest}", f"com.docker.compose.project={project}")),
        (("db",), ("m2t.kind=shared-database", f"m2t.infrastructure={namespace}",
                   f"com.docker.compose.project=m2t-shared-{namespace[:24]}")),
    )
    status_format = ("{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} "
                     "{{.State.ExitCode}} {{.State.OOMKilled}} {{.RestartCount}}")
    rows = {}
    for services, labels in searches:
        filters = tuple(arg for label in labels for arg in ("--filter", f"label={label}"))
        for service in services:
            ids = command("docker", "ps", "-aq", "--no-trunc", *filters, "--filter",
                          f"label=com.docker.compose.service={service}", timeout=10).splitlines()
            if len(ids) != 1 or not re.fullmatch(r"[a-f0-9]{64}", ids[0]):
                rows[service] = {"state": "missing" if not ids else "unverified"}
                continue
            cid = ids[0]
            output = command("docker", "inspect", "--type", "container", "--format", status_format, cid, timeout=10)
            result = re.fullmatch(r"(created|running|restarting|removing|paused|exited|dead) "
                                  r"(none|starting|healthy|unhealthy) ([0-9]{1,3}) (true|false) ([0-9]{1,9})", output)
            if result is None:
                rows[service] = {"state": "unverified"}
            else:
                status, health, exit_code, oom, restarts = result.groups()
                rows[service] = {"id": cid, "state": status, "health": health, "exit": int(exit_code),
                                 "oom": oom == "true", "restarts": int(restarts)}
    return rows


def native_failure(label, binary, fixture, entrypoint, output, status):
    details = {"stage": label, "exit": status, "phase": "unavailable", "signals": [],
               "run_evidence": "unavailable", "service_inventory": "unavailable"}
    state = Path(os.environ["XDG_STATE_HOME"]) / "m2t"
    scope = "graphql" if entrypoint == "graphql" else "integration"
    try:
        rid = run_id(output)
        details["run_id"] = rid
        cmd = (binary, "--worktree", fixture, "runs")
        record = json.loads(command(*cmd, "show", rid, "--json", timeout=15))
        require(record["run_id"] == rid and record["terminal"] is True and record["exit_code"] == status
                and record["kind"] == scope and record["code"]["worktree"] == str(fixture)
                and record["code"]["head"] == FIXTURE_SHA
                and (scope != "graphql" or record["process"]["sandbox_id"] == JOB), "Unattributed failure record")
        command(*cmd, "verify", rid, timeout=15)
        details["run_evidence"] = "verified"
        if record["phase"] in RUN_FAILURE_PHASES:
            details["phase"] = record["phase"]
        # Do not consult an unverified run log and cap private log processing.
        log = state / "runs" / rid / "output.log"
        if not log.is_symlink() and log.is_file():
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 256 * 1024))
                private_log = stream.read(256 * 1024).decode(errors="replace")
            details["signals"] = failure_signals(private_log)
            if scope == "graphql":
                details["graphql_preparation"] = graphql_preparation(private_log)
        timings = state / "runs" / rid / "timings.tsv"
        if not timings.is_symlink() and timings.is_file() and timings.stat().st_size <= 64 * 1024:
            rows = re.findall(r"^services\t([0-9]{1,5}\.[0-9]{3})\t([0-9]{1,3})$",
                              timings.read_text(errors="replace"), re.MULTILINE)
            if len(rows) == 1:
                seconds, service_exit = rows[0]
                whole, millis = seconds.split(".")
                details["services_ms"] = int(whole) * 1000 + int(millis)
                details["services_exit"] = int(service_exit)
    except Exception:
        # Diagnostics are best effort; preserve the original CLI exit and print no exception text.
        pass
    try:
        details["services"] = selected_service_states(binary, fixture, scope, state)
        details["service_inventory"] = "observed"
        search = details["services"].get("search", {})
        if scope == "graphql" and search.get("state") == "running":
            details["search_runtime"] = search_failure_metadata(search["id"])
    except Exception:
        pass
    try:
        describe(**details)
    except OSError:
        pass  # The original command status remains authoritative.


def receipt(lab, binary, fixture, tag, run, expected, scope):
    record = json.loads(cli(lab, f"{tag}-record", binary, fixture, "runs", "show", run, "--json"))
    require(record["run_id"] == run and record["terminal"] is True and record["exit_code"] == expected
            and record["kind"] == scope and record["code"]["head"] == FIXTURE_SHA
            and record["code"]["worktree"] == str(fixture)
            and (scope != "graphql" or record["process"]["sandbox_id"] == JOB),
            f"{tag}: invalid terminal run identity or status")
    cli(lab, f"{tag}-verify", binary, fixture, "runs", "verify", run)
    return record


def native_attribution(tag, record, fingerprint_output, runner_image):
    # runs fingerprint emits one digest followed by an LF. Never strip generic whitespace
    # or accept an extra line from the combined CLI output.
    fingerprint = fingerprint_output.removesuffix("\n")
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", fingerprint), f"{tag}: invalid CLI fingerprint output")
    require(record["state"] == "passed", f"{tag}: run receipt did not report passed")
    code = record["code"]
    require(code["identity"] == "clean", f"{tag}: source receipt did not attest clean input")
    require(code["fingerprint"] == code["fingerprint_after_snapshot"],
            f"{tag}: run source fingerprint changed during snapshot or is unavailable")
    require(fingerprint == code["fingerprint"], f"{tag}: current fingerprint differs from the verified run")
    require(record["environment"]["runner_image_id"] == runner_image,
            f"{tag}: verified run used an unexpected runner image")
    return fingerprint


def native(lab, binary, fixture, tag, scope, selection, filter_by, cases, images, *,
           heap=128, stop_sample=None):
    is_graphql = scope == "graphql"
    args = ("graphql", "--adapter", "rancho", "--sandbox-id", JOB) if is_graphql else ("test",)
    junit = lab / f"{tag}.xml"
    try:
        output = cli(lab, tag, binary, fixture, *args, "--junit", junit, selection, "--filter", filter_by,
                     heap=heap)
    finally:
        if stop_sample is not None:
            stop_sample.set()
    rid = run_id(output)
    record = receipt(lab, binary, fixture, tag, rid, 0, scope)
    report_dir = Path(os.environ["XDG_STATE_HOME"]) / "m2t" / "runs" / rid
    fingerprint_output = cli(lab, f"{tag}-fingerprint", binary, fixture, "runs", "fingerprint", "--run", rid)
    fingerprint = native_attribution(tag, record, fingerprint_output, images["runner"])
    captured_junit = report_dir / "junit.xml"
    require(junit.is_file() and captured_junit.is_file(), f"{tag}: exported or verified JUnit missing")
    data = junit.read_bytes()
    require(data == captured_junit.read_bytes(), f"{tag}: JUnit differs from verified capture")
    tests = ET.fromstring(data).findall(".//testcase")
    names = {test.get("name") for test in tests}
    require(tests and names == cases and all(test.find(outcome) is None for test in tests
            for outcome in ("error", "failure", "skipped")), f"{tag}: incomplete or failed native selection")
    counts = record["counts"]
    require(counts["tests"] == len(tests) and counts["assertions"] > 0
            and not any(counts[k] for k in ("errors", "failures", "skipped")), f"{tag}: invalid counts")
    image = images["minimum"]
    cid = search_details(fixture, scope, image, heap, 2)
    search = record["environment"]["search"]
    require(search["image_id"] == image and search["container_id"] == cid,
            f"{tag}: search runtime differs from run evidence")
    runner = runtime(fixture, scope, images["runner"])
    log = (report_dir / "output.log").read_text(errors="replace")
    describe(stage=tag, run_id=rid, source_fingerprint=fingerprint, runner=images["runner"], search=image,
             counts=counts, junit_sha256=hashlib.sha256(data).hexdigest())
    return cid, runner, log, counts


def read_db(runner, query=None):
    # The runner's existing sandbox-scoped account, used exactly as in m2t-graphql.
    # A public GraphQL db:sql would mark READY as DIRTY even for a read.
    client = 'export MYSQL_PWD="$M2T_DB_PASSWORD"; '
    connect = '--skip-ssl -h "$M2T_DB_HOST" -u"$M2T_DB_USER" "$M2T_DB_NAME"'
    if query:
        return docker("exec", runner, "sh", "-ec", f'{client}mariadb {connect} -N -B -e "$1"', "probe", query)
    payload = docker("exec", runner, "sh", "-ec",
                     f"{client}mariadb-dump {connect} --single-transaction --skip-dump-date --order-by-primary --triggers --routines")
    require(bool(payload), "Missing selected database contents")
    return hashlib.sha256(payload.encode()).hexdigest()


def graphql_ready(runner):
    require(docker("exec", runner, "cat", "/m2t/state/phase") == "READY"
            and read_db(runner, "SELECT mode FROM mview_state WHERE view_id='sales_order_data_exporter'") == "enabled",
            "GraphQL hygiene or scheduled-only exporter regression")


def measured_graphql(lab, binary, fixture, phase, images):
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        samples = pool.submit(memory_samples, lambda: selected(fixture, "graphql", "search", running=True), stop)
        result = native(lab, binary, fixture, f"minimum-{phase}", "graphql", PRODUCT, "testSearch",
                        GRAPHQL_CASES, images, stop_sample=stop)
        memory = samples.result()
    cid, runner, log, _ = result
    if phase == "cold":
        require(all(stage in log for stage in ("source dump import", "config import and upgrade",
                                               "targeted index recovery", "baseline capture")),
                "Minimum: cold dump, upgrade, reindex, or capture not observed")
    else:
        require("setup reused:" in log and "baseline reused:" in log, "Minimum: warm setup not reused")
    graphql_ready(runner)
    describe(arm="minimum", phase=phase, workload="native ProductSearchTest::testSearch (Rancho committed catalog)",
             restarts=inspect(cid)["RestartCount"], **memory)
    require(not any(memory[key] for key in ("peak_swap_bytes", "oom_events", "oom_kills")),
            f"Minimum {phase}: swap or OOM observed")
    return cid, runner


def canonical_mounts(mounts):
    # Docker can serialize its mount map in a different order on each inspect.
    require(isinstance(mounts, list), "Invalid Docker mount list")
    require(all(isinstance(mount, dict) and isinstance(mount.get("Type"), str)
                and isinstance(mount.get("Destination"), str) and mount["Destination"].startswith("/")
                and isinstance(mount.get("Source"), str) and type(mount.get("RW")) is bool
                for mount in mounts), "Invalid Docker mount entry")
    require(len({mount["Destination"] for mount in mounts}) == len(mounts), "Duplicate Docker mount destination")
    return sorted(mounts, key=lambda mount: (mount["Destination"], mount["Source"]))


def topology(fixture, scope):
    view = {}
    for cid in selected(fixture, scope):
        item = inspect(cid)
        state = item["State"]
        view[cid] = (item["Name"], item["Image"], canonical_mounts(item["Mounts"]),
                     item["NetworkSettings"]["Networks"], state["Running"], state["StartedAt"],
                     state["FinishedAt"], item["RestartCount"])
    return view


def scoped_down(lab, label, binary, fixture, cid, *, neighbor):
    project = inspect(cid)["Config"]["Labels"]["com.docker.compose.project"]
    args = ("down", "--scope", "graphql", "--sandbox-id", JOB)
    preview = cli(lab, f"{label}-preview", binary, fixture, *args, "--dry-run")
    lines = [line for line in preview.splitlines() if line.startswith("environment ")]
    require(lines == [f"environment {project} scope=graphql job={JOB}"]
            and not any(line.startswith("legacy ") for line in preview.splitlines())
            and all(observed[0].lstrip("/") not in preview for observed in neighbor.values()),
            "Scoped preview did not select exactly the reviewed GraphQL job")
    cli(lab, label, binary, fixture, *args, "--yes")
    require(not selected(fixture, "graphql"), "Scoped down left selected containers")


def verified_legacy_refusal(lab, binary, fixture, output):
    rid = run_id(output)
    receipt(lab, binary, fixture, "legacy-refusal", rid, 78, "graphql")
    # After the run ID is announced, m2t writes diagnostics only to the private run log.
    log = Path(os.environ["XDG_STATE_HOME"]) / "m2t" / "runs" / rid / "output.log"
    require(log.is_file() and not log.is_symlink(), "Verified legacy refusal log missing")
    diagnostic = log.read_text(errors="replace")
    require("search image is legacy" in diagnostic
            and f"--scope graphql --sandbox-id {JOB} --dry-run" in diagnostic,
            "Verified legacy refusal lacks the expected scoped recreation diagnostic")
    return rid


def search_api(cid, method, path, payload=None, content_type="application/json"):
    args = ("--header", f"Content-Type: {content_type}", "--data-binary", "@-") if payload is not None else ()
    output = command("docker", "exec", "-i", cid, "curl", "-fsS", "--max-time", "40",
                     "--request", method, *args, f"http://localhost:9200/{path}", payload=payload, timeout=45)
    return json.loads(output)


def catalog_workload(cid, dataset):
    settings = json.dumps({"settings": {"number_of_shards": 1, "number_of_replicas": 0},
                           "mappings": {"properties": {"category": {"type": "keyword"},
                                                       "sku": {"type": "keyword"},
                                                       "name": {"type": "text"},
                                                       "price": {"type": "integer"}}}}).encode()
    for index in ("catalog", "catalog-copy"):
        require(search_api(cid, "PUT", index, settings)["acknowledged"] is True, "Catalog index creation failed")
    bulk = search_api(cid, "POST", "catalog/_bulk?refresh=wait_for", dataset, "application/x-ndjson")
    require(bulk["errors"] is False and len(bulk["items"]) == 1000, "Catalog load incomplete")
    query = json.dumps({"size": 10, "track_total_hits": True, "sort": ["sku"],
                        "query": {"bool": {"must": {"match": {"name": "product"}},
                                           "filter": {"term": {"category": "category-03"}}}}}).encode()
    start = monotonic()
    for index in ("catalog", "catalog-copy"):
        if index == "catalog-copy":
            body = b'{"source":{"index":"catalog"},"dest":{"index":"catalog-copy"}}'
            result = search_api(cid, "POST", "_reindex?refresh=true", body)
            require(not result["timed_out"] and not result["failures"]
                    and result["total"] == result["created"] == 1000, "Catalog reindex incomplete")
        for _ in range(5):
            result = search_api(cid, "POST", f"{index}/_search", query)
            hits = result["hits"]
            require(not result["timed_out"] and hits["total"]["value"] == 100
                    and [hit["_id"] for hit in hits["hits"]] == [str(i) for i in range(3, 100, 10)],
                    "Unexpected catalog search results")
    return round((monotonic() - start) * 1000)


def search_smoke(image, arm, dataset):
    minimum = arm == "minimum"
    heap = 128 if minimum else 512
    extra = ("--cpus", "2") if minimum else (
        "-e", "discovery.type=single-node", "-e", "DISABLE_SECURITY_PLUGIN=true", "-e", "DISABLE_INSTALL_DEMO_CONFIG=true",
    )
    options = f"-Xms{heap}m -Xmx{heap}m" + (" -XX:ActiveProcessorCount=2" if minimum else "")
    cid = docker("run", "--detach", "--rm", "--pull=never", "--network", "none", "--hostname", "localhost",
                 *extra, "-e", f"OPENSEARCH_JAVA_OPTS={options}", image)
    require(re.fullmatch(r"[0-9a-f]{64}", cid), "Unverifiable disposable search container")
    stop = Event()
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            samples = pool.submit(memory_samples, lambda: [cid], stop)
            try:
                deadline = monotonic() + 120
                while True:
                    try:
                        health = search_api(cid, "GET", "_cluster/health?wait_for_status=yellow&timeout=1s")
                        if health["status"] in ("yellow", "green"):
                            break
                    except ProofError:
                        pass
                    require(monotonic() < deadline, "Disposable catalog search did not become healthy")
                    sleep(1)
                node = search_failure_metadata(cid)
                require(node.get("version") == "3.10.0" and node.get("heap_bytes") == heap * 2**20
                        and (not minimum or node.get("allocated_cpus") == 2), "Unexpected smoke search profile")
                # Same fixed warm-up, dataset and sample tail for both fresh nodes.
                sleep(5)
                workload_ms = catalog_workload(cid, dataset)
                sleep(5)
            finally:
                stop.set()
            memory = samples.result()
        observed = inspect(cid)
        require(observed["Image"] == image_id(image) and observed["State"]["Running"]
                and not observed["State"]["OOMKilled"] and observed["RestartCount"] == 0
                and observed["HostConfig"]["NanoCpus"] == (2 * 10**9 if minimum else 0)
                and observed["HostConfig"]["NetworkMode"] == "none"
                and set(observed["NetworkSettings"]["Networks"]) == {"none"}
                and not observed["HostConfig"]["PortBindings"],
                "Unexpected disposable smoke container state")
        describe(stage="opensearch-memory-smoke", arm=arm, workload="synthetic OpenSearch catalog; no Magento",
                 image=observed["Image"], records=1000, dataset_sha256=hashlib.sha256(dataset).hexdigest(),
                 workload_ms=workload_ms, restarts=0, **node, **memory)
        require(not (memory["oom_events"] or memory["oom_kills"]), f"{arm}: smoke OOM observed")
        return memory
    finally:
        docker("stop", "--time", "30", cid)


def compare_search_memory(images):
    lines = []
    for i in range(1000):
        lines.append(json.dumps({"index": {"_id": str(i)}}))
        lines.append(json.dumps({"category": f"category-{i % 10:02d}", "sku": f"{i:04d}",
                                 "name": f"catalog product {i}", "price": i % 499}))
    data = ("\n".join(lines) + "\n").encode()
    full = search_smoke(FULL, "full", data)
    minimum = search_smoke(images["minimum"], "minimum", data)
    metrics = ("peak_working_set_bytes", "peak_charge_bytes")
    reductions = {key: round((1 - minimum[key] / full[key]) * 100, 1) for key in metrics}
    describe(stage="opensearch-memory-comparison", reduction_pct=reductions, sample_interval_seconds=1)
    require(all(minimum[key] < full[key] for key in metrics), "No reduction in paired OpenSearch smoke")


def prepare_legacy_fixture(lab, baseline, fixture, images):
    # Expect the observed baseline limitation: this is an ownership/recreation fixture, not a passing test.
    output = cli(lab, "legacy-fixture", baseline, fixture, "graphql", "--adapter", "rancho",
                 "--sandbox-id", JOB, PRODUCT, "--filter", "testSearch", legacy=True, expected=69)
    rid = run_id(output)
    record = receipt(lab, baseline, fixture, "legacy-fixture", rid, 69, "graphql")
    require(record["state"] == "failed" and record["phase"] == "preparation",
            "Legacy fixture did not reach the expected failed preparation")
    run = Path(os.environ["XDG_STATE_HOME"]) / "m2t" / "runs" / rid
    log = (run / "output.log").read_text(errors="replace")
    phases = graphql_preparation(log)
    require(all(phases.get(stage, {}).get("result") == "done" for stage in ("inputs", "dump", "upgrade", "modes"))
            and phases.get("reindex", {}).get("exit") == 69 and "graphql_reindex" in failure_signals(log),
            "Legacy fixture did not complete the dump and upgrade before its known reindex failure")
    search = search_details(fixture, "graphql", images["full"], 512, 0)
    runner = runtime(fixture, "graphql", images["runner"])
    require(not selected(fixture, "graphql", "http"), "Unexpected HTTP container on failed legacy fixture")
    require(int(read_db(runner, "SELECT COUNT(*) FROM setup_module")) > 0,
            "Legacy fixture has no installed Magento module state")
    describe(stage="legacy-fixture", run_id=rid, result="failed", exit=69,
             phase="targeted_reindex", fixture_only=True)
    return search, runner


def prove(lab, fixture, base_fixture):
    images = json.loads((lab / "images.json").read_text())
    auth = json.loads(os.environ.pop("COMPOSER_AUTH", "null"))
    require(isinstance(auth, dict) and bool(auth), "Composer read credentials required")
    home = lab / "home"
    composer = home / ".composer"
    composer.mkdir(parents=True)
    auth_file = composer / "auth.json"
    try:
        auth_file.write_text(json.dumps(auth))
        del auth
        for name in tuple(os.environ):
            if name.startswith(("M2T_", "COMPOSE_")):
                del os.environ[name]
        os.environ.update(HOME=str(home), XDG_STATE_HOME=str(home / "state"), XDG_CONFIG_HOME=str(home / "config"),
                          XDG_DATA_HOME=str(home / "data"),
                          M2T_RUNNER_IMAGE=images["runner"], M2T_OPCACHE_CLI="1", **SERVICE_IMAGES)
        current = ROOT / "bin/m2t"
        baseline = lab / "baseline-cli/bin/m2t"
        for label, binary, source in (("candidate", current, fixture), ("baseline", baseline, base_fixture)):
            cli(lab, f"{label}-doctor", binary, source, "doctor")
        for label, binary, source in (("candidate", current, fixture), ("baseline", baseline, base_fixture)):
            cli(lab, f"{label}-platform", binary, source, "exec", "--composer-dir", "src", "--", "sh", "-ec",
                "php -v; composer --version; composer check-platform-reqs --no-interaction; vendor/bin/phpunit --version")
            describe(stage=f"{label}-platform", result="passed", runner=images["runner"], fixture=FIXTURE_SHA)

        search, runner, cold_log, _ = native(lab, current, fixture, "integration-fresh", "integration",
                                             QUICK, "testQuickSearchWithMinimumTermsToMatch",
                                             {"testQuickSearchWithMinimumTermsToMatch"}, images)
        warm_search, warm_runner, warm_log, _ = native(lab, current, fixture, "integration-warm-adapter",
                                                        "integration", ADAPTER, "testMatchQuery$",
                                                        {"testMatchQuery"}, images)
        require((search, runner) == (warm_search, warm_runner)
                and "integration installation pending:" in cold_log and "integration installation reused:" in warm_log,
                "Integration runtime or installed state was not reused")
        neighbor = topology(fixture, "integration")
        neighbor_db = read_db(runner)

        minimum_cold = measured_graphql(lab, current, fixture, "cold", images)
        minimum_warm = measured_graphql(lab, current, fixture, "warm", images)
        require(minimum_cold == minimum_warm, "Warm Minimum replaced the runtime")
        scoped_down(lab, "minimum-down", current, fixture, minimum_warm[0], neighbor=neighbor)

        full_search, full_runner = prepare_legacy_fixture(lab, baseline, base_fixture, images)
        # Stop only the observed disposable baseline search container to prove refusal of stopped Full.
        docker("stop", "--time", "30", full_search)
        legacy_view = topology(base_fixture, "graphql")
        legacy_identity = read_db(full_runner, "SELECT DATABASE()")
        require(bool(legacy_identity), "Legacy fixture has no selected database identity")
        legacy_db = read_db(full_runner)
        output = cli(lab, "legacy-refusal", current, base_fixture, "graphql", "--adapter", "rancho",
                     "--sandbox-id", JOB, PRODUCT, "--filter", "testSearch", expected=78)
        refused = verified_legacy_refusal(lab, current, base_fixture, output)
        require(legacy_view == topology(base_fixture, "graphql"), "legacy-refusal: topology_changed")
        require(legacy_identity == read_db(full_runner, "SELECT DATABASE()"), "legacy-refusal: database_identity_changed")
        require(legacy_db == read_db(full_runner), "legacy-refusal: database_dump_changed")
        scoped_down(lab, "legacy-down", current, base_fixture, full_search, neighbor=neighbor)
        recreated, new_runner, _, _ = native(lab, current, base_fixture, "minimum-recreated", "graphql",
                                               PRODUCT, "testSearch", GRAPHQL_CASES, images, heap=192)
        require(recreated != full_search and new_runner != full_runner, "Expected fresh Minimum after scoped down")
        graphql_ready(new_runner)
        cli(lab, "recreated-reset", current, base_fixture, "reset", "--scope", "graphql", "--sandbox-id", JOB)
        require(not selected(base_fixture, "graphql"), "recreated-reset: selected_containers_remain")
        require(neighbor == topology(fixture, "integration"), "recreated-reset: neighbor_topology_changed")
        require(neighbor_db == read_db(runner), "recreated-reset: neighbor_database_dump_changed")
        describe(stage="scoped-recreation", refusal_run_id=refused, legacy_exit=78, stopped_full_unchanged=True,
                 recreated_heap_mib=192, neighbor_unchanged=True)

        cli(lab, "integration-down", current, fixture, "down", "--scope", "integration", "--yes")
        compare_search_memory(images)
        fixture_check(fixture)
        fixture_check(base_fixture)
        describe(stage="native-proof-passed", head=git(ROOT, "rev-parse", "HEAD"), fixture=FIXTURE_SHA,
                 baseline=BASE_SHA)
    finally:
        auth_file.unlink(missing_ok=True)


def main():
    os.umask(0o077)
    require(os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("GITHUB_REPOSITORY") == "rocker-code/m2t" and
            os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and
            os.environ.get("GITHUB_REF") == "refs/heads/issue-61-opensearch-minimum",
            "This proof requires the manual #61 GitHub-hosted job")
    revision = git(ROOT, "rev-parse", "HEAD")
    require(revision == os.environ["GITHUB_SHA"] == os.environ["GITHUB_WORKFLOW_SHA"], "Unreviewed checkout")
    require(not os.environ.get("DOCKER_HOST") and docker("context", "show") == "default",
            "Require the fresh local VM daemon")
    require(docker("compose", "version", "--short").removeprefix("v") == "5.0.2",
            "Expected the verified Compose 5.0.2 plugin")
    lab = Path(os.environ["RUNNER_TEMP"]).resolve() / "m2t-issue61"
    fixture = (ROOT / "issue-61-fixture").resolve()
    base_fixture = lab / "baseline-fixture"
    if sys.argv[1:] == ["prepare"]:
        prepare(lab, fixture, base_fixture, revision)
    elif sys.argv[1:] == ["prove"]:
        prove(lab, fixture, base_fixture)
    else:
        raise ProofError("Expected prepare or prove")


if __name__ == "__main__":
    try:
        main()
    except ProofError as error:
        sys.exit(f"Issue #61 proof: {error}")
    except Exception as error:
        # Never log subprocess errors, local paths, fixture content, auth or reports.
        sys.exit(f"Issue #61 proof: {type(error).__name__}; private diagnostics were not exported")
