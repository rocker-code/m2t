#!/usr/bin/env python3
"""Recheck the existing issue-45 private Magento proof without editing its source.

Opt-in fixture manifest only; never discovers or targets a consumer checkout.
Historical cold/ordinary-edit records remain distinct from this warm/restart run.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import database_provision as db
import environment
import integration_operation as operation
import shared_database as shared


def main():
    manifest_path = Path(os.environ["M2T_MAGENTO_FIXTURE"]).resolve(strict=True)
    base = manifest_path.parent
    assert base.parent == Path("/tmp/opencode") and base.name.startswith("m2t-issue45-magento-")
    manifest = json.loads(manifest_path.read_text())
    assert manifest["run_id"] == "wf-20261125T031400Z-033e2c3d"
    root = Path(manifest["root"]).resolve(strict=True)
    assert root == base / "project-hygiene-fix" and root != ROOT
    image = manifest["image"]
    assert image == "sha256:8f5b4fe342836627b86e4c3f48b0f6640f7da26b00f3b6d77f4861afe296ece4"
    # Prove the reused candidate actually contains every current runner helper.
    lines = shared.docker("run", "--rm", "--network", "none", "--entrypoint", "sh", image,
                          "-c", "find /m2t/bin -maxdepth 1 -type f -exec sha256sum {} +").splitlines()
    for line in lines:
        expected_hash, path = line.split(None, 1)
        assert hashlib.sha256((ROOT / "runner/bin" / Path(path).name).read_bytes()).hexdigest() == expected_hash
    state = base / "state/m2t"
    env = dict(os.environ, XDG_STATE_HOME=str(state.parent), TMPDIR=str(base / "scratch"),
               M2T_RUNNER_IMAGE=image)
    source = root / "src/app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    historical = json.loads((base / "hygiene-development-loop.json").read_text())
    assert historical["result"] == "PASS" and historical["image"] == image
    assert historical["edited_sha256"] == source_hash
    assert len(historical["records"]) == 15 and all(row["exit"] == 0 for row in historical["records"])
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == manifest["source_revision"]
    source_status = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1"])
    selections = [
        ("phpcs", ["exec", "--composer-dir", "src", "--", "vendor/bin/phpcs", "--standard=Magento2",
                   "--extensions=php,phtml", "app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"]),
        ("grumphp-composer", ["exec", "--composer-dir", "src", "--git", "--", "vendor/bin/grumphp",
                             "run", "--tasks=composer", "--no-interaction"]),
        ("unit", ["unit", "app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"]),
        ("integration", ["test", "app/code/Rancho/ClubGraphQl/Test/Integration/GraphQl/GraphQlAuthenticationTest.php"]),
        ("graphql", ["graphql", "--adapter", "rancho", "--sandbox-id", "hygiene-fix", "--",
                     "dev/tests/api-functional/testsuite/Magento/GraphQl/Quote/Guest/CreateEmptyCartTest.php",
                     "--filter", "::testCreateEmptyCart$"]),
    ]
    rows = []

    def invoke(label, args, phase):
        registry = state / ("runs" if label in ("integration", "graphql") else "executions")
        before = set(registry.glob("*/output.log"))
        start = time.monotonic()
        result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(root), *args],
                                env=env, check=False, timeout=600, capture_output=True, text=True)
        added = set(registry.glob("*/output.log")) - before
        assert len(added) == 1, (label, "ambiguous execution receipt")
        log = added.pop()
        text = log.read_text()
        assert result.returncode == 0, (label, result.returncode, str(log))
        assert "dependencies: prepared installed revision " not in text
        assert "dependencies: reused installed revision " in text
        if label == "unit":
            assert "OK (10 tests, 120 assertions)" in text
        if label == "integration":
            assert "OK (3 tests" in text and "published after host ownership attestation" in text
        if label == "graphql":
            assert "OK (1 test, 6 assertions)" in text
            assert all(value in text for value in ("setup reused:", "DI reused:", "indexes reused:"))
            assert "baseline cold:" not in text and "setup:upgrade" not in text
        row = {"phase": phase, "command": label, "exit": result.returncode,
               "wall_seconds": round(time.monotonic() - start, 3),
               "execution": log.parent.name, "installs": 0,
               "vendor": re.findall(r"dependencies: reused installed revision ([a-f0-9]{64})", text)}
        rows.append(row)
        print(json.dumps(row, sort_keys=True), flush=True)

    for label, args in selections:
        invoke(label, args, "current-warm")
    # Only our two verified idle runtime containers. Keep every storage volume,
    # shared server and historical fixture intact. Locks cover stop/start/remove.
    for scope, job in (("integration", ""), ("graphql", "hygiene-fix")):
        expected = environment.identity(root, scope, job, "src")
        db.checked_record(state / "environments-v2" / expected["name"] / "ownership.json", expected)
        descriptors = []
        try:
            for name, mode in (("v2-admission-" + expected["worktree_id"], fcntl.LOCK_SH),
                               (expected["name"], fcntl.LOCK_EX)):
                fd = os.open(state / "locks" / (name + ".lock"), os.O_RDWR | os.O_NOFOLLOW)
                descriptors.append(fd)
                fcntl.flock(fd, mode | fcntl.LOCK_NB)
            container = operation.selected_runtime(expected, image)
            shared.docker("stop", container)
            shared.docker("start", container)
            assert operation.selected_runtime(expected, image) == container
        finally:
            for fd in reversed(descriptors):
                os.close(fd)
        label, args = next((label, args) for label, args in selections if label == scope)
        invoke(label, args, "runtime-stop-start")
        descriptors = []
        try:
            for name, mode in (("v2-admission-" + expected["worktree_id"], fcntl.LOCK_SH),
                               (expected["name"], fcntl.LOCK_EX)):
                fd = os.open(state / "locks" / (name + ".lock"), os.O_RDWR | os.O_NOFOLLOW)
                descriptors.append(fd)
                fcntl.flock(fd, mode | fcntl.LOCK_NB)
            assert operation.selected_runtime(expected, image) == container
            shared.docker("rm", "-f", container)
        finally:
            for fd in reversed(descriptors):
                os.close(fd)
        invoke(label, args, "runtime-recreated-same-volumes")
        assert operation.selected_runtime(expected, image) != container
    assert source_hash == hashlib.sha256(source.read_bytes()).hexdigest()
    assert source_status == subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1"])
    print(json.dumps({"result": "PASS", "records": rows, "image": image,
                      "source_revision": manifest["source_revision"], "source_sha256": source_hash,
                      "historical_ordinary_edit_loop_verified": True, "consumer_source_unchanged": True}), flush=True)


if __name__ == "__main__":
    main()
