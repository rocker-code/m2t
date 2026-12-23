"""Use the selected revision's installed CLI with the candidate's synthetic HTTP fixture."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(sys.argv[1]) / "tests/live"))
from project_initialization import clean, install, snapshot

# Both revisions must see identical test code, XML and HTTP application.
sys.path.insert(0, "tests/live")
from project_graphql import functional


def main():
    package, base, state, env, store = install()
    root = base / "fixture"
    functional(root, "src")
    cli = [package.cli, "--worktree", root]
    git = ["git", "-C", root, "-c", "core.hooksPath=/dev/null"]
    dump = root / "db/dump.sql"
    data = dump.read_bytes()
    dump.unlink()

    def invoke(*args, expected=0):
        start = time.monotonic()
        result = subprocess.run([*cli, *args], cwd=base, env=env, capture_output=True, timeout=420)
        print(args[0], result.returncode, round(time.monotonic() - start, 3), flush=True)
        assert result.returncode == expected, result.stderr[-500:]
        return result

    init = json.loads(invoke("init", "--json").stdout)
    assert init["capabilities"]["graphql"]["missing"] == ["db/dump.sql"]
    subprocess.run([*git, "add", "."], check=True)
    assert b"missing_input" in invoke("graphql", "EndpointTest.php", expected=78).stderr
    dump.write_bytes(data)
    assert b"must be tracked" in invoke("graphql", "EndpointTest.php", expected=78).stderr
    subprocess.run([*git, "add", "db/dump.sql"], check=True)
    subprocess.run([*git, "-c", "user.name=fixture", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "reviewed"], check=True)
    before = snapshot(root)
    try:
        for phase in ("cold", "warm"):
            timing, report = base / f"{phase}.tsv", base / f"{phase}.xml"
            invoke("graphql", "--sandbox-id", "one", "--junit", report, "--timings", timing, "EndpointTest.php")
            case, = ET.parse(report).findall(".//testcase")
            assert not list(case) and before == snapshot(root)
            assert ("source_dump\t" in timing.read_text()) == (phase == "cold")
            print(phase, timing.read_text(), flush=True)
    finally:
        invoke("down", "--scope", "graphql", "--sandbox-id", "one", "--yes")
        clean(state, store)
        package.doCleanups()
        shutil.rmtree(base)


if __name__ == "__main__":
    main()
