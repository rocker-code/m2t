"""Run one isolated native selection. Only allowlisted evidence leaves this job."""
import argparse
import base64
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

from matrix_images import ROOT, digest, images, inspect, load, require, unique, validate

FIXTURE = "0216215efa40e9216d97b117c570850beca24b7b"
ROWS = {"2.4.7": ("2.4.7-p10", "m247", "php83", "9.6.15"),
        "2.4.8": ("2.4.8-p5", "m248", "php84", "10.5.45"),
        "2.4.9": ("2.4.9", "m249", "php85", "12.5.14")}
SUITES = {"unit": ("Unit", "unit", 1, 2), "integration": ("Integration", "test", 3, 3),
          "graphql": ("GraphQL", "graphql", 1, 39), "static": ("Static", "static", 1, 1),
          "rest": ("REST", "rest", 1, 6), "soap": ("SOAP", "soap", 1, 4),
          "functional": ("Functional", "functional", 1, 1)}
NATIVE = Path(__file__).with_name("native-suites.py")
CLI = ROOT / "bin/m2t"
RUNS = "https://github.com/rocker-code/m2t/actions/runs/"


def run(*cmd, cwd=ROOT, timeout=120):
    return subprocess.check_output(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                   timeout=timeout, text=True).strip()


def fixture(root, line, *, prepare=False):
    if prepare:
        run("git", "init", "-q", root)
        run("git", "fetch", "--depth=1", "https://github.com/rocker-code/m2t-magento-fixture.git",
            FIXTURE, cwd=root, timeout=600)
        run("git", "checkout", "--detach", FIXTURE, cwd=root, timeout=300)
        (root / ".git").chmod(0o700)
    require(run("git", "rev-parse", "HEAD", cwd=root) == FIXTURE
            and run("git", "rev-parse", "--abbrev-ref", "HEAD", cwd=root) == "HEAD")
    path = root / ".m2t/config.json"
    config = json.loads(run("git", "show", "HEAD:.m2t/config.json", cwd=root))
    app = "magento-" + line
    config["magento_root"] = app
    config["graphql"].update(dump=f"db/{app}/dump.sql",
                             env_template=f".m2t/templates/{app}/env.php.template")
    if prepare:
        require(not run("git", "status", "--porcelain", cwd=root))
        path.write_text(json.dumps(config) + "\n")
    require(json.loads(path.read_bytes()) == config
            and run("git", "status", "--porcelain", "--untracked-files=all", cwd=root)
            == "M .m2t/config.json")
    run("sha256sum", "-c", f"db/{app}/SHA256SUMS", cwd=root)
    selection = images.compatibility.resolve_root(root, app)
    require((selection["schema"], selection["revision"]) == (2, 2)
            and tuple(selection[k] for k in ("magento", "profile", "runner")) == ROWS[line][:3])
    return selection


def initialize(root, line, folder, catalog):
    selection = fixture(root, line, prepare=True)
    for name in (selection["runner"], "opensearch3"):
        load(folder, name, catalog[name])
    result = json.loads(run(CLI, "--worktree", root, "init", "--json", timeout=1500))
    runtime = result["runtime"]
    require(result["result"] == "success" and not result["created"]
            and result["magento_root"] == "magento-" + line and runtime["built"] == 0
            and (runtime["magento"], runtime["profile"]) == ROWS[line][:2])
    require(fixture(root, line) == selection)
    return selection


def identities(selection, suite, catalog):
    ids = {}
    roles = images.catalog.requirements(selection, {suite})
    for role, (ref, labels, build) in images.source(ROOT, roles).items():
        image = images.inspect(ref)
        images.catalog.verify(image, ref, labels)
        if build:
            require(image["Id"] == catalog[roles[role]]["id"])
        ids[role] = image["Id"]
    return ids


class RuntimeMismatch(ValueError):
    """Only expected values from ROWS may appear in the public diagnostic."""


