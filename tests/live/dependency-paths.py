#!/usr/bin/env python3
"""Real offline Composer path-package materialization in disposable source only."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import dependency_revision as dependency  # noqa: E402
import shared_database as shared  # noqa: E402


def main():
    image = shared.resolve_image(os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:dev"))
    with tempfile.TemporaryDirectory(prefix="m2t-path-test-", dir="/tmp/opencode") as temporary:
        base = Path(temporary)
        root = base / "project"
        root.mkdir()
        output = base / "output"
        output.mkdir()
        manifest = {
            "name": "fixture/project", "require": {"fixture/local": "*"},
            "minimum-stability": "dev",
            "repositories": [
                {"type": "path", "url": "packages/*", "options": {"symlink": True}},
                {"packagist.org": False},
            ],
        }
        (root / "composer.json").write_text(json.dumps(manifest))
        package = root / "packages/local"
        (package / "src").mkdir(parents=True)
        (package / "composer.json").write_text(json.dumps({
            "name": "fixture/local", "version": "1.0.0",
            "autoload": {"psr-4": {"Fixture\\Local\\": "src/"}},
        }))
        source = package / "src/Example.php"
        source.write_text("<?php namespace Fixture\\Local; class Example {static function value(){return 1;}}")
        # Real path links are validated before the isolated copy. Composer itself
        # may choose a symlink; final vendor is always self-contained.
        script = r"""
set -euo pipefail
rsync -a /input/ /build/
cd /build
COMPOSER_MIRROR_PATH_REPOS=1 composer install --no-interaction --no-progress
while IFS= read -r -d '' file; do
  target=$(realpath -e -- "$file")
  [[ $target == /build/* ]] || exit 70
done < <(find -L vendor -print0)
mkdir -p /output/vendor
rsync -aL vendor/ /output/vendor/
cp composer.lock /output/composer.lock
"""

        def build():
            result = subprocess.run(
                ["docker", "run", "--rm", "--network", "none",
                 "--user", f"{os.getuid()}:{os.getgid()}",
                 "--tmpfs", f"/build:uid={os.getuid()},gid={os.getgid()},mode=0700",
                 "-e", "HOME=/build/home", "--mount", f"type=bind,src={root},dst=/input,readonly",
                 "--mount", f"type=bind,src={output},dst=/output",
                 "--entrypoint", "bash", image, "-c", script],
                capture_output=True, text=True, check=False,
            )
            if result.returncode:
                raise RuntimeError("offline path-package fixture build failed")

        def observed():
            result = subprocess.run(
                ["docker", "run", "--rm", "--network", "none",
                 "--mount", f"type=bind,src={output},dst=/check,readonly",
                 "--entrypoint", "php", image, "-r",
                 "require '/check/vendor/autoload.php'; echo Fixture\\Local\\Example::value();"],
                capture_output=True, text=True, check=False,
            )
            if result.returncode:
                raise RuntimeError("materialized vendor could not execute independently")
            return result.stdout

        build()
        assert observed() == "1"
        shutil.copyfile(output / "composer.lock", root / "composer.lock")
        first = dependency.revision(root, ".", image, "1" * 64)["digest"]
        lock = (root / "composer.lock").read_bytes()
        source.write_text("<?php namespace Fixture\\Local; class Example {static function value(){return 2;}}")
        second = dependency.revision(root, ".", image, "1" * 64)["digest"]
        assert second != first
        shutil.rmtree(output / "vendor")
        build()
        assert observed() == "2"
        assert (root / "composer.lock").read_bytes() == lock
        assert not any(path.is_symlink() for path in (output / "vendor").rglob("*"))
        print(json.dumps({"result": "PASS", "image": image, "checks": [
            "real-offline-path-install", "self-contained-materialized-vendor",
            "unchanged-lock-package-edit", "updated-code-observed", "no-host-vendor",
        ]}, sort_keys=True))


if __name__ == "__main__":
    main()
