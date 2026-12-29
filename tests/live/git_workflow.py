#!/usr/bin/env python3
"""Exercise Git against temporary checkouts and the tests/fixtures/git-ssh image.

Set M2T_RUNNER_IMAGE to a local runner build and M2T_TEST_SSH_IMAGE to the
fixture server image. GrumPHP is resolved and installed in the containers.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "skills/m2t-integration-tests/scripts/m2t"


class GitWorkflowTest(unittest.TestCase):
    def setUp(self):
        scratch = Path("/tmp/opencode")
        temporary = tempfile.TemporaryDirectory(prefix="m2t-git-", dir=scratch if scratch.is_dir() else None)
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.main = self.base / "primary"
        self.linked = self.base / "linked checkout"
        self.env = {**os.environ, "HOME": str(self.base / "home"),
                    "XDG_STATE_HOME": str(self.base / "state"), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": "/dev/null"}
        host_bin = self.base / "bin"
        host_bin.mkdir()
        host_php = host_bin / "php"
        self.host_php_called = self.base / "host-php-called"
        host_php.write_text('#!/bin/sh\ntouch "$(dirname "$0")/../host-php-called"\nexit 99\n')
        host_php.chmod(0o755)
        self.env["PATH"] = f"{host_bin}:{self.env['PATH']}"
        self.composer = Path(self.env["HOME"]) / ".composer"
        self.composer.mkdir(parents=True)
        self.run_ok("git", "init", "-q", self.main)
        self.git(self.main, "config", "user.name", "M2T Fixture")
        self.git(self.main, "config", "user.email", "fixture@example.invalid")
        self.git(self.main, "commit", "-qm", "initial", "--allow-empty")
        self.git(self.main, "worktree", "add", "-qb", "linked", self.linked)

    def tearDown(self):
        self.assertFalse(self.host_php_called.exists(), "the workflow invoked PHP on the host")

    def run_process(self, *argv):
        return subprocess.run(argv, env=self.env, text=True, capture_output=True, timeout=180)

    def run_ok(self, *argv):
        result = self.run_process(*argv)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def git(self, directory, *argv):
        return self.run_ok("git", "-C", directory, *argv)

    def m2t(self, directory, *argv):
        return self.run_ok(CLI, "--worktree", directory, "git", *argv)

    def dependency_cleanup(self):
        catalogs = self.base / "state/m2t/dependencies-v2"
        for catalog in catalogs.glob("*/ownership.json"):
            namespace = json.loads(catalog.read_text())["namespace"]
            for volume in self.run_ok("docker", "volume", "ls", "-q",
                                      "--filter", f"label=m2t.namespace={namespace}").splitlines():
                self.run_ok("docker", "volume", "rm", volume)

    def empty_composer_project(self, directory):
        self.addCleanup(self.dependency_cleanup)
        (directory / "composer.json").write_text(json.dumps({
            "name": "fixture/m2t-git", "repositories": [{"packagist.org": False}],
            "scripts": {"pre-install-cmd": "@php verify-composer.php"},
        }))
        (directory / "verify-composer.php").write_text("""<?php
            $home = getenv('COMPOSER_HOME');
            if ($home !== '/m2t/composer' || !is_file("$home/config.json")
                || getenv('COMPOSER_AUTH') !== false
                || @file_put_contents("$home/forbidden", 'bad') !== false
                || file_exists('/m2t/ssh')) {
                exit(21);
            }
        """)
        self.run_ok("docker", "run", "--rm", "--network", "none", "-u", f"{os.getuid()}:{os.getgid()}",
                    "-e", "COMPOSER_HOME=/tmp", "--mount", f"type=bind,src={directory},dst=/project",
                    "-w", "/project", self.env["M2T_RUNNER_IMAGE"], "composer", "update",
                    "--no-scripts", "--no-install", "--no-interaction")

    def test_local_git_uses_linked_index_and_preserves_native_output(self):
        nested = self.linked / "nested"
        nested.mkdir()
        name = "file $(echo no); *.txt"
        (nested / name).write_text("staged content\n")
        self.assertEqual(self.m2t(nested, "status", "--porcelain"),
                         self.git(nested, "status", "--porcelain"))
        self.assertEqual(self.m2t(nested, "diff"), self.git(nested, "diff"))
        self.m2t(nested, "add", "--", name)
        self.assertEqual(self.git(self.linked, "diff", "--cached", "--name-only"),
                         f"nested/{name}\n")
        self.assertEqual(self.git(self.main, "diff", "--cached", "--name-only"), "")
        actual = self.run_process(CLI, "--worktree", nested, "git", "diff",
                                  "--cached", "--exit-code")
        expected = self.run_process("git", "-C", nested, "diff", "--cached", "--exit-code")
        self.assertEqual((actual.returncode, actual.stdout, actual.stderr),
                         (1, expected.stdout, expected.stderr))

    def test_local_git_has_no_network_or_ssh_mounts(self):
        self.git(self.main, "config", "alias.probe",
                 '!test "$(ls /sys/class/net)" = lo && ! grep -E "(/\\.ssh|/m2t/ssh)" /proc/self/mountinfo')
        self.m2t(self.main, "probe")

    def test_composer_home_is_complete_and_read_only(self):
        (self.composer / "config.json").write_text('{"fixture":"present"}')
        (self.composer / "keys.fixture").write_text("synthetic")
        self.git(self.main, "config", "alias.probe", '''!set -e
          grep -q present "$COMPOSER_HOME/config.json"
          test "$(cat "$COMPOSER_HOME/keys.fixture")" = synthetic
          ! touch "$COMPOSER_HOME/forbidden"
          mkdir -p "$COMPOSER_CACHE_DIR"
          touch "$COMPOSER_CACHE_DIR/writable"
        ''')
        self.m2t(self.main, "probe")
        alternate = self.composer.rename(self.base / "alternate home")
        result = self.run_process(CLI, "--worktree", self.main, "git", "probe")
        self.assertEqual(result.returncode, 78)
        self.assertIn("git.composer_home", result.stderr)
        config = self.main / ".m2t/config.json"
        config.parent.mkdir()
        config.write_text(f'{{"version": 1, "git": {{"composer_home": "{alternate}"}}}}')
        self.m2t(self.main, "probe")
        self.assertFalse((alternate / "forbidden").exists())
        self.assertEqual(sorted(p.name for p in alternate.iterdir()), ["config.json", "keys.fixture"])

    def test_composer_vendor_cold_warm_and_global_settings(self):
        self.empty_composer_project(self.main)
        alternate = self.composer.rename(self.base / "private composer")
        alternate.chmod(0o700)
        global_config = alternate / "config.json"
        global_config.write_text('{"config":{"sort-packages":true}}')
        global_config.chmod(0o600)
        config = self.main / ".m2t/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"version": 1, "git": {"composer_home": str(alternate)}}))
        hook = self.main / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\nexec php -r 'require \"vendor/autoload.php\";'\n")
        hook.chmod(0o755)

        def commit(message):
            return self.run_process(CLI, "--worktree", self.main, "git", "commit", "--allow-empty", "-m", message)

        for message, expected in (("cold", "prepared"), ("warm", "reused"), ("changed", "prepared")):
            if message == "changed":
                global_config.write_text('{"config":{"sort-packages":false}}')
            result = commit(message)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"dependencies: {expected}", result.stderr)
            self.assertFalse((self.main / "vendor").exists())
        self.assertFalse((alternate / "forbidden").exists())
        exec_result = self.run_process(CLI, "--worktree", self.main, "exec", "--", "php", "-v")
        self.assertNotEqual(exec_result.returncode, 0)
        self.assertNotIn("reused installed revision", exec_result.stderr)
        (self.main / "composer.lock").unlink()
        missing = commit("missing lock")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("selected Composer lock is missing", missing.stderr)

    def test_existing_grumphp_hook_and_custom_location(self):
        self.addCleanup(self.dependency_cleanup)
        (self.linked / "composer.json").write_text(json.dumps({
            "name": "fixture/m2t-grumphp", "require": {"phpro/grumphp": "^2.0"},
            "config": {"allow-plugins": {"phpro/grumphp": False}},
        }))
        (self.linked / "grumphp.yml").write_text("grumphp:\n    tasks:\n        jsonlint: ~\n")
        self.run_ok("docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}",
                    "-e", "COMPOSER_HOME=/tmp", "--mount", f"type=bind,src={self.linked},dst=/project",
                    "-w", "/project", self.env["M2T_RUNNER_IMAGE"], "composer", "update", "--no-install",
                    "--no-plugins", "--no-interaction", "--no-progress", "--no-audit")
        gitdir = Path(self.git(self.linked, "rev-parse", "--absolute-git-dir").strip())
        custom = self.linked / "custom hooks"
        custom.mkdir()
        hook = custom / "pre-commit"
        hook.write_text("""#!/bin/bash