def static_receipt(log, home, line, status):
    root = home.parent / "fixture"
    app = root / ("magento-" + line)
    target, cls, method = runpy.run_path(str(NATIVE))["CASES"]["static"]
    execution, worktree, started, end = (log.parent / "selection").read_bytes().split(b"\0")
    require(execution == log.parent.name.encode() and worktree == os.fsencode(root)
            and started.isdigit() and not end and re.fullmatch(r"static-\d{8}T\d{6}Z-[0-9a-f]{8}", log.parent.name))
    report = digest(home.parent / "native.xml")
    require(digest(log.parent / "static.xml") == report)
    require(json.loads((log.parent / "static.json").read_bytes()) == dict(
        target=target, suite="PHP Coding Standard Verification", rule=f"{cls}::{method}",
        status=status, junit=report, inputs=digest(app / "dev/tests/static/phpunit.xml.dist") + ":" + digest(app / target)))


def api_job(directory, root, suite):
    execution, worktree, started, end = (directory / "selection").read_bytes().split(b"\0")
    require(execution == directory.name.encode() and worktree == os.fsencode(root)
            and started.isdigit() and not end and re.fullmatch(suite + r"-\d{8}T\d{6}Z-[0-9a-f]{8}", directory.name))
    job = (directory / "job").read_text().strip()
    require(re.fullmatch(suite + r"-[0-9a-f]{32}", job))
    return job


def api_receipt(directory, home, line, ids, status, token, control, suite):
    root = home.parent / "fixture"
    app = root / ("magento-" + line)
    api = app / "dev/tests/api-functional"
    native_suite = runpy.run_path(str(NATIVE))
    target, cls, method = native_suite["CASES"][suite]
    job = api_job(directory, root, suite)
    require((home.parent / "active").read_text() == token and (directory / "disposed").read_text().strip() == job)
    inputs = [digest(api / f"phpunit_{suite}.xml.dist"), digest(api / "config/install-config-mysql.php.dist"),
              digest(api / "framework/bootstrap.php"), digest(app / target)]
    if control:
        require(suite == "rest")
        changed = native_suite["rest_control"]((app / target).read_bytes())
        inputs[-1] = hashlib.sha256(changed).hexdigest()
        failure = ET.parse(directory / "native.xml").findtext(".//failure") or ""
        require(status == 1 and "Customer Group control mismatch." in failure
                and "Customer Group already exists." in failure)
    evidence = json.loads((directory / f"{suite}.json").read_bytes())
    if suite == "soap":
        exchange, = evidence.pop("exchanges")
        wsdl = exchange.pop("wsdl")
        require(re.fullmatch("[a-f0-9]{64}", wsdl) and exchange == {
            "job": job, "class": cls, "case": hashlib.sha256(method.encode()).hexdigest(),
            "service": "customerGroupRepositoryV1", "operation": "customerGroupRepositoryV1Save",
            "outcome": "response"})
    runtime = evidence.pop("runtime")
    require(evidence == dict(execution=directory.name, job=job, target=target, method=method,
                             resource="Magento_Customer::group", adapter=suite, status=status,
                             inputs=":".join(inputs), junit=digest(home.parent / "native.xml"),
                             native=digest(directory / "native.xml")))
    require(runtime["selection"] == fixture(root, line)
            and {k: v["id"] for k, v in runtime["images"].items()} == ids
            and runtime["inputs"] == {p.name: digest(p) for p in (
                app / "composer.json", app / "composer.lock", root / "db" / app.name / "dump.sql",
                root / ".m2t/templates" / app.name / "env.php.template")})
    verify = native_suite["verify"]
    assertions = verify(directory / "native.xml", suite, bool(status), summary=False)
    require(assertions == verify(home.parent / "native.xml", suite, bool(status), summary=False))
    if control:
        require(assertions == 5)


GUEST_PACKAGES = ("magento/magento2-functional-testing-framework", "codeception/codeception",
                  "codeception/module-webdriver", "php-webdriver/webdriver")
