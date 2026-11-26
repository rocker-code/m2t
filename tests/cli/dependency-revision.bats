#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  export PYTHONDONTWRITEBYTECODE=1
  make_worktree "$BATS_TEST_TMPDIR/wt"
}

@test "v2 dependency identity covers manifest lock directory runner options and refresh" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" <<'PY'
from pathlib import Path
import json
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
image = "sha256:" + "1" * 64
worktree = "2" * 64
def key(directory="src", runner=image, generation=0):
    return dep.revision(root, directory, runner, worktree, generation)["digest"]
first = key()
assert key(runner="sha256:" + "3" * 64) != first
assert key(generation=1) != first
assert key(generation=1) == key(generation=1)
assert key(generation=2) != key(generation=1)
manifest = root / "src/composer.json"
manifest.write_text('{"name":"fixture/changed"}')
assert key() != first
manifest.write_text("{}\n")
lock = root / "src/composer.lock"
lock.write_text('{"packages":[]}')
assert key() != first
lock.write_text("{}\n")
(root / "other").mkdir()
for name in ("composer.json", "composer.lock"):
    (root / "other" / name).write_bytes((root / "src" / name).read_bytes())
assert key("other") != first
before = list(dep.INSTALL_OPTIONS)
dep.INSTALL_OPTIONS = before + ["--prefer-dist"]
assert key() != first
dep.INSTALL_OPTIONS = before
dep.INSTALL_ENVIRONMENT = {"COMPOSER_MIRROR_PATH_REPOS": "0"}
assert key() != first
PY
}

@test "ordinary source and excluded unreadable runtime secrets do not invalidate dependencies" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
image = "sha256:" + "1" * 64
def key():
    return dep.revision(root, "src", image, "2" * 64)["digest"]
first = key()
file = root / "src/app/code/Business.php"
file.write_text("<?php function work() { return 1; }")
assert key() == first
file.write_text("<?php function work() { return 2; }")
assert key() == first
for name in dep.RUNTIME_FILES:
    path = root / "src" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("never read this runtime secret")
    path.chmod(0)
assert key() == first
(root / ".env").write_text("unread host secret")
(root / ".env").chmod(0)
assert key() == first
PY
}

@test "opaque installs are worktree scoped and explicit PHP script inputs are tracked" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" <<'PY'
from pathlib import Path
import json
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
image = "sha256:" + "1" * 64
def value(worktree="2" * 64):
    return dep.revision(root, "src", image, worktree)
assert value()["digest"] == value("3" * 64)["digest"]
manifest = root / "src/composer.json"
manifest.write_text(json.dumps({"scripts":{"post-install-cmd":"@php build.php"}}))
script = root / "src/build.php"
script.write_text("<?php // input")
first = value()
assert first["opaque"] and first["digest"] != value("3" * 64)["digest"]
script.write_text("<?php // changed explicit input")
assert first["digest"] != value()["digest"]
manifest.write_text("{}")
(root / "src/composer.lock").write_text(json.dumps({"packages":[{"type":"composer-plugin"}]}))
assert value()["opaque"]
PY
}

@test "root classmap identity tracks class declarations and inventory not method bodies" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" <<'PY'
from pathlib import Path
import json
import subprocess
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
image = "sha256:" + "1" * 64
classes = root / "src/classes"
classes.mkdir()
(root / "src/composer.json").write_text(json.dumps({"autoload":{"classmap":["classes/"]}}))
def inventory(root, image, paths):
    result = subprocess.run(["php", str(Path(dep.__file__).with_name("autoload_inventory.php")), str(root)],
                            input=json.dumps(paths), text=True, capture_output=True, check=True)
    return json.loads(result.stdout)
def key():
    return dep.revision(root, "src", image, "2" * 64, inventory=inventory)["digest"]
file = classes / "Class.php"
file.write_text("<?php namespace Fixture; class Original {function work(){return 1;}}")
first = key()
file.write_text("<?php namespace Fixture; class Original {function work(){return 2;}}")
assert key() == first
file.write_text("<?php namespace Fixture; class Renamed {function work(){return 2;}}")
assert key() != first
second = key()
(classes / "Added.php").write_text("<?php namespace Fixture; interface Added {}")
assert key() != second
PY
}

