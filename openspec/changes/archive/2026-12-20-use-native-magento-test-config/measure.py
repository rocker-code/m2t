"""Run from the candidate repository: python3 -B <this file> BASELINE [CANDIDATE]."""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, "tests/live")
from project_graphql import functional
from project_initialization import snapshot


def sample(base, repo, native, full):
    root = base / "checkout"
    functional(root, "src")
    suites = root / "src/dev/tests"
    (suites / "api-functional/custom.xml").unlink(missing_ok=True)
    dump = root / "db/dump.sql"
    sql = dump.read_bytes()
    dump.unlink()
    if not full:
        for folder in ("integration", "api-functional"):
            shutil.rmtree(suites / folder)
    marker = base / "docker.called"
    stub = base / "docker"
    stub.write_text('#!/bin/sh\ntouch "$HOME/docker.called"\nexit 99\n')
    stub.chmod(0o755)
    (base / ".composer").mkdir()
    (base / ".composer/auth.json").write_text("{}")
    env = dict(os.environ, HOME=str(base), PATH=f"{base}:{os.environ['PATH']}",
               XDG_STATE_HOME=str(base / "state"), GIT_CONFIG_NOSYSTEM="1")
    results = {}

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", *args],
                                       cwd=root, env=env)

    def cli(label, *args, error=None, admitted=False):
        marker.unlink(missing_ok=True)
        t = perf_counter()
        p = subprocess.run([repo / "bin/m2t", *args], cwd=root, env=env, capture_output=True)
        results[label] = (perf_counter() - t) * 1000
        assert marker.exists() == admitted, (label, p.returncode, p.stderr[-300:])
        if error:
            assert p.returncode == 78 and error in p.stderr, label
        elif not admitted:
            assert p.returncode == 0, label
            return json.loads(p.stdout)

    def select(label, suite, checkout=root, custom=False):
        t = perf_counter()
        output = subprocess.check_output(
            ["python3", "-IB", repo / "skills/m2t-integration-tests/scripts/lib/project.py",
             "select", checkout, suite, ""], env=env, text=True)
        results[label] = (perf_counter() - t) * 1000
        fields = output.rstrip("\n").split("\t")
        assert fields[:2] == [str(checkout), "src"]
        assert fields[2] == ("local.xml" if custom else xml)
        assert fields[3:7] == [xml, "etc/" + install, graphql, "config/" + install]
        assert fields[7:9] == ["db/dump.sql", ".m2t/templates/env.php.template"]
        if suite == "graphql":
            sources = ["src/dev/tests/api-functional/" + name for name in fields[5:7]]
            t = perf_counter()
            for path in [".m2t/config.json", *fields[7:9], *sources]:
                git("--literal-pathspecs", "ls-files", "--error-unmatch", "--", path)
            results[label + "-git"] = (perf_counter() - t) * 1000

    xml = "phpunit.xml.dist" if native else "phpunit-m2t.xml.dist"
    install = "install-config-mysql.php.dist" if native else "install-config-m2t-mysql.php.dist"
    graphql = "phpunit_graphql.xml.dist" if native else "phpunit-m2t-graphql.xml.dist"
    git("add", ".")
    before, index = snapshot(root), git("ls-files", "--stage")
    cli("blocked", "unit", "BatchPassTest.php", error=b"project_not_initialized")
    assert before == snapshot(root) and index == git("ls-files", "--stage")
    init = cli("init", "init", "--json")
    select("first", "unit")
    results["combined"] = results["init"] + results["first"]
    created = set(snapshot(root)) - set(before)
    assert created == set(map(Path, init["created"]))
    expected_count = 2 if native else (7 if full else 3)
    assert len(created) == expected_count
    assert index == git("ls-files", "--stage")
    (suites / "unit" / xml).write_text('<phpunit bootstrap="edited.php"/>')
    before = snapshot(root)
    assert not cli("repeat-init", "init", "--json")["created"]
    assert before == snapshot(root)
    git("add", ".")
    assert created <= set(map(Path, git("ls-files").decode().splitlines()))
    git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "reviewed")
    peer = base / "peer"
    git("worktree", "add", "-q", "--detach", peer)
    select("peer", "unit", peer)
    config = peer / ".m2t/config.json"
    settings = json.loads(config.read_text())
    settings["unit"]["phpunit"] = "local.xml"
    (peer / "src/dev/tests/unit/local.xml").write_text("<phpunit/>")
    config.write_text(json.dumps(settings))
    select("peer-edit", "unit", peer, custom=True)
    select("warm", "unit")
    if full:
        assert init["capabilities"]["graphql"]["missing"] == ["db/dump.sql"]
        select("integration", "integration")
        select("integration-warm", "integration")
        cli("unit-admission", "unit", "BatchPassTest.php", admitted=True)
        cli("test-admission", "test", "BatchPassTest.php", admitted=True)
        cli("missing", "graphql", "EndpointTest.php", error=b"missing_input")
        dump.write_bytes(sql)
        cli("untracked", "graphql", "EndpointTest.php", error=b"must be tracked")
        git("add", "db/dump.sql")
        select("graphql", "graphql")
        select("graphql-warm", "graphql")
        cli("graphql-admission", "graphql", "EndpointTest.php", admitted=True)
    return results


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    for full in (False, True):
        samples = [{} for _ in sys.argv[1:]]
        for i in range(6):
            for j in (range(len(samples)) if i % 2 == 0 else reversed(range(len(samples)))):
                with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
                    values = sample(Path(tmp), Path(sys.argv[j + 1]).resolve(), j == 1, full)
                    for name, value in values.items():
                        samples[j].setdefault(name, []).append(value)
        print("full" if full else "unit only", "median [min, max] ms")
        for name in samples[0]:
            print(name, *[f"{median(s[name]):.2f} [{min(s[name]):.2f}, {max(s[name]):.2f}]" for s in samples])