GUEST_VERSIONS = {
    "2.4.7": ("4.7.5", "5.0.13", "3.2.1", "1.15.1"),
    "2.4.8": ("5.0.3", "5.2.1", "4.0.3", "1.15.2"),
    "2.4.9": ("6.0.1", "5.3.5", "4.0.5", "1.16.0"),
}
GUEST_DIGEST = "sha256:261c996ee21706823719c9950ba7653752bd8eda9098a155802d4698bd9a412c"
GUEST_CONFIG = "sha256:a3a4136e66fa3ca23ce5f67ae89bf788c81a7bd42930bfd293b904fa8cdd705b"


def guest_runtime(line, image_id):
    require(image_id in (GUEST_DIGEST, GUEST_CONFIG))
    mftf, codeception, module, client = GUEST_VERSIONS[line]
    return dict(test="M2tStorefrontProductTest", mftf=mftf, codeception=codeception,
                webdriverModule=module, phpWebdriver=client, browserDigest=GUEST_DIGEST,
                imageId=image_id, browserVersion="156.0.8078.149", driverVersion="156.0.8078.149")


def guest_reports(report, exported, path, cls, name, status):
    """The native leaf and the sanitized export must agree on time, count and outcome."""
    tree = ET.fromstring(report)
    suite, = tree
    case, = suite
    public = ET.parse(exported).getroot()
    leaf, = public
    totals = dict(tests="1", assertions="1", failures=str(status), skipped="0", errors="0")
    duration = case.get("time", "")
    require(tree.tag == "testsuites" and not tree.attrib and suite.tag == public.tag == "testsuite"
            and suite.attrib == dict(totals, name=r"Magento\FunctionalTestingFramework.functional",
                                     useless="0", time=duration)
            and re.fullmatch(r"\d{1,4}\.\d{1,12}", duration) and public.attrib == totals
            and case.tag == leaf.tag == "testcase"
            and leaf.attrib == {"class": cls, "name": name, "assertions": "1", "time": duration}
            and leaf.attrib.items() <= case.attrib.items() and case.get("file") == path
            and [node.tag for node in leaf] == ["failure"] * status
            and len(case.findall("failure")) == status
            and all(node.tag in ("failure", "system-out", "system-err") and not len(node) for node in case))
    if status:
        require(leaf[0].text == "Functional assertion failed" and not len(leaf[0]))