@test "v2 vendor namespace cannot adopt a legacy key or completion marker" {
  new=$(m2t_dependency_volume "$(printf '%064d' 1)")
  [[ $new == m2t-vendor-v2-* ]]
  [[ $new != "$(m2t_vendor_volume legacy)" ]]
  run m2t_dependency_volume legacy
  [ "$status" = 78 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "path package bytes inventory and resolved targets invalidate unchanged-lock revisions" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" <<'PY'
from pathlib import Path
import json
import os
import shutil
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
composer = root / "src"
(composer / "composer.json").write_text(json.dumps({"repositories":[{"type":"path","url":"../packages/*"}]}))
package = root / "packages/local"
package.mkdir(parents=True)
(package / "nested/more").mkdir(parents=True)
(package / "nested/more/payload").write_text("nested package bytes")
(package / "composer.json").write_text('{"name":"fixture/local"}')
file = package / "Code.php"
file.write_text("<?php // original")
def key():
    return dep.revision(root, "src", "sha256:" + "1" * 64, "2" * 64)["digest"]
first = key()
file.write_text("<?php // changed")
assert key() != first
first = key()
added = package / "Added.php"
added.write_text("<?php // added")
assert key() != first
added.unlink()
assert key() == first
versioned = package / "auth.json"
versioned.write_text('{"versioned-fixture":1}')
assert key() != first
first = key()
other = root.parent / "matching-manifest-worktree"
shutil.copytree(root, other)
assert dep.revision(other, "src", "sha256:" + "1" * 64, "3" * 64)["digest"] == key()
(other / "packages/local/Code.php").write_text("<?php // another worktree bytes")
assert dep.revision(other, "src", "sha256:" + "1" * 64, "3" * 64)["digest"] != key()
# Two safe targets with identical content still carry different target identity.
one = root / "targets/one"
two = root / "targets/two"
one.parent.mkdir()
one.write_text("same bytes")
two.write_text("same bytes")
link = package / "link"
link.symlink_to(one)
first = key()
link.unlink()
link.symlink_to(two)
assert key() != first
output = root / "materialized"
mode_before = (package / "nested/more").stat().st_mode
previous = os.umask(0o077)
try:
    dep.materialize_package(root, "src", package, output)
finally:
    os.umask(previous)
assert (output / "nested").stat().st_mode & 0o777 == 0o755
assert (output / "nested/more").stat().st_mode & 0o777 == 0o755
assert (package / "nested/more").stat().st_mode == mode_before
assert not (output / "link").is_symlink()
assert (output / "link").read_text() == "same bytes"
assert (output / "Code.php").read_bytes() == file.read_bytes()
assert (output / "auth.json").read_bytes() == versioned.read_bytes()
try:
    dep.materialize_package(root, "src", package, output)
except FileExistsError:
    pass
else:
    raise AssertionError("existing materialization was overwritten")
assert (output / "link").read_text() == "same bytes"
PY
}

@test "path discovery refuses escaping dangling cyclic and special inputs without materialization" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR/wt" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import json
import os
import sys
sys.path.insert(0, sys.argv[1])
import dependency_revision as dep
root = Path(sys.argv[2])
outside = Path(sys.argv[3]) / "outside"
outside.write_text("must not be read or copied")
(root / "src/composer.json").write_text(json.dumps({"repositories":[{"type":"path","url":"packages/*"}]}))
package = root / "src/packages/local"
package.mkdir(parents=True)
(package / "composer.json").write_text('{"name":"fixture/local"}')
link = package / "unsafe"
for target in (outside, root / "missing", package):
    link.symlink_to(target)
    try:
        dep.revision(root, "src", "sha256:" + "1" * 64, "2" * 64)
    except (ValueError, OSError, RuntimeError):
        pass
    else:
        raise AssertionError("unsafe link accepted")
    link.unlink()
os.mkfifo(link)
try:
    dep.revision(root, "src", "sha256:" + "1" * 64, "2" * 64)
except ValueError:
    pass
else:
    raise AssertionError("FIFO accepted")
link.unlink()
# Omitted credentials are not even opened, including excluded dangling links.
secret = root / "src/.env"
secret.symlink_to(outside)
value = dep.revision(root, "src", "sha256:" + "1" * 64, "2" * 64)
assert ".env" not in repr(value["inputs"]["path_packages"])
PY
}
