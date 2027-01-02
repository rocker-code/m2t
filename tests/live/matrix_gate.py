"""Reconcile latest scheduled checks against immutable, run-bound evidence."""
import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile

from matrix_cell import FIXTURE, ROWS, RUNS, SUITES, guest_runtime
from matrix_images import identity, require, unique, validate
from release_artifacts import REPO, read, timestamp

CELLS = {f"Magento {line} — {label} Tests": (line, suite)
         for line in ROWS for suite, (label, *_) in SUITES.items()}


def carried_success(previous, job):
    # Partial retries can copy untouched checks into the new attempt with
    # new check IDs, but the actual execution predates the copied record.
    return (previous is not None and job["status"] == previous["status"] == "completed"
            and job["conclusion"] == previous["conclusion"] == "success"
            and job.get("runner_id") is not None and job["runner_id"] == previous["runner_id"]
            and job["started_at"] == previous["started_at"]
            and job["completed_at"] == previous["completed_at"]
            and timestamp(job["completed_at"]) < timestamp(job["created_at"]))


def inventory(run, attempt, sha, *, fetch=None):
    require(1 <= attempt <= 50)
    latest = {}
    for number in range(1, attempt + 1):
        page = (fetch or read)(f"actions/runs/{run}/attempts/{number}/jobs?per_page=100")
        jobs = page["jobs"]
        require(jobs and len(jobs) == page["total_count"] <= 100)
        seen = set()
        for job in jobs:
            name = job["name"]
            require(job["run_id"] == run and job["head_sha"] == sha and job["run_attempt"] == number)
            if name in CELLS or name == "test":
                require(name not in seen)
                seen.add(name)
                if not carried_success(latest.get(name), job):
                    latest[name] = job
    return latest


def artifact(items, name, filename, job, *, fetch=None, now=None):
    item, = [a for a in items if a["name"] == name]
    origin = item["workflow_run"]
    require(origin["id"] == job["run_id"] and origin["head_sha"] == job["head_sha"]
            and item["expired"] is False and timestamp(item["expires_at"]) > (time.time() if now is None else now)
            and timestamp(job["started_at"]) <= timestamp(item["created_at"]) <= timestamp(job["completed_at"])
            and type(item["id"]) is int and item["id"] > 0 and 0 < item["size_in_bytes"] <= 65536)
    with (fetch or read)(f"actions/artifacts/{item['id']}/zip", binary=True,
                         accept="application/vnd.github+json") as response:
        data = response.read(65537)
    require(len(data) == item["size_in_bytes"] and item["digest"] == "sha256:" + hashlib.sha256(data).hexdigest())
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        member, = archive.infolist()
        require(member.filename == filename and 0 < member.file_size < 32768)
        return archive.read(member)


def check(record, line, suite, job, catalog, binding):
    patch, profile, runner, phpunit = ROWS[line]
    keys = {"schema", "sha", "fixture", "runId", "attempt", "buildAttempt", "catalog", "line",
            "magento", "suite", "status", "executed", "assertions", "timestamp", "runtime", "runUrl"}
    require(record.keys() == keys)
    for key in ("schema", "runId", "attempt", "buildAttempt", "executed", "assertions"):
        require(type(record[key]) is int and record[key] >= 0)
    require(binding.items() <= record.items() and record["fixture"] == FIXTURE
            and record["attempt"] == job["run_attempt"] >= binding["buildAttempt"] > 0
            and record["runUrl"] == RUNS + str(job["run_id"])
            and record["line"] == line and record["suite"] == suite
            and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", record["timestamp"])
            and timestamp(job["started_at"]) <= timestamp(record["timestamp"]) <= timestamp(job["completed_at"]))
    status, runtime = record["status"], record["runtime"]
    require(status in ("passed", "failed", "error")
            and job["conclusion"] == ("success" if status == "passed" else "failure"))
    counts = record["executed"], record["assertions"]
    if status == "error":
        require(counts == (0, 0))
        if runtime is None:
            require(record["magento"] is None)
            return status
    elif status == "passed":
        require(counts == SUITES[suite][2:])
    else:
        require(counts[0] == SUITES[suite][2] and counts[0] <= counts[1] <= SUITES[suite][3])
    fields = {"profile", "php", "composer", "phpunit", "images", "services"}
    if suite == "functional":
        fields.add("functional")
        guest = runtime.get("functional")
        require(isinstance(guest, dict) and guest == guest_runtime(line, guest.get("imageId")))
    require(record["magento"] == patch and runtime["profile"] == profile and runtime["phpunit"] == phpunit
            and runtime.keys() == fields)
    versions = {"php": "8." + runner[-1], "composer": "2.10"}
    services = {}
    if suite not in ("unit", "static"):
        services.update(db="12.3" if profile == "m249" else "11.8", search="3", amqp="4.3")
    if suite in ("graphql", "rest", "soap", "functional"):
        services["cache"] = "9" if profile == "m249" else "8.1"
    require(runtime["services"].keys() == services.keys())
    for key, prefix in (versions | services).items():
        value = (runtime if key in versions else runtime["services"])[key]
        require(re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}", value) and value.startswith(prefix + "."))
    ids = runtime["images"]
    require(ids.keys() == services.keys() | {"runner"} and ids["runner"] == catalog[runner]["id"]
            and all(re.fullmatch("sha256:[a-f0-9]{64}", value) for value in ids.values()))
    if services:
        require(ids["search"] == catalog["opensearch3"]["id"])
    return status


