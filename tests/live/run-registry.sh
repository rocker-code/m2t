#!/usr/bin/env bash
# Authorized local test fixture only; never use a valuable/dirty checkout.
# Requires Docker, Python 3 (signal-safe CLI launch), and an already built image.
set -euo pipefail
image=${1:?usage: tests/live/run-registry.sh <candidate-image> <clean-Magento-worktree>}
source_tree=$(realpath -e -- "${2:?clean Magento worktree}")
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cli=$root/skills/m2t-integration-tests/scripts/m2t
out=${M2T_LIVE_EVIDENCE_DIR:-$(mktemp -d /tmp/opencode/m2t-registry.XXXXXX)}
mkdir -p "$out"; chmod 700 "$out"
[[ -z $(git --no-optional-locks -C "$source_tree" status --porcelain --untracked-files=all) ]] || { echo 'live source must be clean' >&2; exit 1; }
export XDG_STATE_HOME=$out/state M2T_RUNNER_IMAGE=$image
sandbox=${M2T_LIVE_SANDBOX_ID:-registry-$$}
integration=${M2T_LIVE_INTEGRATION_TEST:?select a fixture integration test}
graphql=${M2T_LIVE_GRAPHQL_TEST:?select a fixture GraphQL test with a cartId assignment}
python3 -IB "$root/scripts/verify-consumer-search.py" fixture "$source_tree" "${M2T_FIXTURE_REVISION:?}" "$graphql" >"$out/config.txt"
paths=$(python3 -IB "$root/skills/m2t-integration-tests/scripts/lib/project.py" paths "$source_tree")
dump=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["graphql"]["dump"])' <<<"$paths")
runner='' cli_pid='' run_id=''

inspect_json() {
  local file=$1 expression=$2
  docker run --rm --user "$(id -u):$(id -g)" -v "$out:/e:ro" "$image" php -r \
    '$r=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR);'"$expression" "/e/${file#"$out/"}"
}
query() { bash "$cli" runs show "$run_id" --json >"$out/$1.json"; }
cleanup() {
  local saved=$?
  trap - EXIT
  if [[ -n $cli_pid ]] && kill -0 "$cli_pid" 2>/dev/null; then
    [[ -z $runner ]] || docker exec -u root "$runner" m2t-stop >/dev/null 2>&1 || true
    kill -TERM "$cli_pid" 2>/dev/null || true
    wait "$cli_pid" 2>/dev/null || true
  fi
  if [[ -n $runner ]]; then
    docker exec -u root "$runner" bash -c '
      if [[ -f /m2t/bin/m2t-graphql-real ]]; then mv /m2t/bin/m2t-graphql-real /m2t/bin/m2t-graphql; fi
      if [[ -f /m2t/bin/m2t-clear-database-real ]]; then mv /m2t/bin/m2t-clear-database-real /m2t/bin/m2t-clear-database; fi
      rm -f /m2t/state/review-mode /m2t/state/review-test
    ' >/dev/null 2>&1 || true
  fi
  bash "$cli" --worktree "$source_tree" down --scope graphql --sandbox-id "$sandbox" --yes >"$out/graphql-down.log" 2>&1 || true
  bash "$cli" --worktree "$source_tree" down --yes >"$out/integration-down.log" 2>&1 || true
  git --no-optional-locks -C "$source_tree" status --short --untracked-files=all >"$out/source-final-status.txt"
  exit "$saved"
}
trap cleanup EXIT
git -C "$source_tree" rev-parse HEAD >"$out/source-sha.txt"
sha256sum "$source_tree/$dump" >"$out/dump-sha256.txt"
docker image inspect -f '{{.Id}}' "$image" >"$out/image-id.txt"

scenario() {
  local name=$1 expected=$2 kind=$3 status=0 started
  shift 3
  started=$(date +%s%3N)
  bash "$cli" --worktree "$source_tree" "$kind" "$@" >"$out/$name.stdout" 2>"$out/$name.stderr" || status=$?
  printf '%s\t%s\t%s\n' "$name" "$status" "$(($(date +%s%3N)-started))" >>"$out/scenarios.tsv"
  [[ $status == "$expected" ]] || { echo "$name: expected $expected, got $status (see private evidence)" >&2; return 1; }
  run_id=$(sed -n 's/^m2t: run //p' "$out/$name.stderr" | head -n1)
  query "$name"
  inspect_json "$out/$name.json" 'if($r["exit_code"]!==(int)'"$expected"'||!$r["terminal"]||$r["verification"]["source"]!=="final-record")exit(1);'
  bash "$cli" runs verify "$run_id" >"$out/$name.verify" 2>&1
}

# Both command families, always-on reports and explicit report destinations.
scenario integration-pass 0 test "$integration"
inspect_json "$out/integration-pass.json" 'if($r["counts"]["tests"]<1||$r["artifacts"][1]["status"]!=="present")exit(1);'
scenario graphql-pass 0 graphql --sandbox-id "$sandbox" "$graphql"
instance=$(inspect_json "$out/graphql-pass.json" 'echo $r["process"]["instance"];')
runner=$(docker ps -q --filter "label=m2t.instance=$instance" --filter label=com.docker.compose.service=runner)
[[ $runner =~ ^[a-f0-9]{12,64}$ ]]
docker inspect --format '{{json .Mounts}}' "$runner" >"$out/runner-mounts.json"

