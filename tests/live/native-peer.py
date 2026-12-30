"""Compare a surviving GraphQL sandbox before and after a peer lifecycle action.

Run twice with the same arguments, redirecting stdout to private files for
comparison. Requires a disposable daemon with one generation of this token.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def output(*command):
    return subprocess.check_output(command, stdin=subprocess.DEVNULL, text=True, timeout=90).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("token")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    services = {}
    labels = {"m2t.worktree": str(root), "m2t.scope": "graphql", "m2t.sandbox-id": args.token}
    filters = [part for key, value in labels.items() for part in ("--filter", f"label={key}={value}")]
    containers = output("docker", "ps", "-q", "--no-trunc", *filters).splitlines()
    for container in containers:
        info, = json.loads(output("docker", "inspect", container))
        current = info["Config"]["Labels"]
        service = current["com.docker.compose.service"]
        if service in services or not labels.items() <= current.items() or info["Id"] != container:
            raise ValueError("ambiguous GraphQL owner")
        if service == "runner":
            mounts = {m["Destination"]: m for m in info["Mounts"]}
            if (mounts["/src"]["RW"] or mounts["/src"]["Source"] != str(root)
                    or mounts["/app/src/vendor"]["RW"]):
                raise ValueError("unexpected source or dependency mount")
            for target in ("/app", "/app/src/generated", "/app/src/var", "/m2t/state"):
                mount = mounts[target]
                if not mount["RW"] or not mount["Name"].startswith(current["m2t.instance"] + "_"):
                    raise ValueError("unexpected writable volume")
        services[service] = dict(id=container, image=info["Image"], started=info["State"]["StartedAt"],
                                 environment=current["m2t.environment"],
                                 volumes={m["Destination"]: m["Name"] for m in info["Mounts"] if m["Type"] == "volume"})
    if not {"runner", "amqp", "search", "valkey"} <= services.keys() or len(
            {s["environment"] for s in services.values()}) != 1:
        raise ValueError("missing or inconsistent peer services")
    runner = services["runner"]["id"]
    # The public SQL client intentionally marks the baseline dirty. Read through
    # the selected runner's tenant account without changing baseline markers.
    database = output("docker", "exec", runner, "php", "-r", """
        $db = new PDO("mysql:host=".getenv("M2T_DB_HOST").";dbname=".getenv("M2T_DB_NAME"),
            getenv("M2T_DB_USER"), getenv("M2T_DB_PASSWORD"));
        echo implode(" ", $db->query("SELECT DATABASE(), COUNT(*) FROM catalog_product_entity")->fetch(PDO::FETCH_NUM));
    """)
    if int(database.split()[-1]) <= 0:
        raise ValueError("peer catalog is empty")
    indexes = json.loads(output("docker", "exec", services["search"]["id"], "curl", "-fsS",
                                "http://localhost:9200/_cat/indices?format=json&h=index,uuid,docs.count"))
    if not any("product" in row["index"] and int(row["docs.count"]) > 0 for row in indexes):
        raise ValueError("peer product index missing")
    files = output("docker", "exec", runner, "sha256sum", "/app/src/composer.lock",
                   "/app/src/vendor/composer/installed.json", "/app/src/app/etc/config.php",
                   "/app/src/generated/code/Psr/Log/LoggerInterface/Proxy.php",
                   "/m2t/state/baseline.attestation")
    print(json.dumps(dict(services=services, sql=database, indexes=sorted(indexes, key=lambda row: row["index"]),
                          php=output("docker", "exec", runner, "php", "-r", "echo PHP_VERSION;"),
                          files=hashlib.sha256(files.encode()).hexdigest()), sort_keys=True))


if __name__ == "__main__":
    main()
