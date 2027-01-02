"""REST teardown uses the same locked selection after normal exit and CLI loss."""
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/m2t-integration-tests/scripts/lib"))
import database_sql
import environment
import environment_lifecycle as life
import lifecycle_cli
import image_catalog


class RestLifecycle(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = self.root / "state"
        (self.state / "locks").mkdir(parents=True)
        self.runtime = {"images": {role: {"id": "sha256:" + letter * 64}
                                  for role, letter in (("runner", "a"), ("db", "b"))}}
        self.containers = {}
        self.signals = []
        self.on_stop = None
        self.enterContext(patch.object(life, "docker", self.docker))
        self.enterContext(patch.object(life, "legacy_resources", side_effect=AssertionError("legacy scan")))
        self.enterContext(patch.object(environment, "registry", side_effect=AssertionError("peer scan")))
        # Keep real host records, locks, inventory, revalidation, removal and archival.
        self.enterContext(patch.object(life.shared_database, "existing",
                                       return_value={"observed_state": {"Status": "running"}}))
        self.enterContext(patch.object(life.db, "Admin"))
        self.enterContext(patch.object(life.db, "infrastructure_lock", side_effect=lambda *_: nullcontext()))
        self.enterContext(patch.object(database_sql, "assert_sessions_quiet"))
        for action in ("intent", "preflight", "remove_locked"):
            self.enterContext(patch.object(life.database_lifecycle, action))

    def job(self, index, services=("runner", "http"), suite="rest"):
        if suite == "functional":
            self.runtime["images"]["browser"] = dict(ref=image_catalog.BROWSER, id=image_catalog.BROWSER_CONFIG)
        token = f"{suite}-{index:032x}"
        execution = f"{suite}-20270101T000000Z-{index:08x}"
        directory = self.state / "executions" / execution
        directory.mkdir(parents=True, mode=0o700)
        identity = dict(environment.selection(self.root)["identity"], scope="graphql", job=token,
                        generation=environment.digest(self.runtime), inputs="4"*64,
                        engine=self.runtime["images"]["db"]["id"])
        owner = environment.record_for(identity)
        path = environment.ensure(self.state, owner)
        for lock in ("v2-admission-" + owner["worktree_id"], owner["name"]):
            (self.state / "locks" / (lock + ".lock")).touch(mode=0o600)
        (directory / "job").touch(mode=0o600)
        (directory / "job").write_text(token)
        binding = dict(environment=dict(owner, path=str(path)), runtime=self.runtime)
        if suite == "functional":
            binding.update(execution=execution, channels=owner["name"] + "_channels")
        life.db.atomic_json(directory / f"{suite}-owner.json", binding)
        life.db.atomic_json(path / "database.json", {"environment": owner})
        life.db.atomic_json(path / "database-deletion.json", {})
        ids = []
        for number, service in enumerate(services):
            cid = f"{index*10+number:064x}"
            ids.append(cid)
            labels = {"m2t.scope": "graphql", "m2t.sandbox-id": token, "m2t.worktree": str(self.root),
                      "m2t.instance": owner["name"], "m2t.environment": owner["digest"],
                      "com.docker.compose.project": owner["name"], "com.docker.compose.service": service}
            env = ["M2T_DB_NAME=" + owner["database"], "M2T_DB_USER=" + owner["account"],
                   "M2T_DB_HOST=m2t-database"]
            self.containers[cid] = dict(
                Id=cid, Name=f"/{owner['name']}-{service}-1", State=dict(Running=True, Status="running"),
                Image=self.runtime["images"]["runner"]["id"], Config=dict(Env=env, Labels=labels),
                Mounts=[dict(Destination="/src", Type="bind", RW=False, Source=str(self.root)),
                        dict(Destination="/app", Name=owner["name"] + "_app"),
                        dict(Destination="/app/src/vendor", RW=False),
                        dict(Destination="/m2t/state", Type="volume", RW=True, Name=owner["name"] + "_state")])
            if suite == "functional" and service in ("runner", "browser"):
                container = self.containers[cid]
                dest = "/m2t/channels"
                if service == "browser":
                    dest = "/etc/chromium/policies/managed"
                    container.update(Image=image_catalog.BROWSER_CONFIG, Mounts=[], HostConfig=dict(
                        NetworkMode="none", ReadonlyRootfs=True, CapDrop=["ALL"], PidsLimit=256,
                        NanoCpus=2_000_000_000, Memory=1536*1024**2, ShmSize=512*1024**2,
                        SecurityOpt=["no-new-privileges:true"]))
                    container["Config"].update(User="10001:10001", Entrypoint=["sleep"], Cmd=["infinity"], Env=[])
                container["Mounts"].append(dict(Destination=dest, Name=owner["name"] + "_channels",
                                                RW=True, Type="volume"))
        return SimpleNamespace(state=self.state, worktree=str(self.root), job=token, execution=execution,
                               scope="graphql", plan_file=None, preview=False, lock_fds=None,
                               path=path, directory=directory, ids=ids)

    def docker(self, *args):
        action, last = args[0], args[-1]
        if action == "ps":
            if "label=m2t.kind=database-sql-client" in args or last.startswith("name="):
                return ""
            key, value = last.removeprefix("label=").split("=", 1)
            self.assertIn(key, ("m2t.environment", "com.docker.compose.project"))
            return "\n".join(cid for cid, c in self.containers.items() if c["Config"]["Labels"][key] == value)
        if action in ("volume", "network"):
            self.assertIn("--filter", args)
            return ""
        if action == "inspect":
            return json.dumps([self.containers[last]])
        if action == "stop":
            self.assertEqual(args[1:3], ("--time", "10"))
            self.signals.append(last)
            self.containers[last]["State"].update(Running=False, Status="exited")
            if self.on_stop:
                callback, self.on_stop = self.on_stop, None
                callback()
            return ""
        self.assertEqual(action, "rm")
        self.assertFalse(self.containers.pop(last)["State"]["Running"])
        return ""

    def test_functional_channels_and_immutable_browser_before_signals(self):
        peer = self.job(1)
        job = self.job(2, ("runner", "http", "browser"), "functional")
        browser = self.containers[job.ids[-1]]
        snapshot = life.resource("container", browser, "browser")
        life.db.atomic_json(job.directory / "resources.json", [snapshot])
        for source, update in (
                (browser["HostConfig"], dict(NetworkMode="bridge")),
                (browser["Config"], dict(Env=["M2T_DB_NAME=wrong"])),
                (browser["Mounts"][0], dict(Name="peer_channels")),
                (browser["Config"]["Labels"], {"m2t.sandbox-id": peer.job}),
                (browser, dict(Created="replacement")),
                (self.containers[job.ids[0]]["Mounts"][-1], dict(Name="peer_channels"))):
            with patch.dict(source, update), self.assertRaises(ValueError):
                lifecycle_cli.dispose_api(job, "functional")
            self.assertFalse(self.signals)
        lifecycle_cli.dispose_api(job, "functional")
        self.assertCountEqual(self.signals, job.ids)
        self.assertEqual(set(peer.ids), self.containers.keys())

    def test_functional_interrupted_partial_start_retries_under_job_lock(self):
        job = self.job(1, ("runner",), "functional")
        self.on_stop = lambda: (_ for _ in ()).throw(InterruptedError())
        with self.assertRaises(InterruptedError):
            lifecycle_cli.dispose_api(job, "functional")
        self.assertFalse((job.directory / "disposed").exists())
        lifecycle_cli.dispose_api(job, "functional")
        self.assertEqual(self.signals, job.ids)
        self.assertEqual((job.directory / "disposed").read_text().strip(), job.job)

    def test_soap_disposal_rejects_mixed_identity_and_keeps_rest_peer(self):
        soap, rest = self.job(1, suite="soap"), self.job(2)
        with self.assertRaises(ValueError):
            lifecycle_cli.dispose_api(soap, "rest")
        original = soap.execution
        soap.execution = rest.execution
        with self.assertRaises(ValueError):
            lifecycle_cli.dispose_api(soap, "soap")
        self.assertFalse(self.signals)
        soap.execution = original
        lifecycle_cli.dispose_api(soap, "soap")
        self.assertCountEqual(self.signals, soap.ids)
        self.assertTrue(rest.path.exists())

    def test_overlapping_disposal_during_nonempty_inventory(self):
        first, second, peer = self.job(1), self.job(2), self.job(3)
        before = {cid: deepcopy(self.containers[cid]) for cid in peer.ids}

        def overlap():
            with self.assertRaises(BlockingIOError):
                lifecycle_cli.dispose_api(first)
            lifecycle_cli.dispose_api(second)
            self.assertFalse(second.path.exists())
            self.assertTrue(first.path.exists())

        self.on_stop = overlap
        lifecycle_cli.dispose_api(first)
        self.assertCountEqual(self.signals, first.ids + second.ids)
        self.assertEqual(self.containers, before)
        self.assertTrue(peer.path.exists())
        for job in (first, second):
            self.assertFalse(job.path.exists())
            self.assertEqual((job.directory / "disposed").read_text().strip(), job.job)

    def test_conflicting_http_or_runner_prevents_all_signals(self):
        job = self.job(1)
        for cid in job.ids:
            original = deepcopy(self.containers[cid])
            for change in (lambda c: c.update(Id="f"*64), lambda c: c.update(Image="sha256:"+"f"*64),
                           lambda c: c["Config"]["Labels"].update({"m2t.sandbox-id": "peer"}),
                           lambda c: c["Mounts"][0].update(RW=True), lambda c: c["Config"].update(Env=[])):
                self.containers[cid] = deepcopy(original)
                change(self.containers[cid])
                with self.assertRaises(ValueError):
                    lifecycle_cli.dispose_api(job)
                self.assertEqual(self.signals, [])
                self.assertFalse((job.directory / "disposed").exists())
            self.containers[cid] = original

    def test_private_binding_and_database_provenance_required_before_stop(self):
        job = self.job(1)
        binding = job.directory / "rest-owner.json"
        original = json.loads(binding.read_bytes())
        changed = deepcopy(original)
        changed["runtime"]["images"]["runner"]["id"] = "sha256:" + "f"*64
        life.db.atomic_json(binding, changed)
        with self.assertRaises(ValueError):
            lifecycle_cli.dispose_api(job)
        life.db.atomic_json(binding, original)
        (job.path / "database.json").unlink()
        with self.assertRaises(ValueError):
            lifecycle_cli.dispose_api(job)
        self.assertEqual(self.signals, [])
        self.assertTrue(job.path.exists())
        self.assertFalse((job.directory / "disposed").exists())

    def test_failed_quiescence_never_removes_a_live_job(self):
        job = self.job(1)
        self.on_stop = lambda: self.containers[job.ids[0]]["State"].update(Running=True, Status="running")
        with self.assertRaises(BlockingIOError):
            lifecycle_cli.dispose_api(job)
        self.assertCountEqual(self.containers, job.ids)
        self.assertTrue(job.path.exists())
        self.assertFalse((job.directory / "disposed").exists())

    def test_partial_start_and_replacement_after_stop(self):
        job = self.job(1, ("runner",))
        cid, = job.ids
        self.on_stop = lambda: self.containers[cid].update(Id="f"*64)
        with self.assertRaises(ValueError):
            lifecycle_cli.dispose_api(job)
        self.assertEqual(self.signals, [cid])
        self.assertTrue(job.path.exists())
        self.assertFalse((job.directory / "disposed").exists())
        self.containers[cid].update(Id=cid)
        lifecycle_cli.dispose_api(job)
        self.assertEqual(self.signals, [cid])
        self.assertFalse(self.containers)
