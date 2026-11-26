#!/usr/bin/env bats
load helpers

setup() {
  common_setup
}

@test "persistent PHP generations validate private ownership exact container storage and authority before reuse" {
  python3 -B - "$M2T_SCRIPTS/lib" "$BATS_TEST_TMPDIR" <<'PY'
import copy
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import environment
import php_runtime as runtime

base = Path(sys.argv[2])
root = base / "project"
root.mkdir()
(root / "composer.json").write_text("{}")
state = base / "state/m2t"
expected = environment.identity(root, "tool", "", ".")
environment.ensure(state, expected)
image = "sha256:" + "1" * 64
containers = {}
volumes = {}
effects = []

def docker(*args):
    if args[:2] == ("ps", "-a"):
        return "\n".join(containers)
    if args[:2] == ("volume", "ls"):
        return "\n".join(volumes)
    if args[0] == "inspect":
        return json.dumps([containers[args[-1]]])
    if args[:2] == ("volume", "inspect"):
        return json.dumps([volumes[args[-1]]])
    effects.append(args)
    if args[:2] == ("volume", "create"):
        labels = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args) if arg == "--label")
        volumes[args[-1]] = {"Labels": labels}
        return args[-1]
    if args[0] == "create":
        name = args[args.index("--name") + 1]
        labels = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args) if arg == "--label")
        mounts = []
        for i, arg in enumerate(args):
            if arg != "--mount":
                continue
            fields = args[i + 1].split(",")
            values = dict(field.split("=", 1) for field in fields if "=" in field)
            assert values["type"] == "volume"  # Never host source/Git/socket.
            mounts.append({"Type": "volume", "Name": values["src"],
                           "Destination": values["dst"], "RW": "readonly" not in fields})
        containers[name] = {
            "Id": environment.digest(name), "Image": args[-3],
            "Config": {"Labels": labels}, "Mounts": mounts,
            "HostConfig": {"NetworkMode": "none"}, "State": {"Running": False},
        }
        assert "--read-only" in args and "--cap-drop" in args and "--log-driver" in args
        assert not any("COMPOSER_AUTH" in arg or "type=bind" in arg for arg in args)
        return containers[name]["Id"]
    if args[0] == "start":
        for value in containers.values():
            if value["Id"] == args[1]:
                value["State"]["Running"] = True
                return args[1]
    raise AssertionError(args)

runtime.docker = docker
def prepare():
    return runtime.prepare(state, expected, image, "fixture-immutable-vendor", ".", 1000, 1000)

first = prepare()
assert first == prepare()
assert sum(args[0] == "create" for args in effects) == 1
assert sum(args[0] == "start" for args in effects) == 1
container = containers[first["name"]]
original = copy.deepcopy(container)
storage = copy.deepcopy(volumes[first["volume"]])
effect_count = len(effects)
def refused():
    try:
        prepare()
    except ValueError:
        pass
    else:
        raise AssertionError("foreign/changed runtime was reused")
    assert len(effects) == effect_count

container["Config"]["Labels"]["m2t.ownership"] = "foreign"
refused()
containers[first["name"]] = copy.deepcopy(original)
containers[first["name"]]["Id"] = "f" * 64
refused()
containers[first["name"]] = copy.deepcopy(original)
containers[first["name"]]["Mounts"].append(
    {"Type": "bind", "Name": None, "Destination": "/source", "RW": True})
refused()
containers[first["name"]] = copy.deepcopy(original)
volumes[first["volume"]]["Labels"]["m2t.ownership"] = "foreign"
refused()
volumes[first["volume"]] = storage
del containers[first["name"]]
refused()
containers[first["name"]] = original
Path(first["path"]).unlink()
refused()  # Labels without the private intent never authorize adoption.
PY
}
