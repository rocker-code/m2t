#!/usr/bin/env python3
"""Real installed-state reuse and crash publication in a private executor fixture."""

import fcntl
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import dependency_store as dependency  # noqa: E402
import environment  # noqa: E402
import shared_database as shared  # noqa: E402


class Interrupted(Exception):
    pass


def main():
    image = shared.resolve_image(os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:dev"))
    base = Path(tempfile.mkdtemp(prefix="m2t-installed-test-", dir="/tmp/opencode"))
    state = base / "xdg/m2t"
    root = base / "project"
    root.mkdir()
    app = root / "src"
    app.mkdir()
    old_home = os.environ.get("HOME")
    home = base / "home"
    (home / ".composer").mkdir(parents=True)
    (home / ".composer/auth.json").write_text('{"http-basic":{"fixture.invalid":{"username":"test","password":"fixture-only-sentinel-secret"}}}')
    os.environ["HOME"] = str(home)
    store = dependency.Store(state, reuse_legacy_cache=False)
    failed = True
    try:
        plugin = app / "packages/audit"
        (plugin / "src").mkdir(parents=True)
        (plugin / "bin").mkdir()
        phpunit = plugin / "bin/phpunit"
        phpunit.write_text("""#!/usr/bin/env php
<?php
// Transport fixture, not a real Magento/PHPUnit test gate.
require '/app/src/vendor/autoload.php';
if (!defined('M2T_PROJECT_AUTOLOAD_PROBE')) exit(18);
$position = array_search('--log-junit', $argv, true);
if ($position === false) exit(64);
// Prove current unit snapshot transport, not real PHPUnit/Magento assertions.
if ((require '/app/src/tests/Example.php') !== file_get_contents('/app/src/tests/expected.txt')
    || file_exists('/app/src/tests/tool-contamination')) exit(19);
file_put_contents('/app/src/tests/tool-contamination', 'isolated unit edit');
file_put_contents($argv[$position + 1], '<testsuites><testsuite tests="1"><testcase name="transport-fixture"/></testsuite></testsuites>');
echo "unit transport fixture\\n";
""")
        phpunit.chmod(0o755)
        phpcs = plugin / "bin/phpcs"
        phpcs.write_text("#!/usr/bin/env php\n<?php require getcwd() . '/vendor/autoload.php'; "
                         "if (!defined('M2T_PROJECT_AUTOLOAD_PROBE')) exit(18); "
                         "echo \"PHPCS transport fixture\\n\";\n")
        phpcs.chmod(0o755)
        (plugin / "composer.json").write_text(json.dumps({
            "name": "fixture/audit", "version": "1.0.0", "type": "composer-plugin",
            "require": {"composer-plugin-api": "^2.0"},
            "autoload": {"psr-4": {"Fixture\\Audit\\": "src/"}},
            "extra": {"class": "Fixture\\Audit\\Plugin"},
            "bin": ["bin/phpunit", "bin/phpcs"],
        }))
        (plugin / "src/Plugin.php").write_text(r"""<?php
namespace Fixture\Audit;
use Composer\Composer;
use Composer\IO\IOInterface;
use Composer\Plugin\PluginInterface;
use Composer\EventDispatcher\EventSubscriberInterface;
use Composer\Script\ScriptEvents;
class Plugin implements PluginInterface, EventSubscriberInterface {
    public function activate(Composer $composer, IOInterface $io) {}
    public function deactivate(Composer $composer, IOInterface $io) {}
    public function uninstall(Composer $composer, IOInterface $io) {}
    public static function getSubscribedEvents() { return [ScriptEvents::POST_INSTALL_CMD => 'audit']; }
    public function audit($event) {
        $vendor = $event->getComposer()->getConfig()->get('vendor-dir');
        echo "credential boundary probe: " . getenv('COMPOSER_AUTH') . PHP_EOL;
        $context = file_get_contents(getcwd() . '/context.txt');
        if ($context === 'fail') throw new \RuntimeException('controlled install failure');
        $counter = $vendor . '/.fixture-installs';
        file_put_contents($counter, (string) ((int) @file_get_contents($counter) + 1));
        file_put_contents($vendor . '/.fixture-context', $context);
    }
}
""")
        (app / "composer.json").write_text(json.dumps({
            "name": "magento/magento2ce", "version": "2.4.8-p5", "type": "project",
            "require": {"fixture/audit": "1.0.0"},
            "config": {"allow-plugins": {"fixture/audit": True}},
            "autoload": {"files": ["app/etc/NonComposerComponentRegistration.php"]},
            "repositories": [{"type": "path", "url": "packages/*"}, {"packagist.org": False}],
        }))
        (app / "app/etc").mkdir(parents=True)
        (app / "app/etc/NonComposerComponentRegistration.php").write_text(
            "<?php define('M2T_PROJECT_AUTOLOAD_PROBE', true);"
        )
        (app / "context.txt").write_text("first")
        (app / "dev/tests/integration").mkdir(parents=True)
        (app / "dev/tests/unit").mkdir(parents=True)
        (app / "dev/tests/unit/phpunit.xml.dist").write_text("<phpunit/>")
        (app / "bin").mkdir(exist_ok=True)
        (app / "bin/magento").touch()
        (app / "app/bootstrap.php").touch()
        subprocess.run([ROOT / "bin/m2t", "--worktree", root, "init", "--json"], check=True, capture_output=True)
        (app / "tests").mkdir()
        (app / "tests/Example.php").write_text("<?php // transport selection only")
        output = base / "lock-output"
        output.mkdir()
        result = subprocess.run(
            ["docker", "run", "--rm", "--network", "none",
             "--user", f"{os.getuid()}:{os.getgid()}",
             "--tmpfs", f"/build:uid={os.getuid()},gid={os.getgid()},mode=0700",
             "-e", "HOME=/build/home",
             "--mount", f"type=bind,src={root},dst=/input,readonly",
             "--mount", f"type=bind,src={output},dst=/output",
             "--entrypoint", "bash", image, "-c",
             "set -e; rsync -a /input/ /build/; cd /build/src; composer update --no-install --no-interaction --no-progress; cp composer.lock /output/composer.lock"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise RuntimeError("offline fixture lock preparation failed")
        shutil.copyfile(output / "composer.lock", app / "composer.lock")

        def select(scope, project=root):
            expected = environment.identity(project, scope, "", "src")
            environment.ensure(state, expected)
            return expected

        def prepare(expected, checkpoint=lambda stage: None):
            value = store.describe(root, "src", image, expected)
            fd = os.open(value["use_lock"], os.O_RDWR)
            try:
                fcntl.flock(fd, fcntl.LOCK_SH)
                # A competing collector must not acquire the active use lock.
                other = os.open(value["use_lock"], os.O_RDWR)
                try:
                    try:
                        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        pass
                    else:
                        raise AssertionError("collector acquired an in-use revision")
                finally:
                    os.close(other)
                return store.prepare(root, "src", image, expected, value["digest"], checkpoint)
            finally:
                os.close(fd)

        def read(volume, file):
            return shared.docker("run", "--rm", "--network", "none",
                                 "--mount", f"type=volume,src={volume},dst=/vendor,readonly",
                                 "--entrypoint", "cat", image, "/vendor/" + file)

        selected = [select(scope) for scope in ("tool", "unit", "integration", "graphql")]
        context = multiprocessing.get_context("fork")
        workers = []
        for expected in selected[:2]:
            receive, send = context.Pipe(duplex=False)
            def worker(expected=expected, send=send):
                try:
                    os.umask(0o077)  # Same private host coordinator contract as CLI prepare.
                    send.send(prepare(expected))
                except BaseException as error:
                    send.send({"error": type(error).__name__})
                    raise
                finally:
                    send.close()
            process = context.Process(target=worker)
            process.start()
            send.close()
            workers.append((process, receive))
        prepared = []
        for process, receive in workers:
            try:
                if not receive.poll(180):
                    raise RuntimeError("concurrent fixture preparation timed out")
                value = receive.recv()
                process.join(30)
                assert process.exitcode == 0 and "error" not in value
                prepared.append(value)
            finally:
                if process.is_alive():
                    process.terminate()
                    process.join(10)
                receive.close()
        assert sorted(value["cache_hit"] for value in prepared) == [False, True]
        prepared.extend(prepare(expected) for expected in selected[2:])
        assert all(value["cache_hit"] for value in prepared[2:])
        assert len({value["volume"] for value in prepared}) == 1
        original = prepared[0]["volume"]
        assert read(original, ".fixture-installs") == "1"
        assert read(original, ".fixture-context") == "first"
        command_env = dict(os.environ)
        scratch = base / "scratch"
        scratch.mkdir()
        command_env.update(XDG_STATE_HOME=str(base / "xdg"), M2T_RUNNER_IMAGE=image, TMPDIR=str(scratch))
        unit_call = 0
        for args in (
            ["exec", "--composer-dir", "src", "--", "php", "-r",
             "echo file_get_contents('vendor/.fixture-installs');"],
            ["unit", "tests/Example.php"],
            ["unit", "tests/Example.php"],
            ["exec", "--composer-dir", "src", "--", "vendor/bin/phpcs"],
            ["exec", "--composer-dir", "src", "--", "php", "-r",
             "echo file_get_contents('vendor/.fixture-context');"],
        ):
            if args[0] == "unit":
                unit_call += 1
                expected_source = "unit-current-" + str(unit_call)
                (app / "tests/Example.php").write_text("<?php return " + json.dumps(expected_source) + ";")
                (app / "tests/expected.txt").write_text(expected_source)
                source_before = (app / "tests/Example.php").read_bytes()
                mode_before = (app / "tests/Example.php").stat().st_mode
            result = subprocess.run(
                [str(ROOT / "bin/m2t"), "--worktree", str(root), *args],
                env=command_env, capture_output=True, text=True, check=False,
            )
            if result.returncode:
                raise RuntimeError("real command dependency transport fixture failed")
            if args[0] == "unit":
                assert (app / "tests/Example.php").read_bytes() == source_before
                assert (app / "tests/Example.php").stat().st_mode == mode_before
                assert not (app / "tests/tool-contamination").exists()
            assert read(original, ".fixture-installs") == "1"
            assert all(
                reference["volume"] == original
                for reference in store.worktree(selected[0])["references"].values()
            ), "a command bypassed the shared installed revision"
        assert not shared.docker("ps", "-aq", "--filter", "label=m2t.infrastructure=" + store.namespace)
        runtime_records = list((state / "environments-v2").glob("*/php-runtimes/*.json"))
        runtime_records = [p for p in runtime_records if not p.name.endswith(".invocation.json")]
        assert len(runtime_records) == 2, "tool and unit must retain separate reusable workspaces"
        for path in runtime_records:
            record = json.loads(dependency.read_private(path))
            inspected = json.loads(shared.docker("inspect", record["container_id"]))[0]
            assert inspected["State"]["Running"]
            assert inspected["HostConfig"]["NetworkMode"] == "none"
            assert all(mount["Type"] != "bind" for mount in inspected["Mounts"])
        (app / "context.txt").write_text("second")
        assert prepare(selected[0])["volume"] == original, "opaque custom input auto-refreshed unexpectedly"
        assert read(original, ".fixture-context") == "first"
        selector_link = base / "selected-src"
        selector_link.symlink_to(app, target_is_directory=True)
        associations = set((store.path / "worktrees").glob("*.json"))
        for generation, selector in enumerate((app, app / "composer.json", selector_link), 1):
            result = subprocess.run(
                [str(ROOT / "bin/m2t"), "--worktree", str(selector), "reset", "--scope", "vendor"],
                env=command_env, capture_output=True, text=True, check=False,
            )
            assert result.returncode == 0, "public nested/file/symlink vendor reset failed"
            assert store.worktree(selected[0])["generation"] == generation
            assert set((store.path / "worktrees").glob("*.json")) == associations
        # Real cold CLI preparation, not an API-preseeded hit. In particular the
        # 077 host umask must not make sanitized subdirectories unreadable to
        # the builder's different UID.
        result = subprocess.run(
            [str(ROOT / "bin/m2t"), "--worktree", str(root), "exec",
             "--composer-dir", "src", "--", "vendor/bin/phpcs"],
            env=command_env, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, "cold CLI vendor generation failed under private umask"
        refreshed = prepare(selected[0])
        assert refreshed["volume"] != original and refreshed["cache_hit"]
        assert read(refreshed["volume"], ".fixture-context") == "second"
        assert read(original, ".fixture-context") == "first", "reset overwrote an old immutable generation"
        assert read(refreshed["volume"], ".fixture-installs") == "1"
        # A missing completion marker never authorizes execution of the old
        # volume, even if its host receipt still says that publication completed.
        current_description = store.describe(root, "src", image, selected[0])
        current_record = store.cached(current_description, image)
        assert store.verify_volume(current_record)
        shared.docker("run", "--rm", "--network", "none",
                      "--mount", f"type=volume,src={refreshed['volume']},dst=/vendor",
                      "--entrypoint", "rm", image, "/vendor/" + dependency.MARKER)
        repaired = prepare(selected[0])
        assert not repaired["cache_hit"] and repaired["volume"] != refreshed["volume"]
        assert read(refreshed["volume"], ".fixture-installs") == "1"

        store.reset(selected[0])
        (app / "context.txt").write_text("fail")
        failed_description = store.describe(root, "src", image, selected[0])
        try:
            prepare(selected[0])
        except RuntimeError:
            pass
        else:
            raise AssertionError("failed install was published")
        assert not (store.path / "revisions" / (failed_description["digest"] + ".json")).exists()
        (app / "context.txt").write_text("second")
        assert not prepare(selected[0])["cache_hit"]

        # Catchable and uncatchable interruptions have the same durable boundary:
        # no host ready record exists before verified publication.
        for boundary in ("intent", "volume", "built", "inputs-checked", "marker", "published"):
            store.reset(selected[0])
            description = store.describe(root, "src", image, selected[0])

            def interrupt(stage):
                if stage == boundary:
                    raise Interrupted()
            try:
                prepare(selected[0], interrupt)
            except Interrupted:
                pass
            else:
                raise AssertionError("publication interruption boundary was not reached")
            published = store.path / "revisions" / (description["digest"] + ".json")
            assert published.exists() == (boundary == "published")
            ready = prepare(selected[0])
            assert read(ready["volume"], ".fixture-installs") == "1"

        # A tracked source change during preparation must never publish success.
        store.reset(selected[0])
        initial = store.describe(root, "src", image, selected[0])
        source = plugin / "src/Plugin.php"
        before = source.read_text()
        def change(stage):
            if stage == "built":
                source.write_text(before + "\n// changed during build\n")
        try:
            prepare(selected[0], change)
        except ValueError:
            pass
        else:
            raise AssertionError("moving tracked inputs were published")
        assert not (store.path / "revisions" / (initial["digest"] + ".json")).exists()
        source.write_text(before)
        final = prepare(selected[0])
        # No fixed credential value or auth.json was retained in vendor.
        result = subprocess.run(
            ["docker", "run", "--rm", "--network", "none",
             "--mount", f"type=volume,src={final['volume']},dst=/vendor,readonly",
             "--entrypoint", "bash", image, "-c",
             "! grep -r -l 'fixture-only-sentinel-secret' /vendor && test -z \"$(find /vendor -name auth.json -print -quit)\""],
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, "builder credentials reached the installed revision"
        print(json.dumps({"result": "PASS", "image": image, "checks": [
            "single-plugin-install-four-command-preparations", "opaque-installed-state",
            "real-exec-unit-command-routing-transport-only",
            "public-nested-file-symlink-vendor-reset-rebuilds-execution-association", "tool-no-database-start",
            "explicit-refresh-generation", "immutable-old-generation", "active-use-lock",
            "simultaneous-preparation", "six-publication-interruptions",
            "moving-input-refusal", "builder-only-credentials",
            "missing-marker-new-generation", "failed-install-never-published",
            "private-umask-cold-CLI-and-concurrent-preparation",
            "tool-and-unit-project-relative-composer-autoload",
        ]}, sort_keys=True))
        failed = False
    finally:
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home
        # Every volume must have an exact private receipt and matching labels.
        # Preserve ambiguous resources on failure rather than using a prefix sweep.
        try:
            for path in (state / "environments-v2").glob("*/php-runtimes/*.json"):
                if path.name.endswith(".invocation.json"):
                    continue
                record = json.loads(dependency.read_private(path))
                inspected = json.loads(shared.docker("inspect", record["container_id"] or record["name"]))[0]
                assert inspected["Config"]["Labels"]["m2t.ownership"] == record["token"]
                shared.docker("rm", "-f", inspected["Id"])
                inspected = json.loads(shared.docker("volume", "inspect", record["volume"]))[0]
                assert inspected["Labels"]["m2t.ownership"] == record["token"]
                shared.docker("volume", "rm", record["volume"])
            for path in (store.path / "intents").glob("*.json"):
                record = json.loads(dependency.read_private(path))
                if store.verify_volume(record):
                    shared.docker("volume", "rm", record["volume"])
            cache_record = store.path / "download-cache.json"
            if cache_record.exists():
                record = json.loads(dependency.read_private(cache_record))
                inspected = json.loads(shared.docker("volume", "inspect", record["volume"]))[0]
                assert inspected.get("Labels", {}).get("m2t.namespace") == store.namespace
                shared.docker("volume", "rm", record["volume"])
            if not failed:
                shutil.rmtree(base)
        except Exception:
            print("dependency fixture cleanup could not be verified; private state retained", file=sys.stderr)
            if not failed:
                raise


if __name__ == "__main__":
    main()