# Faults affect only the disposable runner and its /app snapshot. The mounted
# immutable source is never edited. These are fault proofs, not pristine-code passes.
docker exec -u root "$runner" mv /m2t/bin/m2t-graphql /m2t/bin/m2t-graphql-real
docker exec "$runner" sh -c 'printf "%s" "$1" >/m2t/state/review-test' test "$graphql"
docker exec -i -u root "$runner" sh -c 'cat >/m2t/bin/m2t-graphql; chmod 755 /m2t/bin/m2t-graphql' <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == test ]]; then
  mode=$(cat /m2t/state/review-mode 2>/dev/null || true)
  test_file=/app/src/$(cat /m2t/state/review-test)
  [[ $(realpath -e "$test_file") == "$test_file" ]]
  case $mode in
    assertion|assertion-restore)
      sed -i '/$cartId = /a\        self::fail("controlled registry assertion");' "$test_file" ;;
    sleep)
      sed -i '/$cartId = /a\        sleep(45);' "$test_file" ;;
  esac
fi
exec /m2t/bin/m2t-graphql-real "$@"
WRAPPER
docker exec -u root "$runner" mv /m2t/bin/m2t-clear-database /m2t/bin/m2t-clear-database-real
docker exec -i -u root "$runner" sh -c 'cat >/m2t/bin/m2t-clear-database; chmod 755 /m2t/bin/m2t-clear-database' <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
mode=$(cat /m2t/state/review-mode 2>/dev/null || true)
if [[ $mode == *restore && $(cat /m2t/state/phase) == DIRTY ]]; then
  echo 'controlled registry baseline recreation fault' >&2; exit 1
fi
exec /m2t/bin/m2t-clear-database-real "$@"
WRAPPER
mode() {
  if [[ $1 == *restore && $(docker exec "$runner" cat /m2t/state/phase) != READY ]]; then
    echo 'restore fault requires a verified READY baseline before preparation' >&2
    return 1
  fi
  docker exec "$runner" sh -c 'printf "%s" "$1" >/m2t/state/review-mode' mode "$1"
}
scenario graphql-empty 64 graphql --sandbox-id "$sandbox" "$graphql" --filter NoSuchRegistryTest
mode assertion
scenario graphql-fail 1 graphql --sandbox-id "$sandbox" --junit "$out/fail.xml" --timings "$out/fail.tsv" "$graphql"
mode pass-restore
scenario pass-restore-fail 69 graphql --sandbox-id "$sandbox" "$graphql"
[[ $(docker exec "$runner" cat /m2t/state/phase) == DIRTY ]]
inspect_json "$out/pass-restore-fail.json" 'if($r["counts"]["failures"]!==0)exit(1);'
mode normal
scenario recover-before-assertion-restore 0 graphql --sandbox-id "$sandbox" "$graphql"
mode assertion-restore
scenario assertion-restore-fail 1 graphql --sandbox-id "$sandbox" "$graphql"
[[ $(docker exec "$runner" cat /m2t/state/phase) == DIRTY ]]
mode normal
scenario restore-recovery 0 graphql --sandbox-id "$sandbox" "$graphql"

launch_sleeping() {
  local name=$1 attempt
  mode sleep
  # Async shell jobs inherit ignored SIGINT. Reset it before exec, so this
  # really exercises Ctrl-C rather than substituting SIGTERM for that proof.
  python3 -c 'import os,signal,sys; os.setsid(); signal.signal(signal.SIGINT,signal.SIG_DFL); os.execvp("bash",["bash",*sys.argv[1:]])' \
    "$cli" --worktree "$source_tree" graphql --sandbox-id "$sandbox" "$graphql" >"$out/$name.stdout" 2>"$out/$name.stderr" &
  cli_pid=$!
  for ((attempt=0; attempt<900; attempt++)); do
    local active_id active_log
    active_id=$(sed -n 's/^m2t: run //p' "$out/$name.stderr" | head -n1)
    active_log=$XDG_STATE_HOME/m2t/runs/$active_id/output.log
    if [[ -n $active_id ]] && grep -q '^Test Started (' "$active_log" 2>/dev/null; then break; fi
    kill -0 "$cli_pid" 2>/dev/null || { echo "$name ended before PHPUnit" >&2; return 1; }
    sleep 1
  done
  ((attempt < 900)) || { echo 'timed out waiting for real PHPUnit' >&2; return 1; }
  run_id=$(sed -n 's/^m2t: run //p' "$out/$name.stderr" | head -n1)
}
launch_sleeping interrupted
kill -INT -- "-$cli_pid"
status=0; wait "$cli_pid" || status=$?; cli_pid=''
[[ $status == 130 ]]
query interrupted
inspect_json "$out/interrupted.json" 'if($r["state"]!=="interrupted"||$r["exit_code"]!==130)exit(1);'

launch_sleeping abrupt
kill -KILL "$cli_pid"
wait "$cli_pid" 2>/dev/null || true; cli_pid=''
query detached
inspect_json "$out/detached.json" 'if($r["state"]!=="detached"||$r["verification"]["runner"]!=="alive"||$r["exit_code"]!==null)exit(1);'
docker exec -u root "$runner" m2t-stop
query incomplete
inspect_json "$out/incomplete.json" 'if($r["state"]!=="incomplete"||$r["terminal"]||$r["exit_code"]!==null)exit(1);'
mode normal
scenario final-recovery 0 graphql --sandbox-id "$sandbox" "$graphql"
bash "$cli" runs export "$run_id" "$out/portable" >"$out/export.log" 2>&1
mv "$out/portable" "$out/moved-portable"
bash "$cli" runs verify "$out/moved-portable" >"$out/moved.verify" 2>&1
bash "$cli" --worktree "$source_tree" down --scope graphql --sandbox-id "$sandbox" --yes >"$out/down-survival.log" 2>&1
runner=''
query after-down
bash "$cli" runs verify "$run_id" >"$out/after-down.verify" 2>&1
[[ -z $(git --no-optional-locks -C "$source_tree" status --porcelain --untracked-files=all) ]]
printf 'registry live matrix passed; private evidence: %s\n' "$out"