def guest_receipt(directory, home, line, ids, status, token, control):
    """Replay only the frozen journey; never publish a caller-supplied path or observation."""
    root = home.parent / "fixture"
    app = root / ("magento-" + line)
    job = api_job(directory, root, "functional")
    require((home.parent / "active").read_text() == token and (directory / "disposed").read_text().strip() == job)
    read = lambda name: json.loads((directory / name).read_bytes(), object_pairs_hook=unique)
    owner = read("functional-owner.json")
    env = owner["environment"]
    evidence = read("functional.json")
    runtime = evidence["runtime"]
    require(owner["execution"] == directory.name and owner["channels"] == env["name"] + "_channels"
            and env["identity"]["job"] == job and env["identity"]["worktree"] == str(root)
            and owner["runtime"] == runtime and runtime["selection"] == fixture(root, line)
            and runtime["inputs"] == {p.name: digest(p) for p in (
                app / "composer.json", app / "composer.lock", root / "db" / app.name / "dump.sql",
                root / ".m2t/templates" / app.name / "env.php.template")})
    lock = json.loads((app / "composer.lock").read_bytes())
    packages = {p["name"]: p["version"] for p in lock["packages"] + lock["packages-dev"]}
    output = (directory / "output.log").read_text(errors="replace").splitlines()
    require(runtime["functional"] == dict(zip(GUEST_PACKAGES, GUEST_VERSIONS[line]))
            == {name: packages[name] for name in GUEST_PACKAGES}
            and all(output.count(f"m2t: {name} {packages[name]}") == 1 for name in GUEST_PACKAGES))
    browser = images.inspect(images.catalog.BROWSER)
    images.catalog.verify(browser, images.catalog.BROWSER, {})
    observed = guest_runtime(line, browser["Id"])
    require(runtime["images"]["browser"]["ref"] == "docker.io/selenium/standalone-chromium@" + GUEST_DIGEST
            and {k: v["id"] for k, v in runtime["images"].items()} == dict(ids, browser=browser["Id"]))
    native = runpy.run_path(str(NATIVE))
    target, cls, name = native["CASES"]["functional"]
    xml = native["GUEST_XML"].read_bytes()
    if control:
        require(status == 1)
        target, xml = native["GUEST_CONTROL"], native["guest_control"]()
        cls, name = cls.replace(name, "WrongSkuTest"), "WrongSkuTest"
    steps = ["/catalogsearch/result/?q=Joust", "Joust Duffle Bag", "WRONG-SKU" if control else "24-MB01",
             ".product.attribute.sku .value"]
    sha = lambda b: hashlib.sha256(b).hexdigest()
    generation, encoded, report = (directory / "functional.report").read_bytes().split(b"\n", 2)
    events = base64.b64decode(encoded, validate=True)
    trace = (directory / "browser.jsonl").read_bytes()
    lines = lambda data: [json.loads(row, object_pairs_hook=unique) for row in data.splitlines()]
    ready, stop, session, click, closed = lines(trace)
    sid = session["session"]
    caps = dict(name="chrome", browser=observed["browserVersion"], driver=observed["driverVersion"])
    require(re.fullmatch("[0-9a-f]{64}", sid) and re.fullmatch("[0-9a-f]{64}", ready["session"])
            and ready["session"] != sid and session == dict(caps, session=sid)
            and ready == dict(caps, session=ready["session"]) and stop == dict(closed=ready["session"])
            and re.fullmatch("[0-9a-f]{64}", click["element"])
            and click == dict(click=sid, element=click["element"]) and closed == dict(closed=sid))
    path = f"/tmp/m2t-functional/dev/tests/acceptance/tests/functional/Magento/_generated/default/{name}Cest.php"
    generated = evidence["generated"]
    require(re.fullmatch("[a-f0-9]{64}", generated) and json.loads(generation, object_pairs_hook=unique) == dict(
        name=name, path=path, steps=steps, xml=sha(xml), generated=generated))
    guest_reports(report, home.parent / "native.xml", path, cls, name, status)
    failed = bool(status)
    assertions = native["verify"](home.parent / "native.xml", "functional", failed, summary=False,
                                  guest_control=control)
    start, page, link, see, outcome, end = lines(events)
    common = dict(job=job, execution=directory.name)
    identity = cls + ":" + name
    origin = "http://m2t.test:8080"
    product = origin + "/joust-duffle-bag.html"
    action = dict(common, windows=1, session=sid, failed=False)
    anchor = {} if control else {"anchor": dict(session=sid, element=click["element"], text=steps[1], href=product)}
    require(start == dict(common, event="start", identity=identity, generated=generated)
            and page == dict(action, event="amOnPage", args=steps[:1], url=origin+steps[0])
            and link == dict(action, event="click", args=steps[1:2], url=product, **anchor)
            and see == dict(action, event="see", args=steps[2:], url=product, failed=failed,
                            visible=1, matched=int(not failed), exact=not failed)
            and outcome == (dict(common, event="failure", assertion=True) if failed else dict(common, event="success"))
            and end == dict(common, event="end", identity=identity, assertions=assertions))
    inputs = digest(app / "dev/tests/api-functional/config/install-config-mysql.php.dist") + ":" + (sha(xml) if control else "-")
    require(evidence == dict(common, target=target, identity=identity, executed=1, assertions=assertions, status=status,
                             generated=generated, inputs=inputs, xml=sha(xml), native=sha(report), events=sha(events),
                             browser=sha(trace), junit=digest(home.parent / "native.xml"), runtime=runtime,
                             observation=dict(session=sid, version=caps["browser"], steps=steps, url=product,
                                              visible=1, matched=int(not failed), exact=not failed)))
    return observed


