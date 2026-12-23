"""Single result owner and coordinator for one public E2E invocation."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

START = time.monotonic()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import composer_credentials
import database_provision as db
import dependency_store
import e2e_inputs as inputs
import e2e_runtime as runtime
import environment
import environment_lifecycle as lifecycle
import search_runtime
import search_service
import shared_database as shared

OPTIONS = {"up": {"adapter", "timeout"}, "status": set(), "seed": {"scenario"},
           "reset": set(), "down": {"yes", "dry-run"}}
ERRORS = {
    "usage": (64, "Check m2t --help and supply one explicit sandbox ID."),
    "worktree": (65, "Select the original Magento Git worktree with --worktree."),
    "invalid_config": (78, "Check magento_root in the Git worktree's .m2t/config.json and restore the selected Magento directory."),
    "adapter": (78, "Check the committed adapter, scenarios and tracked test inputs."),
    "unknown_scenario": (78, "Choose a scenario declared by the bound adapter."),
    "incompatible": (78, "Use a fresh ID or authorize exact retirement before recreating."),
    "vendor": (70, "Check fixed Composer prerequisites and dependency installation."),
    "platform": (76, "Check the local Linux amd64 engine (28+) and runner platform."),
    "busy": (73, "Preserve this selection until the current operation finishes."),
    "timeout": (69, "Withhold the endpoint; check status for this ID before authorized recovery."),
    "readiness": (69, "Withhold the endpoint; verify status and preserve uncertain resources."),
    "seed_failed": (69, "Withhold the endpoint; authorize reset of this ID before reuse."),
    "recovery_required": (78, "Authorize scoped reset or preview exact retirement with down --dry-run."),
    "ownership": (78, "Preserve resources and escalate for ownership verification."),
    "unexpected": (78, "Withhold both URLs, preserve the sandbox and report the failure to the operator."),
    "interrupted": (130, "Check this ID with status before authorized recovery."),
}


class Failure(BaseException):
    def __init__(self, reason, code=None):
        self.reason = reason
        self.code = code or ERRORS[reason][0]


def parse(args, result):
    options = {}
    while args and args[0] != "e2e":
        if "worktree" in options:
            raise Failure("usage")
        key, sep, value = args.pop(0).partition("=")
        if key != "--worktree" or (not sep and not args):
            raise Failure("usage")
        options["worktree"] = value if sep else args.pop(0)
        if not options["worktree"]:
            raise Failure("usage")
    if len(args) < 2 or args[1] not in OPTIONS:
        raise Failure("usage")
    action = result["action"] = args[1]
    del args[:2]
    while args:
        flag, sep, value = args.pop(0).partition("=")
        name = flag[2:]
        if not flag.startswith("--") or name not in OPTIONS[action] | {"json", "sandbox-id"} or name in options:
            raise Failure("usage")
        if name in {"json", "yes", "dry-run"}:
            if sep:
                raise Failure("usage")
            options[name] = True
            continue
        if not sep and (not args or args[0].startswith("--")):
            raise Failure("usage")
        options[name] = value if sep else args.pop(0)
        if name == "sandbox-id" and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", options[name]):
            result["sandbox_id"] = options[name]
    if (not result["sandbox_id"] or action == "up" and not inputs.NAME.fullmatch(options.get("adapter", ""))
            or action == "seed" and not inputs.NAME.fullmatch(options.get("scenario", ""))
            or action == "down" and len(OPTIONS[action].intersection(options)) != 1):
        raise Failure("usage")
    if action == "up":
        timeout = options.get("timeout", "900")
        if not re.fullmatch("[1-9][0-9]{0,3}", timeout) or int(timeout) > 3600:
            raise Failure("usage")
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, START + int(timeout) - time.monotonic()))
    return options


def checksum(path):
    digest = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        while data := stream.read(1024 * 1024):
            digest.update(data)
    return digest.hexdigest()


class Sandbox:
    pending = False
    writing = False
    opening = False
    record = None
    magento_root = None
    fingerprint = None

    def __init__(self, options, result, source, stack):
        self.options, self.result, self.source, self.stack = options, result, source, stack
        self.action, self.job = result["action"], result["sandbox_id"]
        self.state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state").resolve() / "m2t"
        try:
            self.root = environment.resolve_project(self.state, options.get("worktree", "."))
            self.expected = environment.identity(self.root, "e2e", self.job)
            if (self.expected["identity"]["project"]["kind"] != "git"
                    or self.state.is_relative_to(self.root) or Path(tempfile.gettempdir()).is_relative_to(self.root)):
                raise ValueError
        except (OSError, ValueError):
            raise Failure("worktree")
        self.path = self.state / "environments-v2" / self.expected["name"]
        self.journal = self.path / "e2e.json"
        self.baseline = self.path / "installed.tar"

    def lock(self, name, mode):
        directory = self.state / "locks"
        create = self.action == "up"
        if create:
            directory.mkdir(parents=True, exist_ok=True)
        if directory.is_symlink():
            raise Failure("ownership")
        try:
            fd = os.open(directory / (name + ".lock"), os.O_NOFOLLOW | os.O_RDWR | (os.O_CREAT if create else 0), 0o600)
        except FileNotFoundError:
            if create:
                raise
            return False
        self.stack.callback(os.close, fd)
        fcntl.flock(fd, mode if create else mode | fcntl.LOCK_NB)
        return True

    def read(self):
        environment.checked_record(self.path / "ownership.json", self.expected)
        record = json.loads(db.read_private(self.journal))
        if (record["environment"] != self.expected["digest"] or record["version"] != 1
                or not inputs.NAME.fullmatch(record["adapter"]) or not re.fullmatch("[a-f0-9]{32}", record["generation"])):
            raise Failure("ownership")
        self.result["adapter"] = record["adapter"]
        return record

    def publish(self, phase):
        self.record.update(phase=phase, pending=self.action if phase == "preparing" else None)
        db.atomic_json(self.journal, self.record)

    def begin(self):
        self.record.pop("interrupted_writer", None)
        self.record.update(generation=secrets.token_hex(16), pid=os.getpid())
        self.pending = True
        self.publish("preparing")

    def select(self):
        try:
            selected = inputs.selection(self.root)
        except inputs.InvalidSelection:
            raise Failure("invalid_config")
        # Journals written before configurable roots could only describe src.
        bound = self.record.get("magento_root", "src") if self.record else self.magento_root
        if bound is not None and selected != bound:
            raise Failure("incompatible")
        self.magento_root = selected

    def inputs(self, destination=None):
        try:
            adapter, fingerprint, selected = inputs.snapshot(self.root, self.options["adapter"], destination)
        except inputs.InvalidSelection:
            raise Failure("invalid_config")
        except inputs.SelectionChanged:
            raise Failure("incompatible")
        except (ValueError, TypeError, KeyError, OSError, subprocess.CalledProcessError, RecursionError):
            raise Failure("adapter")
        if (self.magento_root is not None and self.magento_root != selected
                or self.fingerprint is not None and self.fingerprint != fingerprint):
            raise Failure("incompatible")
        self.magento_root = selected
        self.fingerprint = fingerprint
        return adapter, fingerprint

    def verify_inputs(self):
        self.select()
        self.adapter, fingerprint = self.inputs()
        if fingerprint != self.record["inputs"]:
            raise Failure("incompatible")

    def prepare(self, daemon):
        scratch = self.stack.enter_context(contextlib.ExitStack())
        directory = Path(tempfile.mkdtemp(prefix="m2t-e2e-"))
        scratch.callback(self.discard_snapshot, directory)
        self.adapter, fingerprint = self.inputs(directory)
        runner = runtime.image(self.source)
        desired = search_runtime.resolve(runtime.HOME.parent, self.source)
        search_service.require_empty_application(self.expected)
        self.select()
        environment.ensure(self.state, self.expected)
        self.result["adapter"] = self.options["adapter"]
        self.record = dict(version=1, environment=self.expected["digest"], daemon=daemon,
                           magento_root=self.magento_root,
                           adapter=self.options["adapter"], inputs=fingerprint, runner=runner,
                           search={"desired": desired, "before": None})
        self.begin()
        try:
            store = dependency_store.Store(self.state)
            project = directory / "project"
            description = store.describe(project, self.magento_root, runner, self.expected)
            self.stack.enter_context(dependency_store.locked(Path(description["use_lock"]), shared_lock=True))
            vendor = store.prepare(project, self.magento_root, runner, self.expected, description["digest"])
        except dependency_store.PlatformError:
            raise Failure("platform")
        except Exception:
            traceback.print_exc()
            raise Failure("vendor")
        self.select()
        try:
            package = inputs.package(directory, self.magento_root)
        except (OSError, ValueError):
            raise Failure("adapter")
        infrastructure = shared.prepare(self.state, runtime.HOME / "compose/shared-database.yaml",
                                        os.environ.get("M2T_DB_IMAGE", "mariadb:11.4"), 180)
        db.provision(self.state, self.expected, infrastructure)
        self.record.update(network=infrastructure["name"] + "-network", vendor=vendor["digest"], volume=vendor["volume"])
        self.publish("preparing")
        search_service.require_empty_application(self.expected)
        base, env = runtime.compose(self.path, self.expected, self.record)
        items = runtime.resources(self.expected)
        runtime.topology(self.expected, self.record, items, started=False)
        self.record.update(resources=items)
        self.publish("preparing")
        subprocess.run([*base, "start", "--wait", "--wait-timeout", "180", "runner", "search", "valkey", "amqp", "relay"],
                       env=env, cwd=runtime.HOME, check=True)
        port = runtime.topology(self.expected, self.record, runtime.resources(self.expected), started=True)
        self.record.update(port=port, minimum=search_service.check(self.expected, self.record["search"], ready=True))
        self.publish("preparing")
        self.services = runtime.ids(items)
        runtime.verify(self.state, self.path, self.expected, self.record)
        self.writing = True
        with tempfile.TemporaryFile() as archive:
            subprocess.run(["tar", "-C", package, "-cf", "-", "."], stdout=archive, check=True)
            # Include normal cleanup in the budget, before publishing a URL.
            shutil.rmtree(directory)
            scratch.pop_all()
            archive.seek(0)
            subprocess.run(["docker", "exec", "-i", self.services["runner"], "tar", "--no-same-owner",
                            "-C", "/app", "-xf", "-"], stdin=archive, check=True)
        mode = self.adapter["install"]["mode"]
        install = inputs.INSTALL if mode == "dump" else {}
        self.select()
        self.runner("prepare", mode, install.get("dump", ""), install.get("template", ""))
        self.verify_inputs()
        with self.baseline.open("xb") as archive:
            self.runner("capture", stdout=archive)
        self.record.update(baseline=checksum(self.baseline))
        self.open()

    @staticmethod
    def discard_snapshot(directory):
        # Unlinking an interrupted copy can take seconds under load. Pass only
        # the private mkdtemp path, with no inherited locks or client streams.
        try:
            subprocess.Popen(["/bin/rm", "-rf", "--", directory], env={},
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            traceback.print_exc()

    def runner(self, operation, *args, **kwargs):
        config = self.adapter["config"]
        subprocess.run(["docker", "exec", "-i", self.services["runner"], "m2t-e2e", operation,
                        self.url(), config["locale"], config["currency"], config["timezone"], *args],
                       check=True, **kwargs)

    def url(self):
        return f'http://127.0.0.1:{self.record["port"]}/'

    def ready(self):
        http = lifecycle.inspected("container", self.services["http"])
        attempts = 12 if self.opening or self.action == "up" else 1
        if not http["State"]["Running"] or not runtime.probe(self.record["port"], attempts):
            raise Failure("readiness")
        self.verify_inputs()
        if self.read() != self.record:
            raise Failure("ownership")
        if self.pending:
            self.publish("ready")
        self.result.update(state="ready", base_url=self.url(), graphql_url=self.url() + "graphql")
        self.pending = self.opening = False

    def open(self):
        self.writing = False
        self.publish("preparing")
        runtime.verify(self.state, self.path, self.expected, self.record)
        self.select()
        self.opening = True
        shared.docker("start", self.services["http"])
        self.ready()

    def close(self):
        http = self.services["http"]
        shared.docker("stop", "-t", "10", http)
        if lifecycle.inspected("container", http)["State"]["Running"]:
            raise Failure("busy")

    def mutate(self):
        case = self.options.get("scenario")
        if self.read() != self.record:
            raise Failure("ownership")
        self.verify_inputs()
        self.begin()
        self.close()
        runtime.verify(self.state, self.path, self.expected, self.record)
        self.select()
        self.writing = True
        if case:
            path = ".m2t/e2e/" + self.record["adapter"] + "/" + self.adapter["scenarios"][case]
            script = "/app/" + path
            if shared.docker("exec", self.services["runner"], "realpath", "-e", script) != script:
                raise Failure("incompatible")
            actual = shared.docker("exec", self.services["runner"], "sha256sum", script).split()[0]
            self.verify_inputs()
            if actual != checksum(self.root / path):
                raise Failure("incompatible")
            try:
                self.runner("seed", path)
            except subprocess.CalledProcessError:
                raise Failure("seed_failed")
        else:
            shared.docker("restart", self.services["amqp"], self.services["valkey"])
            for _ in range(60):
                if all(lifecycle.inspected("container", self.services[key])["State"]["Health"]["Status"] == "healthy"
                       for key in ("amqp", "valkey")):
                    break
                time.sleep(1)
            else:
                raise Failure("readiness")
            self.verify_inputs()
            with self.baseline.open("rb") as archive:
                self.runner("reset", stdin=archive)
        self.open()

    def retire(self, daemon):
        # Ownership and retirement survive a missing or changed application.
        if self.record and self.record["daemon"] != daemon:
            raise Failure("ownership")
        plan = lifecycle.plan(self.state, self.root, "e2e", self.job)
        if len(plan["records"]) != 1:
            raise Failure("ownership")
        self.services = runtime.ids(plan["resources"])
        if self.options.get("dry-run"):
            self.result["preview"] = {"containers": sorted(self.services), "resources": len(plan["resources"]),
                                      "database": bool(plan["records"][0]["database"])}
            if self.record and self.record["phase"] == "ready":
                self.select()
                self.validate_existing(daemon)
            return
        if "http" in self.services:
            # Validate the server-side owner before disrupting a live client.
            # Partial deletion retries use the lifecycle's deletion receipt.
            if lifecycle.inspected("container", self.services["http"])["State"]["Running"]:
                runtime.database(self.state, self.path, self.expected, self.record)
            self.close()
        lifecycle.remove(self.state, plan)
        self.result["state"] = "stopped"

    def execute(self):
        # Up owns both locks before it publishes any registration. Readers
        # never create missing locks; presence without both is unverifiable.
        admitted = self.lock("v2-admission-" + self.expected["worktree_id"], fcntl.LOCK_SH)
        try:
            locked = self.lock(self.expected["name"], fcntl.LOCK_EX)
        except BlockingIOError:
            if self.action == "status" and self.journal.exists():
                record = self.read()
                if record["phase"] == "preparing" and record["pending"] in OPTIONS:
                    os.kill(record["pid"], 0)
                    self.result["state"] = "preparing"
                    return
            raise
        existing = environment.list_owned(self.state, self.root)["records"]
        present = any(item["digest"] == self.expected["digest"] for item in existing)
        if not present and self.action != "up":
            if self.action != "down":
                self.select()
            if self.action in ("status", "down"):
                self.result["state"] = "stopped"
                return
            raise Failure("recovery_required")
        if not admitted or not locked:
            raise Failure("ownership")
        if present and self.action != "down":
            self.record = self.read()
            self.select()
        if self.action == "up":
            if not present:
                self.inputs()
            try:
                composer_credentials.read_fixed()
            except Exception:
                raise Failure("vendor")
        try:
            daemon = runtime.daemon()
        except Exception:
            raise Failure("platform")
        if not present:
            self.prepare(daemon)
            return
        if self.action == "down":
            if self.journal.exists():
                self.record = self.read()
            self.retire(daemon)
            return
        self.validate_existing(daemon)
        if self.action in ("seed", "reset"):
            self.result.update(state="failed", base_url=None, graphql_url=None)
            self.mutate()

    def validate_existing(self, daemon):
        if self.record["daemon"] != daemon or (self.path / "lifecycle-deletion.json").exists():
            raise Failure("ownership")
        if self.record["phase"] != "ready" and self.action != "reset":
            raise Failure("recovery_required")
        if not self.record.get("baseline") or not self.baseline.is_file() or checksum(self.baseline) != self.record["baseline"]:
            raise Failure("recovery_required")
        if self.action == "up":
            if (self.options["adapter"] != self.record["adapter"] or runtime.image(self.source) != self.record["runner"]
                    or search_runtime.resolve(runtime.HOME.parent, self.source) != self.record["search"]["desired"]
                    or not runtime.verify_vendor(self.state, self.expected, self.record, current=True)):
                raise Failure("incompatible")
        self.options["adapter"] = self.record["adapter"]
        self.verify_inputs()
        if self.action == "seed" and self.options["scenario"] not in self.adapter["scenarios"]:
            raise Failure("unknown_scenario")
        self.services = runtime.ids(self.record["resources"])
        if self.action == "reset" and self.record["phase"] == "failed" and self.record.get("interrupted_writer"):
            items = runtime.resources(self.expected)
            runtime.topology(self.expected, self.record, items, started=False)
            runtime.database(self.state, self.path, self.expected, self.record)
            if lifecycle.inspected("container", self.services["http"])["State"]["Running"]:
                raise Failure("ownership")
            self.select()
            shared.docker("start", self.services["runner"])
        runtime.verify(self.state, self.path, self.expected, self.record)
        if self.action != "reset":
            self.runner("check")
            self.ready()

    def abort(self, interrupted):
        if self.pending:
            if self.writing and interrupted:
                self.record["interrupted_writer"] = True
            for role, stop in (("http", self.opening), ("runner", self.writing and interrupted)):
                if stop:
                    with contextlib.suppress(Exception):
                        subprocess.run(["docker", "kill", self.services[role]], timeout=2)
            with contextlib.suppress(Exception):
                self.publish("failed")


def diagnostic(result, log):
    detail = result["guidance"] or result["state"]
    if result["graphql_url"]:
        detail += f' base_url={result["base_url"]} graphql_url={result["graphql_url"]}'
    if "preview" in result:
        detail += " preview=" + json.dumps(result["preview"], separators=(",", ":"))
    safe_log = log if len(log) <= 512 and log.isprintable() else "unavailable"
    stage = result["error_code"] or result["state"]
    return (f'm2t: e2e {result["action"]} {stage} status {result["exit_code"]} '
            f'sandbox={result["sandbox_id"]}: {detail} (log: {safe_log})\n')


def main():
    source, *args = sys.argv[1:]
    structured = "--json" in args
    result = dict(version=1, action=None, sandbox_id=None, adapter=None, state="failed",
                  result="ok", exit_code=0, base_url=None, graphql_url=None, error_code=None, guidance=None)
    out, err = os.dup(1), os.dup(2)
    os.umask(0o077)
    with open(os.devnull, "w") as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
    for key in list(os.environ):
        if key.startswith(("GIT_", "COMPOSE_")) or key in ("BASH_ENV", "COMPOSER_AUTH", "TAR_OPTIONS"):
            del os.environ[key]
    cancellation = None

    def interrupt(number, frame):
        nonlocal cancellation
        if cancellation is None:
            cancellation = (Failure("timeout") if number == signal.SIGALRM
                            else Failure("interrupted", 128 + number))
            # Bound unwinding of blocking helper finalizers as well.
            signal.setitimer(signal.ITIMER_REAL, 1)
        raise cancellation

    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGALRM):
        signal.signal(number, interrupt)
    log = "unavailable"
    sandbox = None
    with contextlib.ExitStack() as stack:
        try:
            options = parse(args, result)
            sandbox = Sandbox(options, result, source, stack)
            if sandbox.action in ("up", "reset", "seed") or (options.get("yes") and sandbox.path.exists()):
                directory = sandbox.state / "e2e-logs"
                directory.mkdir(parents=True, exist_ok=True)
                environment.private_directory(directory)
                fd, log = tempfile.mkstemp(dir=directory, suffix=".log")
                os.dup2(fd, 1)
                os.dup2(fd, 2)
                os.close(fd)
            sandbox.execute()
            if cancellation:
                raise cancellation
        except (Failure, Exception) as error:
            signal.setitimer(signal.ITIMER_REAL, 0)
            # A Docker --rm helper can disappear during its own cleanup,
            # replacing the interrupt exception with an unrelated error.
            if cancellation:
                error = cancellation
            if not isinstance(error, Failure):
                traceback.print_exc()
                if isinstance(error, BlockingIOError):
                    error = Failure("busy")
                elif isinstance(error, subprocess.CalledProcessError):
                    error = Failure("readiness")
                elif isinstance(error, (OSError, ValueError, KeyError, TypeError)):
                    error = Failure("ownership")
                else:
                    error = Failure("unexpected")
            if sandbox:
                sandbox.abort(error.reason in ("timeout", "interrupted"))
            result.update(result="error", exit_code=error.code, error_code=error.reason,
                          guidance=ERRORS[error.reason][1], state="failed", base_url=None, graphql_url=None)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    if structured:
        os.write(out, (json.dumps(result) + "\n").encode())
    if not structured or result["exit_code"]:
        os.write(err, diagnostic(result, log).encode())
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