set -euo pipefail
printf 'grumphp fixture hook\\n' >&2
git -c diff.mnemonicprefix=false -c diff.noprefix=false --no-pager diff --raw -r -p -m -M --full-index --no-color --staged |
    vendor/bin/grumphp git:pre-commit
""")
        hook.chmod(0o755)
        self.git(self.linked, "config", "core.hooksPath", str(custom))
        original_config = (self.main / ".git/config").read_bytes()
        primary_head = self.git(self.main, "rev-parse", "HEAD")
        default_index = (gitdir / "index").read_bytes()
        alternate_index = gitdir / "alternate index"
        alternate_index.write_bytes(default_index)
        self.env["GIT_INDEX_FILE"] = str(alternate_index)
        payload = self.linked / "payload.json"
        payload.write_text('{"ok":true}\n')
        self.m2t(self.linked, "add", "--", "payload.json")
        accepted = self.run_process(CLI, "--worktree", self.linked, "git", "commit", "-m", "accepted")
        self.assertEqual(accepted.returncode, 0, accepted.stderr + accepted.stdout)
        self.assertEqual(accepted.stderr.count("grumphp fixture hook"), 1)
        accepted_head = self.git(self.linked, "rev-parse", "HEAD")
        self.assertEqual(self.git(self.linked, "show", "HEAD:payload.json"), '{"ok":true}\n')
        self.assertEqual(self.git(self.main, "rev-parse", "HEAD"), primary_head)
        self.assertEqual((gitdir / "index").read_bytes(), default_index)
        payload.write_text('{broken\n')
        self.m2t(self.linked, "add", "--", "payload.json")
        rejected = self.run_process(CLI, "--worktree", self.linked, "git", "commit", "-m", "rejected")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("jsonlint", rejected.stdout + rejected.stderr)
        self.assertEqual(rejected.stderr.count("grumphp fixture hook"), 1)
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD"), accepted_head)
        self.assertEqual((self.main / ".git/config").read_bytes(), original_config)
        self.env.pop("GIT_INDEX_FILE")
        external = custom.rename(self.base / "outside hooks")
        self.git(self.linked, "config", "core.hooksPath", str(external))
        inaccessible = self.run_process(CLI, "--worktree", self.linked, "git", "commit", "--allow-empty", "-m", "blocked")
        self.assertEqual(inaccessible.returncode, 78)
        self.assertIn("core.hooksPath", inaccessible.stderr)
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD"), accepted_head)

    def ssh_remote(self):
        ssh = Path(self.env["HOME"]) / ".ssh"
        ssh.mkdir(mode=0o700)
        server_files = self.base / "server"
        server_files.mkdir(mode=0o700)
        defaults = ssh / "id_rsa"
        alternate = ssh / "id_ed25519"
        for key, kind in ((defaults, "rsa"), (alternate, "ed25519")):
            self.run_ok("ssh-keygen", "-q", "-t", kind, "-N", "", "-f", key)
        authorized = server_files / "authorized_keys"
        authorized.write_bytes(defaults.with_suffix(".pub").read_bytes() + alternate.with_suffix(".pub").read_bytes())
        authorized.chmod(0o644)
        container = self.run_ok(
            "docker", "run", "-d", "--network", "bridge",
            "--mount", f"type=bind,src={authorized},dst=/fixture.pub,readonly",
            self.env["M2T_TEST_SSH_IMAGE"], "bash", "-ec",
            "umask 077; cp /fixture.pub authorized_keys; ssh-keygen -q -t ed25519 -N '' -f host_key; "
            "git init --bare -q remote.git; exec /usr/sbin/sshd -D -e -f /dev/null -p 2222 "
            "-h /home/m2t/host_key -o AuthorizedKeysFile=/home/m2t/authorized_keys "
            "-o PidFile=/home/m2t/sshd.pid -o PermitRootLogin=no -o AuthenticationMethods=publickey "
            "-o PasswordAuthentication=no -o KbdInteractiveAuthentication=no",
        ).strip()
        self.addCleanup(self.run_ok, "docker", "rm", "-f", container)
        host = self.run_ok("docker", "inspect", "--format",
                           "{{.NetworkSettings.Networks.bridge.IPAddress}}", container).strip()
        known_hosts = ssh / "known_hosts"
        self.run_ok("docker", "exec", container, "bash", "-ec",
                    "for i in {1..50}; do ssh-keyscan -T 1 -p 2222 -t ed25519 127.0.0.1 && exit 0; "
                    "sleep .1; done; exit 1")
        public = self.run_ok("docker", "exec", container, "cat", "host_key.pub")
        known_hosts.write_text(f"[{host}]:2222 {public}")
        self.git(self.linked, "remote", "add", "origin", f"ssh://m2t@{host}:2222/home/m2t/remote.git")
        self.run_ok("docker", "exec", container, "test", "-d", "remote.git")
        return container, defaults, alternate, known_hosts

    def test_ssh_push_and_complete_workflow(self):
        container, defaults, alternate, known_hosts = self.ssh_remote()
        self.empty_composer_project(self.linked)
        (self.composer / "config.json").write_text("{}")
        git_common = self.main / ".git"
        commit = git_common / "hooks/pre-commit"
        commit.write_text("#!/bin/sh\nexec php -r 'require \"vendor/autoload.php\";'\n")
        push = git_common / "hooks/pre-push"
        push.write_text("""#!/bin/sh