def observe(home, line, ids, suite, status, token, control=False):
    log, = (home / ".local/state/m2t").glob("*/*/output.log")
    extra = {}
    if suite in ("unit", "static", "rest", "soap", "functional"):
        receipt = dict(row.split("=", 1) for row in (log.parent / "result").read_text().splitlines())
        require(receipt["execution"] == log.parent.name and receipt["status"] == str(status))
        if suite == "static":
            require(receipt["log"] == str(log))
            static_receipt(log, home, line, status)
        if suite in ("rest", "soap"):
            require(receipt["log"] == str(log))
            api_receipt(log.parent, home, line, ids, status, token, control, suite)
        if suite == "functional":
            require(receipt["log"] == str(log))
            require(receipt["phase"] == ("Functional execution" if status else "complete"))
            extra["functional"] = guest_receipt(log.parent, home, line, ids, status, token, control)
    else:
        run(CLI, "runs", "verify", log.parent.name)
        receipt = json.loads(run(CLI, "runs", "show", log.parent.name, "--json"))
        require(receipt["kind"] == suite and receipt["terminal"] is True
                and receipt["state"] == ("failed" if status else "passed")
                and receipt["exit_code"] == status and receipt["code"]["head"] == FIXTURE
                and receipt["code"]["worktree"] == str(home.parent / "fixture"))
        if suite == "graphql":
            require(receipt["process"]["sandbox_id"] == token)
    output = log.read_text(errors="replace")
    if suite == "soap":
        require("m2t: SOAP adapter verified; protected schema denied (salesOrderRepositoryV1, 401)" in output)
    (php, composer, magento, phpunit), = re.findall(
        r"m2t: PHP ([\d.]+) Composer ([\d.]+) Magento ([\w.-]+) PHPUnit ([\d.]+)", output)
    if (magento != ROWS[line][0] or phpunit != ROWS[line][3]
            or not re.fullmatch(r"8\." + ROWS[line][2][-1] + r"\.\d+", php)
            or not re.fullmatch(r"2\.10\.\d+", composer)):
        raise RuntimeMismatch()
    if suite == "static":
        require(f"({ids['runner']})" in output and set(ids) == {"runner"})
    services = {}
    for role, version, image in re.findall(r"m2t: (db|cache|amqp|search) ([\d.]+) (sha256:[a-f0-9]{64})", output):
        require(image == ids[role])
        services[role] = version
    require(services.keys() == ids.keys() - {"runner"})
    return dict(profile=ROWS[line][1], php=php, composer=composer, phpunit=phpunit,
                images=ids, services=services, **extra)


def seeded(root):
    # The application HTTP service stops after the test. Query the same
    # functional index from its runner on the private application network.
    runner = run("docker", "ps", "-q", "--filter", "label=m2t.worktree=" + str(root),
                 "--filter", "label=com.docker.compose.service=runner")
    require(re.fullmatch("[0-9a-f]{12}", runner))
    response = run("docker", "exec", runner, "curl", "-fsS", "--max-time", "15",
                   "http://search:9200/m2t_functional_*/_search?q=sku:24-MB01&_source=sku")
    require(any(hit["_source"]["sku"] == "24-MB01" for hit in json.loads(response)["hits"]["hits"]))


def cleanup(root, suite, token):
    if suite in ("unit", "static"):
        # No application selection. The CLI reconciles scratch; the isolated
        # job daemon owns the persistent runner and vendor generation.
        return
    if suite in ("rest", "soap", "functional"):
        executions = root.parent / "home/.local/state/m2t/executions"
        jobs = list(executions.glob(f"{suite}-*/job"))
        if not jobs:
            return
        path, = jobs
        require((root.parent / "active").read_text() == token)
        token = api_job(path.parent, root, suite)
        if (path.parent / "disposed").exists():
            require((path.parent / "disposed").read_text().strip() == token)
            return
        # Recover under the same admission/job locks and immutable service
        # checks as the CLI. General down must refuse live functional services.
        lifecycle = ROOT / "skills/m2t-integration-tests/scripts/lib/lifecycle_cli.py"
        run("timeout", "-k", "5", "120", sys.executable, "-I", lifecycle, f"dispose-{suite}",
            "--state", executions.parent, "--worktree", root, "--scope", "graphql",
            "--job", token, "--execution", path.parent.name, timeout=135)
        require((path.parent / "disposed").read_text().strip() == token)
        return
    args = [CLI, "--worktree", root, "down", "--scope", suite]
    if suite == "graphql":
        args += ["--sandbox-id", token]
    for mode in ("--dry-run", "--yes"):
        run(*args, mode, timeout=120)


