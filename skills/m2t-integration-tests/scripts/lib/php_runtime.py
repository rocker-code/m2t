"""Owned service-free PHP runtimes. Callers hold admission and workspace locks.

Runtime generations are immutable configurations, not disposable invocations.
The private intent precedes Docker creation; neither names nor labels alone
authorize adoption. No host source, Git, credentials or socket is mounted here.
"""

import argparse
import json
import os
from pathlib import Path
import secrets
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from database_provision import atomic_json, read_private
from environment import checked_record, digest, identity, private_directory
from shared_database import docker


def inspect(kind, name):
    # Enumeration failure is never permission to create/adopt.
    if kind == "container":
        names = docker("ps", "-a", "--format", "{{.Names}}").splitlines()
        command = ("inspect", "--type", kind, name)
    else:
        names = docker("volume", "ls", "--format", "{{.Name}}").splitlines()
        command = ("volume", "inspect", name)
    if name not in names:
        return None
    return json.loads(docker(*command))[0]


def prepare(state, expected, image, vendor, directory, uid, gid):
    if expected["identity"]["scope"] not in ("tool", "unit"):
        raise ValueError("invalid lightweight scope")
    if not image.startswith("sha256:") or len(image) != 71:
        raise ValueError("immutable PHP image required")
    base = state / "environments-v2" / expected["name"]
    private_directory(base)
    checked_record(base / "ownership.json", expected)
    if (base / "lifecycle-deletion.json").exists() or (base / "lifecycle-deletion.json").is_symlink():
        raise ValueError("PHP environment deletion pending; finish teardown before reuse")
    generations = base / "php-runtimes"
    private_directory(generations)
    config = {
        "version": 2, "environment": expected["digest"], "image": image,
        "vendor": vendor, "directory": directory, "uid": uid, "gid": gid,
        "protocol": 3,
    }
    key = digest(config)
    target = "/project" if expected["identity"]["scope"] == "tool" else "/app"
    mount_directory = "src" if expected["identity"]["scope"] == "unit" else directory
    vendor_target = target + ("/" + mount_directory.removeprefix("./").rstrip("/") if mount_directory not in ("", ".") else "") + "/vendor"
    path = generations / (key + ".json")
    name = expected["name"] + "-php-" + key[:16]
    volume = name + "-workspace"
    container = inspect("container", name)
    storage = inspect("volume", volume)
    if path.exists() or path.is_symlink():
        record = json.loads(read_private(path))
        if record["config"] != config or record["name"] != name or record["volume"] != volume:
            raise ValueError("runtime configuration mismatch")
    else:
        if container is not None or storage is not None:
            raise ValueError("unreceipted PHP resource")
        record = {
            "config": config, "name": name, "volume": volume,
            "token": secrets.token_hex(32), "container_id": None,
        }
        atomic_json(path, record)
    labels = {
        "m2t.kind": "php-runtime-v2", "m2t.environment": expected["digest"],
        "m2t.worktree": expected["identity"]["worktree"],
        "m2t.runtime": key, "m2t.ownership": record["token"],
    }
    if storage is not None and storage.get("Labels") != labels:
        raise ValueError("workspace ownership mismatch")
    if container is not None:
        actual_labels = container["Config"].get("Labels", {})
        if any(actual_labels.get(k) != v for k, v in labels.items()):
            raise ValueError("PHP container ownership mismatch")
        if container["Image"] != image or container["HostConfig"]["NetworkMode"] != "none":
            raise ValueError("PHP container configuration mismatch")
        if record["container_id"] not in (None, container["Id"]):
            raise ValueError("PHP container identity replaced")
        # No ambient privileged/source mounts can be added to a claimed runtime.
        mounts = {item["Destination"]: (item.get("Name"), item["RW"]) for item in container["Mounts"]
                  if item["Type"] != "tmpfs"}
        wanted_mounts = {target: (volume, True)}
        if vendor:
            wanted_mounts[vendor_target] = (vendor, False)
        if mounts != wanted_mounts:
            raise ValueError("PHP runtime authority mismatch")
    flags = [value for k, v in labels.items() for value in ("--label", k + "=" + v)]
    if storage is None:
        if record["container_id"] is not None:
            raise ValueError("recorded workspace lost; preserve runtime for diagnosis")
        docker("volume", "create", *flags, volume)
        storage = inspect("volume", volume)
        if storage is None or storage.get("Labels") != labels:
            raise ValueError("workspace creation unverified")
    if container is None:
        if record["container_id"] is not None:
            # Do not silently recreate a lost recorded generation or its scratch.
            raise ValueError("recorded PHP runtime lost; explicit cleanup required")
        mounts = ["--mount", f"type=volume,src={volume},dst={target}"]
        if vendor:
            mounts += ["--mount", f"type=volume,src={vendor},dst={vendor_target},readonly"]
        docker(
            "create", "--name", name, "--network", "none", "--log-driver", "none",
            "--read-only", "--cap-drop", "ALL", "--cap-add", "KILL",
            "--security-opt", "no-new-privileges", "--restart", "unless-stopped",
            "--user", "65534:65534" if uid == 0 else "0:0", "--tmpfs", "/tmp:rw,mode=1777",
            "--tmpfs", "/home/exec:rw,mode=1777",
            "--tmpfs", "/m2t/invocations:rw,mode=1777",
            "--tmpfs", f"/m2t/etc:rw,uid={uid},gid={gid},mode=0700",
            *flags, *mounts, image, "sleep", "infinity",
        )
        container = inspect("container", name)
        if container is None:
            raise ValueError("PHP runtime creation unavailable")
        # Re-enter verification before any command can consume a created object.
        return prepare(state, expected, image, vendor, directory, uid, gid)
    record["container_id"] = container["Id"]
    atomic_json(path, record)
    if not container["State"]["Running"]:
        docker("start", container["Id"])
    return {
        "container": container["Id"], "name": name, "volume": volume,
        "path": str(path), "environment": expected["digest"],
        "invocation": str(generations / (key + ".invocation.json")),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--vendor", default="")
    parser.add_argument("--uid", required=True, type=int)
    parser.add_argument("--gid", required=True, type=int)
    args = parser.parse_args()
    try:
        result = prepare(
            Path(args.state), identity(args.root, args.scope, "", args.directory),
            args.image, args.vendor, args.directory, args.uid, args.gid,
        )
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        print("m2t: error: PHP runtime ownership/configuration unavailable; preserve resources and inspect private receipts",
              file=sys.stderr)
        return 78
    return 0


if __name__ == "__main__":
    sys.exit(main())
