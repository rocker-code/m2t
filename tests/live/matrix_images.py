"""Produce and authenticate single-variant Docker transfers for validation only."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
sys.path.insert(0, str(ROOT / "scripts"))
import project_images as images
import distribution

OWNED = (*distribution.RUNNERS, "opensearch3")


def require(ok):
    if not ok:
        raise ValueError("invalid candidate identity or evidence")


def unique(pairs):
    data = dict(pairs)
    require(len(pairs) == len(data))
    return data


def digest(path):
    require(path.is_file() and not path.is_symlink())
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def target(name):
    require(name in OWNED)
    role = "search" if name == "opensearch3" else "runner"
    return images.source(ROOT, {role: name})[role]


def metadata(name):
    ref, labels, _ = target(name)
    return dict(ref=ref, labels=labels, platform=images.PLATFORM)


def inspect(name):
    ref, labels, _ = target(name)
    image = images.inspect(ref)
    images.catalog.verify(image, ref, labels)
    return image["Id"]


def build(name):
    ref, _, args = target(name)
    subprocess.run(["docker", "build", "--platform", images.PLATFORM, *args],
                   check=True, stdout=sys.stderr, timeout=1800)
    inspect(name)
    print(ref)


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   stderr=subprocess.DEVNULL, text=True).strip()


def identity():
    sha = revision()
    require(sha == os.environ["MATRIX_SHA"] and re.fullmatch("[0-9a-f]{40}", sha))
    require(int(os.environ["GITHUB_RUN_ID"]) > 0 and int(os.environ["BUILD_ATTEMPT"]) > 0)
    return dict(schema=1, sha=sha, runId=int(os.environ["GITHUB_RUN_ID"]),
                event=os.environ["GITHUB_EVENT_NAME"], buildAttempt=int(os.environ["BUILD_ATTEMPT"]),
                upstream=distribution.UPSTREAM)


def export(folder):
    folder.mkdir(mode=0o700)
    catalog = dict(**identity(), variants={})
    for name in OWNED:
        path = folder / (name + ".tar")
        info = metadata(name)
        image = inspect(name)
        subprocess.run(["docker", "save", "-o", path, info["ref"]], check=True, timeout=600)
        catalog["variants"][name] = dict(**info, id=image, checksum=digest(path))
        print(name, path.stat().st_size, "bytes")
    path = folder / "catalog.json"
    path.write_text(json.dumps(catalog, sort_keys=True))
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/stdout"), "a") as out:
        print("catalog=" + digest(path), file=out)
        print("attempt=" + str(catalog["buildAttempt"]), file=out)


def validate(raw, checksum, *, expected=None):
    require(len(raw) < 32768 and hashlib.sha256(raw).hexdigest() == checksum)
    catalog = json.loads(raw, object_pairs_hook=unique)
    variants = catalog.pop("variants")
    require(catalog == (identity() if expected is None else expected) and set(variants) == set(OWNED)
            and all(type(catalog[key]) is int for key in ("schema", "runId", "buildAttempt")))
    for name, item in variants.items():
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", item["id"])
                and re.fullmatch("[0-9a-f]{64}", item["checksum"])
                and item == dict(**metadata(name), id=item["id"], checksum=item["checksum"]))
    require(len({v["id"] for v in variants.values()}) == len(OWNED))
    return variants


def load(folder, name, item):
    path = folder / (name + ".tar")
    require(digest(path) == item["checksum"])
    with tarfile.open(path, "r:") as archive:
        seen = set()
        for member in archive:
            require(not member.name.startswith("/") and ".." not in Path(member.name).parts
                    and (member.isfile() or member.isdir()) and member.name not in seen)
            seen.add(member.name)
        require(archive.getmember("manifest.json").size < 131072)
        manifest = json.load(archive.extractfile("manifest.json"), object_pairs_hook=unique)
        require(len(manifest) == 1 and manifest[0]["RepoTags"] == [item["ref"]])
        if "index.json" in seen:
            require(archive.getmember("index.json").size < 131072)
            index = json.load(archive.extractfile("index.json"), object_pairs_hook=unique)
            entry, = index["manifests"]
            annotations = entry["annotations"]
            require(annotations["org.opencontainers.image.ref.name"] == item["ref"].split(":")[1])
            if "io.containerd.image.name" in annotations:
                require(annotations["io.containerd.image.name"] == "docker.io/library/" + item["ref"])
    subprocess.run(["docker", "load", "-i", path], check=True, timeout=600)
    require(inspect(name) == item["id"])


if __name__ == "__main__":
    action, value = sys.argv[1:]
    if action == "build":
        build(value)
    elif action == "export":
        export(Path(value))
    else:
        raise SystemExit(2)
