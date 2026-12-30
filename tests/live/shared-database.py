#!/usr/bin/env python3
"""Focused owned-fixture test: first/warm start, compatibility and host-port boundary.

Creates its own private state namespace. Cleanup removes only this fixture's
individually verified resources, never an installed executor's infrastructure.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import shared_database as shared  # noqa: E402


def main():
    state = Path(tempfile.mkdtemp(prefix="m2t-shared-db-test-", dir=os.getenv("TMPDIR", "/tmp/opencode")))
    compose = SCRIPTS / "compose/shared-database.yaml"
    request = os.environ.get("M2T_DB_IMAGE", "mariadb:11.4")
    image = shared.resolve_image(request)
    record = shared.expected_record(state, shared.docker("info", "--format", "{{.ID}}"), image)
    failed = False
    try:
        first = shared.prepare(state, compose, request, 180)
        second = shared.prepare(state, compose, request, 180)
        assert first["container"] == second["container"], "warm invocation replaced the service"
        inspect = json.loads(shared.docker("inspect", first["container"]))[0]
        assert not inspect["HostConfig"]["PortBindings"], "database published a host port"
        assert inspect["HostConfig"]["RestartPolicy"]["Name"] == "unless-stopped"
        assert inspect["State"]["Health"]["Status"] == "healthy"
        assert any(
            mount["Type"] == "volume" and mount["Destination"] == "/var/lib/mysql"
            and mount["Name"] == first["name"] + "-data" for mount in inspect["Mounts"]
        )
        network = json.loads(shared.docker("network", "inspect", first["name"] + "-network"))[0]
        assert network["Internal"] is True
        alternate = shared.resolve_image("m2t-test:dev")
        assert alternate != image, "fixture requires an alternate cached image"
        try:
            shared.prepare(state, compose, "m2t-test:dev", 180)
        except ValueError:
            pass
        else:
            raise AssertionError("incompatible image was not refused")
        third = shared.prepare(state, compose, request, 180)
        assert third["container"] == first["container"], "incompatible request mutated service"
        assert (Path(third["path"]) / "root-password").stat().st_mode & 0o777 == 0o600
        print(json.dumps({
            "result": "PASS", "image": image,
            "checks": ["first-start", "warm-reuse", "incompatible-image-refusal",
                       "no-host-port", "internal-network", "durable-volume", "restart-policy"],
        }, sort_keys=True))
    except BaseException:
        failed = True
        raise
    finally:
        try:
            # Failure to verify preserves resources for diagnosis, not blind cleanup.
            found = shared.verify_resources(record)
            for identifier in found["container"]:
                shared.docker("rm", "-f", identifier)
            for identifier in found["network"]:
                shared.docker("network", "rm", identifier)
            for identifier in found["volume"]:
                shared.docker("volume", "rm", identifier)
            if not failed:
                private = state / "shared-infrastructure-v2" / record["name"]
                for name in ("ownership.json", "root-password"):
                    (private / name).unlink()
                private.rmdir()
                (private.parent / ".lock").unlink()
                private.parent.rmdir()
                state.rmdir()
        except Exception:
            print("fixture cleanup could not be verified; private test state retained", file=sys.stderr)
            if not failed:
                raise


if __name__ == "__main__":
    main()