def functional_environment():
    # Hosted browser tools export settings the CLI correctly refuses. Start
    # with the cell's private HOME and keep the same daemon and CI identity.
    env = dict(HOME=os.environ["HOME"], PATH=os.environ["PATH"], LC_ALL="C.UTF-8", GIT_TERMINAL_PROMPT="0")
    keys = ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_DEFAULT_PLATFORM",
            "DOCKER_TLS", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH",
            "CI", "GITHUB_ACTIONS", "GITHUB_EVENT_NAME", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
            "MATRIX_SHA", "BUILD_ATTEMPT", "CATALOG")
    env.update({key: os.environ[key] for key in keys if key in os.environ})
    return env


def native(command, log, timeout=2400, *, suite=None):
    env = functional_environment() if suite == "functional" else None
    with log.open("xb") as out, subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT,
                                                 stdin=subprocess.DEVNULL, start_new_session=True, env=env) as proc:
        try:
            return proc.wait(timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
            return 124 if isinstance(error, subprocess.TimeoutExpired) else 130


def exercise(line, suite, attempt):
    return (line, suite, attempt) == ("2.4.9", "unit", 1) and (
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("GITHUB_REF") == "refs/heads/issue-122-matrix"
        and os.environ.get("MATRIX_EXERCISE") == "true")


def cell(work, folder, line, suite, retry_cleanup=False, *, fail_rest=False, fail_functional=False):
    if fail_rest or fail_functional:
        require(fail_rest != fail_functional and suite == ("rest" if fail_rest else "functional")
                and os.environ.get("GITHUB_EVENT_NAME") == "local"
                and "GITHUB_ACTIONS" not in os.environ and not retry_cleanup)
    run_id, attempt = int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"])
    token = f"matrix-{run_id}-{attempt}-{line}-{suite}"
    root = work / "fixture"
    home = work / "home"
    auth = home / ".composer/auth.json"
    os.environ.update(HOME=str(home), GIT_TERMINAL_PROMPT="0")
    for key in list(os.environ):
        if key.startswith(("XDG_", "M2T_", "COMPOSER_", "GH_", "DOCKER_CONFIG", "SSH_", "GIT_CONFIG_")) \
                or key in ("GITHUB_TOKEN", "GIT_ASKPASS"):
            del os.environ[key]
    marker = work / "active"
    if retry_cleanup:
        if marker.exists():
            require(marker.read_text() == token)
            cleanup(root, suite, token)
            marker.unlink()
        auth.unlink(missing_ok=True)
        return 0
    work.mkdir(mode=0o700)
    record = dict(schema=1, sha=os.environ["MATRIX_SHA"], fixture=FIXTURE, runId=run_id, attempt=attempt,
                  buildAttempt=int(os.environ["BUILD_ATTEMPT"]), catalog=os.environ["CATALOG"],
                  line=line, magento=None, suite=suite, status="error", executed=0, assertions=0,
                  runtime=None, runUrl=RUNS + str(run_id))
    status = 1
    stage = "setup"
    start = time.monotonic()
    try:
        home.mkdir(mode=0o700)
        auth.parent.mkdir(mode=0o700)
        auth.touch(mode=0o600, exist_ok=False)
        auth.write_text("{}")
        require(auth.stat().st_mode & 0o777 == 0o600)
        require(not run("docker", "ps", "-aq") and not run("docker", "volume", "ls", "-q"))
        catalog = validate((folder / "catalog.json").read_bytes(), record["catalog"])
        stage = "init"
        selection = initialize(root, line, folder, catalog)
        ids = identities(selection, suite, catalog)
        require(inspect("opensearch3") == catalog["opensearch3"]["id"])
        print(f"setup {time.monotonic()-start:.1f}s")
        stage = "native"
        report = work / "native.xml"
        _, command, count, _ = SUITES[suite]
        args = [sys.executable, "-B", NATIVE, root, command, report, "--cli", CLI, "--matrix"]
        if suite == "graphql":
            args += ["--sandbox-id", token]
        injected = exercise(line, suite, attempt)
        if injected:
            args += ["--fail-unit"]
        if fail_rest:
            args += ["--fail-rest"]
        if fail_functional:
            args += ["--fail-functional"]
        marker.write_text(token)
        started = time.time_ns()
        status = native(args, work / "private.log", suite=suite)
        print(f"native {(time.time_ns()-started)/1e9:.1f}s exit {status}")
        stage = "evidence"
        require(status in (0, 1) and report.lstat().st_mtime_ns >= started and (not injected or status == 1))
        require(fixture(root, line) == selection and identities(selection, suite, catalog) == ids)
        observation = observe(home, line, ids, suite, status, token, fail_rest or fail_functional)
        assertions = runpy.run_path(str(NATIVE))["verify"](report, command, bool(status), summary=False,
                                                          guest_control=fail_functional)
        duration = sum(float(c.attrib["time"]) for c in ET.parse(report).iter("testcase"))
        print(f"JUnit leaves {duration:.3f}s")
        for timings in (home / ".local/state/m2t/runs").glob("*/timings.tsv"):
            for line_item in timings.read_text().splitlines()[:80]:
                if re.fullmatch(r"(services|vendor|install|preparation|phpunit|http_readiness|targeted_index|source_dump|hygiene|phpunit_process)\t[0-9.]{1,12}\t0", line_item):
                    print(line_item)
        if suite == "graphql":
            seeded(root)
        record.update(status="failed" if status else "passed", magento=selection["magento"],
                      runtime=observation, executed=count, assertions=assertions)
        stage = "cleanup"
    except (Exception, KeyboardInterrupt) as exc:
        print(f"{stage}: {type(exc).__name__}")
        if suite == "functional" and stage in ("native", "evidence"):
            print(f"Check {line} Functional setup, private execution and disposal. Expected MFTF "
                  f"{GUEST_VERSIONS[line][0]}, Chromium and ChromeDriver 156.0.8078.149.")
        if isinstance(exc, RuntimeMismatch):
            patch, _, runner, phpunit = ROWS[line]
            print(f"Check {line} fixture and runner: expected Magento {patch}, PHP 8.{runner[-1]}, "
                  f"Composer 2.10 and PHPUnit {phpunit}.")
        (work / "diagnostic.log").write_text(traceback.format_exc())
        status = status or 1
    finally:
        before = time.monotonic()
        try:
            auth.unlink(missing_ok=True)
            if marker.exists():
                cleanup(root, suite, token)
                marker.unlink()
        except (Exception, KeyboardInterrupt):
            status = status or 1
            if record["status"] == "passed":
                record.update(status="error", executed=0, assertions=0)
        record["timestamp"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        (work / "result.json").write_text(json.dumps(record))
        print(f"cleanup {time.monotonic()-before:.1f}s")
        message = f"{line} {suite}: {record['status']} ({record['executed']} executed; last phase: {stage})"
        print(message)
        if "GITHUB_STEP_SUMMARY" in os.environ:
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
                print(message, file=stream)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("line", choices=ROWS)
    parser.add_argument("suite", choices=SUITES)
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--fail-rest", action="store_true", help="local disposable JSON assertion control")
    parser.add_argument("--fail-functional", action="store_true", help="local disposable wrong-SKU control")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(cell(args.work.resolve(), args.folder.resolve(), args.line, args.suite, args.cleanup,
                  fail_rest=args.fail_rest, fail_functional=args.fail_functional))
