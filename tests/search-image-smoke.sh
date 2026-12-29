#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
recipe="$root/skills/m2t-integration-tests/search"
if [[ "${1:-}" == --checksum-failure ]]; then
    context=$(mktemp -d)
    trap 'rm -f "$context"/{Dockerfile,archive.sha512,opensearch.yml,build.log}; rmdir "$context"' EXIT
    cp "$recipe"/{Dockerfile,archive.sha512,opensearch.yml} "$context/"
    sed -i '1s/^./0/' "$context/archive.sha512"
    rejects() {
        local expected=$1
        if docker build --progress plain --platform linux/amd64 --target download "$context" > "$context/build.log" 2>&1; then
            echo "unexpectedly built an image; expected $expected" >&2
            exit 1
        fi
        grep -F "$expected" "$context/build.log" || { echo "missing failure: $expected" >&2; exit 1; }
    }
    rejects 'opensearch-min-3.10.0-linux-x64.tar.gz: FAILED'
    cp "$recipe/archive.sha512" "$context/"
    [[ $(grep -c '^    replace_jar ' "$recipe/Dockerfile") -eq 2 ]]
    while read -r artifact original replacement checksum; do
        sed "s/$checksum/$(printf '%064d' 0)/" "$recipe/Dockerfile" > "$context/Dockerfile"
        rejects "$artifact-$replacement.jar: FAILED"
        for mutation in "rm $artifact-$original.jar" "touch $artifact-extra.jar"; do
            sed "/^    replace_jar $artifact /i\\    $mutation; \\\\" "$recipe/Dockerfile" > "$context/Dockerfile"
            rejects "Expected only $artifact-$original.jar"
        done
    done < <(awk '$1 == "replace_jar" {print $2, $3, $4, substr($5,1,64)}' "$recipe/Dockerfile")
    exit 0
fi

image=${1:?usage: tests/search-image-smoke.sh IMAGE | --checksum-failure}
cid=
volume=
cleanup() {
    if [[ -n $cid ]]; then
        docker rm -f "$cid" >/dev/null
    fi
    if [[ -n $volume ]]; then
        docker volume rm "$volume" >/dev/null
    fi
}
trap cleanup EXIT
expected_sha=$(cut -d ' ' -f1 "$recipe/archive.sha512")
docker image inspect "$image" | python3 -c '
import json
import sys

image, = json.load(sys.stdin)
assert (image["Os"], image["Architecture"]) == ("linux", "amd64"), image["Id"]
config = image["Config"]
labels = config["Labels"]
assert config["User"] == "10001:10001"
assert labels["m2t.kind"] == "opensearch-minimum"
assert labels["org.opencontainers.image.version"] == sys.argv[2]
assert labels["m2t.opensearch.upstream.sha512"] == sys.argv[1]
assert labels["org.opencontainers.image.base.name"] == "docker.io/library/ubuntu:24.04"
assert len(image["RootFS"]["Layers"]) == 6, image["RootFS"]["Layers"]
print("Minimum image:", image["Id"])
' "$expected_sha" "$(cat "$recipe/recipe-version")"

volume=$(docker volume create)
cid=$(docker run --detach --pull=never --network none --hostname localhost --cpus 2 \
    --mount "type=volume,src=$volume,dst=/usr/share/opensearch/data" "$image")

healthy=false
for ((attempt = 0; attempt < 90; attempt++)); do
    case "$(docker inspect --format '{{.State.Status}}/{{.State.Health.Status}}' "$cid")" in
        running/healthy) healthy=true; break ;;
        running/*) sleep 2 ;;
        *) break ;;
    esac
done
if [[ $healthy != true ]]; then
    docker logs --tail 50 "$cid" >&2
    exit 1
fi

docker exec "$cid" bash -ec '
    sha256sum -c - <<EOF
97b79ec3f2c0a6313a0c2df51ce1abdf8907e6531803467b81efcaaf99b35161  modules/transport-grpc/guava-33.8.0-jre.jar
cbfc3906b19b8f55dd7cfd6dfe0aa4532e834250d7f080bd8d211a3e246b59cb  modules/transport-grpc/failureaccess-1.0.3.jar
EOF
    jars=(modules/transport-grpc/{guava,failureaccess}-*.jar)
    test "${#jars[@]}" = 2
    test "$(id -u):$(id -g)" = 10001:10001
    test -x jdk/bin/java
    test -s LICENSE.txt && test -s NOTICE.txt
    test -z "$(find plugins -mindepth 1 -print -quit)"
    test -z "$(find /usr/share/opensearch -name "opensearch-*.tar.gz" -print -quit)"
    test -w data && test -w logs
    test "$(awk "/^Uid:/ { print \$2 }" /proc/1/status)" = 10001
    test "$(readlink /proc/1/exe)" = "$PWD/jdk/bin/java"
    echo "VM:"
    jdk/bin/jcmd 1 VM.flags
    echo "JIT:"
    jdk/bin/jcmd 1 Compiler.queue
    jdk/bin/jcmd 1 Compiler.codecache
' | python3 -c '
import sys

output = sys.stdin.read()
print(output, end="")
for option in ("-XX:InitialHeapSize=134217728", "-XX:MaxHeapSize=134217728",
               "-XX:ActiveProcessorCount=2", "-XX:+UseG1GC", "C1 compile queue:",
               "C2 compile queue:", "Compilation: enabled"):
    assert option in output, option
'

docker exec "$cid" curl -fsS 'http://localhost:9200/_nodes/jvm,os,settings,plugins?flat_settings=true' \
    | python3 -c '
import json
import sys

node, = json.load(sys.stdin)["nodes"].values()
assert node["version"] == "3.10.0", node["version"]
assert node["plugins"] == [], node["plugins"]
assert any(module["name"] == "transport-grpc" for module in node["modules"])
assert node["os"]["allocated_processors"] == 2, node["os"]
assert node["settings"]["node.processors"] == "2", node["settings"].get("node.processors")
assert node["jvm"]["mem"]["heap_init_in_bytes"] == 128 * 1024**2
assert node["jvm"]["mem"]["heap_max_in_bytes"] == 128 * 1024**2
for prefix in ("-Xms", "-Xmx"):
    assert [arg for arg in node["jvm"]["input_arguments"] if arg.startswith(prefix)] == [prefix + "128m"]
print("OpenSearch", node["version"], "ready; equal 128 MiB heap and two effective CPUs")
'
test "$(docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}' "$cid")" = '2000000000 0'
docker stop --time 30 "$cid" >/dev/null
test "$(docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}} {{.RestartCount}}' "$cid")" = '143 false 0'
stop_log=$(docker logs --tail 30 "$cid" 2>&1)
grep -Eq '\[o\.o\.n\.Node *\].*closed' <<< "$stop_log"
echo "Minimum image smoke passed (graceful SIGTERM)"
