import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest


PROJECT = (Path(__file__).resolve().parents[2] /
           "skills/m2t-integration-tests/scripts/lib/project.py")


class GitSettingsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.project = self.home / "checkout"
        self.config = self.project / ".m2t/config.json"
        self.config.parent.mkdir(parents=True)
        self.env = {**os.environ, "HOME": str(self.home)}

    def call(self, action, *args):
        return subprocess.run([sys.executable, "-IB", PROJECT, action, self.project, *args],
                              env=self.env, text=True, capture_output=True)

    def write(self, **git):
        self.config.write_text(json.dumps({"version": 1, "git": git}) + "\n")

    def test_legacy_and_custom_mount_settings(self):
        default = self.home / ".composer"
        default.mkdir()
        for version in (None, {"version": 1}):
            if version:
                self.config.write_text(json.dumps(version))
            result = self.call("git", "status")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [str(default), ""])
        alternate = self.home / "composer alternate"
        alternate.mkdir()
        ssh = self.home / ".ssh"
        ssh.mkdir()
        for name in ("id_ed25519", "known_hosts"):
            (ssh / name).touch()
        self.write(composer_home="~/composer alternate", composer_dir="src",
                   ssh_identity="~/.ssh/id_ed25519")
        result = self.call("git", "push")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [str(alternate), "src", str(ssh / "id_ed25519"), str(ssh / "known_hosts")])

    def test_invalid_git_inputs(self):
        alias = self.home / "alias"
        alias.symlink_to(self.config.parent, target_is_directory=True)
        for settings in (
            {"unexpected": "x"}, {"composer_home": 42}, {"composer_home": "relative"},
            {"composer_home": "~/missing"}, {"composer_home": str(self.home)},
            {"composer_home": str(self.project)}, {"composer_home": str(alias)},
            {"composer_home": str(self.config)}, {"composer_dir": "../elsewhere"},
        ):
            with self.subTest(settings=settings):
                self.write(**settings)
                result = self.call("git", "status")
                self.assertEqual(result.returncode, 78, result.stderr)
                self.assertIn("git", result.stderr)

    def test_init_and_suite_selection_preserve_unavailable_host_mounts(self):
        self.write(composer_home="~/not-mounted", ssh_identity="~/.ssh/not-mounted")
        before = self.config.read_bytes()
        for name in ("composer.json", "app/bootstrap.php", "bin/magento"):
            marker = self.project / "src" / name
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()
        (self.project / "src/composer.json").write_text('{"name":"magento/magento2ce","version":"2.4.8-p5"}')
        docker = self.home / "docker"
        shutil.copyfile(Path(__file__).parents[1] / "cli/init-docker.py", docker)
        docker.chmod(0o755)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        template = self.config.parent / "templates/env.php.template"
        template.parent.mkdir()
        template.write_text("<?php return ['key' => '0123456789abcdef0123456789abcdef'];\n")
        for action, args in (("init", ("--json",)), ("roots", ())):
            result = self.call(action, *args)
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            self.assertEqual(self.config.read_bytes(), before)
        self.assertFalse((self.home / "not-mounted").exists())


if __name__ == "__main__":
    unittest.main()