set -e
test -r /m2t/ssh/identity
test -r /m2t/ssh/known_hosts
if touch /m2t/ssh/identity 2>/dev/null || touch /m2t/ssh/known_hosts 2>/dev/null; then
  exit 19
fi
exec php -r 'require "vendor/autoload.php"; if (file_exists("reject")) { fwrite(STDERR, "fixture rejected push\\n"); exit(23); }'
""")
        for hook in (commit, push):
            hook.chmod(0o755)
        git_config = git_common / "config"
        (self.composer / "auth.json").write_text("{}")
        protected = [self.composer, known_hosts.parent, defaults, alternate, known_hosts,
                     self.composer / "config.json", self.composer / "auth.json", commit, push, git_config]

        def snapshot():
            return {p: (sorted(p.iterdir()) if p.is_dir() else p.read_bytes(),
                        p.stat().st_mode, p.stat().st_mtime_ns) for p in protected}

        before = snapshot()
        payload = self.linked / "deliverable.txt"
        payload.write_text("version one\n")
        self.assertIn("deliverable.txt", self.m2t(self.linked, "status", "--porcelain"))
        self.m2t(self.linked, "add", "--", "deliverable.txt")
        self.m2t(self.linked, "commit", "-m", "version one")
        self.m2t(self.linked, "push", "origin", "HEAD:refs/heads/delivery")

        def remote_ref():
            return self.run_ok("docker", "exec", container, "git", "--git-dir=/home/m2t/remote.git",
                               "rev-parse", "refs/heads/delivery")

        initial = remote_ref()
        self.assertEqual(initial, self.git(self.linked, "rev-parse", "HEAD"))
        payload.write_text("version two\n")
        self.m2t(self.linked, "commit", "-am", "version two")
        reject = self.linked / "reject"
        reject.touch()

        def publish():
            return self.run_process(CLI, "--worktree", self.linked, "git", "push", "origin",
                                    "HEAD:refs/heads/delivery")

        rejected = publish()
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("fixture rejected push", rejected.stderr)
        self.assertEqual(remote_ref(), initial)
        reject.unlink()
        self.assertEqual(snapshot(), before)

        config = self.linked / ".m2t/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"version": 1, "git": {"ssh_identity": "~/.ssh/missing"}}))
        self.assertIn("git.ssh_identity", publish().stderr)
        config.write_text(json.dumps({"version": 1, "git": {"ssh_identity": "~/.ssh/id_ed25519",
                                                           "ssh_known_hosts": "~/.ssh/missing_hosts"}}))
        self.assertIn("git.ssh_known_hosts", publish().stderr)
        config.write_text(json.dumps({"version": 1, "git": {"ssh_identity": "~/.ssh/id_ed25519",
                                                           "ssh_known_hosts": "~/.ssh/untrusted"}}))
        (known_hosts.parent / "untrusted").touch()
        before = snapshot()
        unverified = publish()
        self.assertNotEqual(unverified.returncode, 0)
        self.assertIn("Host key verification failed", unverified.stderr)
        self.assertEqual(remote_ref(), initial)
        self.assertEqual(snapshot(), before)

        config.write_text(json.dumps({"version": 1, "git": {"ssh_identity": "~/.ssh/id_ed25519"}}))
        defaults.unlink()
        self.m2t(self.linked, "push", "origin", "HEAD:refs/heads/delivery")
        self.assertEqual(remote_ref(), self.git(self.linked, "rev-parse", "HEAD"))
        self.assertNotEqual(remote_ref(), initial)
        self.git(self.linked, "config", "alias.probe",
                 '!test "$(ls /sys/class/net)" = lo && test ! -e /m2t/ssh')
        self.m2t(self.linked, "probe")
        result = self.run_process(CLI, "--worktree", self.linked, "git", "push",
                                  "https://example.invalid/remote.git", "HEAD:refs/heads/delivery")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("transport 'https' not allowed", result.stderr)


if __name__ == "__main__":
    unittest.main()