def evidence(job, items, line, suite, catalog, binding, **options):
    if not job:
        return "unavailable", None
    if job["conclusion"] == "cancelled":
        return "cancelled", None
    if job["status"] in ("queued", "in_progress", "waiting", "pending"):
        return "running", None
    if job["status"] != "completed" or not catalog or job["conclusion"] not in ("success", "failure"):
        return "unavailable", None
    try:
        name = f"magento-v1-{job['run_id']}-{job['run_attempt']}-{line}-{suite}"
        raw = artifact(items, name, "result.json", job, **options)
        record = json.loads(raw, object_pairs_hook=unique)
        return check(record, line, suite, job, catalog, binding), record
    except Exception:
        return "unavailable", None


def results(context, attempt, *, checksum=None, fetch=None, now=None):
    """Use only the authoritative producer. The gate also pins its build and digest."""
    run, sha = context["runId"], context["sha"]
    jobs = inventory(run, attempt, sha, fetch=fetch)
    page = (fetch or read)(f"actions/runs/{run}/artifacts?per_page=100")
    items = page["artifacts"]
    require(len(items) == page["total_count"] <= 100)
    producer = jobs.get("test", {})
    build = producer.get("run_attempt")
    binding = dict(schema=1, sha=sha, runId=run, buildAttempt=build)
    catalog = None
    if (producer.get("status") == "completed" and producer["conclusion"] == "success"
            and context.get("buildAttempt", build) == build):
        try:
            raw = artifact(items, f"matrix-{run}-{build}-catalog", "catalog.json", producer,
                           fetch=fetch, now=now)
            binding["catalog"] = hashlib.sha256(raw).hexdigest() if checksum is None else checksum
            catalog = validate(raw, binding["catalog"], expected=dict(context, buildAttempt=build))
        except Exception:
            pass
    return {name: evidence(jobs.get(name), items, *cell, catalog, binding, fetch=fetch, now=now)
            for name, cell in CELLS.items()}


def reconcile():
    context = identity()
    run, sha = context["runId"], context["sha"]
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    meta = read(f"actions/runs/{run}")
    require(meta["repository"]["full_name"] == meta["head_repository"]["full_name"] == REPO
            and meta["path"] == ".github/workflows/runner-image.yml" and meta["id"] == run
            and meta["event"] == context["event"] and meta["head_sha"] == sha and meta["run_attempt"] == attempt)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        require(meta["event"] == "push" and meta["head_branch"] == "main")
    return {name: status for name, (status, _) in results(context, attempt, checksum=os.environ["CATALOG"]).items()}


if __name__ == "__main__":
    try:
        results = reconcile()
    except Exception:
        results = dict.fromkeys(CELLS, "unavailable")
    summary = "\n".join(f"- {name}: {state}" for name, state in results.items())
    print(summary)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(summary, file=out)
    sys.exit(0 if set(results.values()) == {"passed"} else 1)
