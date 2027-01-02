# shellcheck shell=bash
# Entry point: global options, subcommand dispatch, help, host prerequisites.

m2t_usage() {
  cat <<'EOF'
Usage: m2t [--worktree <path>] <command> [options]
       m2t --version

Runs Magento 2 integration tests in an isolated Docker instance per git worktree.
init writes project files with your authorization. Test execution uses isolated copies.
Docker and Compose v2 are required for execution; vendor-dependent
commands also require host Python 3 and $HOME/.composer/auth.json (valid JSON object).

Commands:
  init [--magento-root <directory>] [--unit-config <xml>] [--integration-config <xml>]
       [--graphql-config <xml>] [--json]
            With permission, create only .m2t/config.json and .m2t/templates/env.php.template.
            Review both before versioning. Select a project-relative application and
            record reviewed suite XML filenames directly (default: Magento distributions).
            JSON v1: created, preserved and per-suite missing paths. configured reports
            file presence only. Requires Docker and an exact Magento version.
            Selects by base (2.4.7, 2.4.8 or 2.4.9), plain or with a valid -pN patch.
            Verify cached images and download missing ones (build candidates in source).
            runtime reports Magento, profile and pulled, built and reused counts.
            No prompts, host PHP, container starts, dump generation or test execution.
  test [--no-wait] [--config <file>] [--junit <path>] [--timings <path>] [--test-memory] <path>... [phpunit options]
            Run integration tests. Quote globs and use paths relative to magento_root
            in .m2t/config.json. Supported PHPUnit options retain their values.
  test --manifest <json> [--resume <batch-id>] [--no-wait] [--tag key=value]
            Run an explicit integration file partition sequentially with durable evidence.
            Reported/skipped files do not prove all methods or the consumer's full suite.
  static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>
            Run only testStrictTypes (default: PHP Coding Standard Verification).
            See m2t static --help for prerequisites and an example.
  unit [--config <file>] [--junit <host-path>] <Magento-relative-path>... [PHPUnit options]
            Run Magento unit tests in a persistent service-free PHP environment. The default
            config is dev/tests/unit/phpunit.xml.dist; --config is relative to
            dev/tests/unit. --filter and other PHPUnit options retain their values.
            Empty/skipped-only selections exit 64. Private execution logs and receipts
            live under $XDG_STATE_HOME/m2t/executions (not in m2t runs history).
  exec [--composer-dir <relative-dir>] [--write] [--git] [--require-coverage-driver] -- <program> [args...]
            Run literal argv using a persistent PHP environment without Magento services.
            Default: isolated source copy, no Git; --write grants project writes;
            --git grants Git metadata (writable only with --write). Vendor is protected.
            Project code is trusted with the access you grant; no host HOME/socket is mounted.
            Catchable interruptions clean verified-owned resources; a later exec attempts
            bounded recovery of old, unreferenced disposable volumes in the same state dir.
             Ambiguous/legacy resources and caches are preserved for manual diagnosis.
             Locked commands reuse a complete v2 installed revision across exec/unit/tests.
             Tracked local path-package changes invalidate it; opaque custom script/plugin
             input changes require reset --scope vendor. Warm reuse is not a fresh audit.
             Each invocation refreshes and discards its own writable source scratch.
             --write, --git and interactive TTY use disposable authority-specific helpers;
             they never widen persistent mounts. Unknown detached liveness blocks reuse.
  git <subcommand> [args...]
             Run Git with native output and status on the selected checkout.
             Uses the global Composer home from .m2t/config.json (default ~/.composer).
             Commit and push can run existing PHP hooks; only direct push gets SSH access.
  hooks install [--composer-dir <relative-dir>] [--write] [--require-coverage-driver] [--shared]
  hooks uninstall [--shared]
            Opt into a managed pre-commit GrumPHP gate. Never overwrites another hook or
            changes core.hooksPath. Linked worktrees share hooks: install requires --shared.
            Existing custom hooks need manual composition. Uninstall removes only an
            unchanged managed hook. Coverage preflight needs a capable runner image.
  batches show <batch-id> [--json]
            Verify private batch evidence and observe current completion/liveness.
  e2e up --adapter NAME [--timeout SECONDS] --sandbox-id ID [--json]
  e2e status|reset --sandbox-id ID [--json]
  e2e seed --scenario NAME --sandbox-id ID [--json]
  e2e down (--dry-run|--yes) --sandbox-id ID [--json]
            Manage one loopback Magento API for an external client. No PHPUnit.
  rest <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
            Run native REST tests in a disposable store. See m2t rest --help.
  soap <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
            Run native SOAP tests in a disposable store. See m2t soap --help.
  functional <target> [--junit <new-host-file>]
            Run one guest storefront MFTF test. See m2t functional --help.
  graphql [--sandbox-id <token>] [--no-wait] [--config <file>]
          [--junit <path>] [--timings <path>] <path>... [phpunit options]
            Run real HTTP GraphQL tests in a separate functional sandbox.
            --config must match graphql.phpunit (default: phpunit_graphql.xml.dist).
  db:sql [--scope integration|graphql] [--sandbox-id <token>] [--no-wait] [--] [<SQL>]
            Run literal SQL against an existing selected sandbox DB (default: integration).
            Supply one argument or non-interactive stdin, not both. GraphQL selection
            requires --scope graphql; no token selects its default functional sandbox.
            SELECT output is MariaDB XML result sets on stdout; operational status
            is on stderr. Use stdin for SQL you do not want in shell history.
            The scoped magento account cannot write other databases. Failed scripts
            may leave earlier DML/DDL effects; integration reset or normal GraphQL
            baseline recovery handles disposable sandbox changes, not automatic rollback.
  down [--scope integration|graphql] [--sandbox-id <token>] [--dry-run|--yes]
            Default: remove all owned tool/unit/application environments of this worktree.
            Preview without mutation with --dry-run; deletion requires TTY confirmation
             or --yes. Scoped selection removes only that integration/GraphQL job.
            Preserve shared MariaDB, dependencies, run evidence and Git worktree.
            Busy or unverifiable ownership refuses deletion; partial failures retain
             pending records. Retry the same selection after correcting the cause.
  reset [--scope integration|graphql|vendor] [--sandbox-id <token>]
            Default integration: discard database, sandbox, generated code and test modules.
            GraphQL: remove only the selected functional instance's mutable resources.
             Both preserve shared vendor caches; --sandbox-id requires --scope graphql.
             Vendor: force the selected worktree's next dependency generation without
             resetting databases, running setup upgrade or deleting shared revisions.
  status    Read-only legacy/runtime inventory plus private v2 database/phase/deletion state.
             Shared MariaDB health/storage is reported once; cached readiness is unverified.
  doctor    Read-only prerequisites and conservative managed-resource diagnosis.
             Outside Magento, project checks are not applicable; no setup or cleanup.
             V2 ownership conflicts remain unknown/failed; stopped is not automatically corrupt.
  logs [<id>] [--tail N] [-f|--follow]
            Read one private output.log locally (Python 3). Default: last 100 lines.
            Without an ID, select the latest start in this or the selected worktree
            across test, graphql, unit, static, rest, soap, functional and exec. Unassociated history needs an ID.
            Raw, potentially sensitive bytes go to stdout; ID, type, path and
            automatic worktree selection go to stderr. N >= 0; zero skips old lines.
            Follow stays on this file until Ctrl+C (130) or access loss.
            Reader exits: 0 read, 1 unavailable, 64 usage/unknown ID, 65 bad worktree.
            A partial log or reader exit never establishes the test result.
  runs [--json] [--limit N] [--tag key=value]
            List durable run history (verified state and time).
  runs show <id> [--json]
  runs export <id> <dest-dir> [--include-reports] [--include-logs]
  runs verify <id|dir>
  runs fingerprint [--json] [--run <id>]
  gc selected [--remove-exec <exec-id>] [--stop-search <run-id>] (--dry-run|--yes) [--json]
            Give at least one distinct target from this project (options repeat).
            Remove inactive disposable project helpers or gracefully stop only the
            latest idle standalone integration search. Next test resumes it.
            Results in request order. Busy only: 73; unsafe or failed: 78.
  gc [--idle <duration>] | gc --runs-older-than <duration>
            Remove instances whose worktree is gone (with --idle, also instances with no
             run in that period, e.g. 30m, 12h, 2d), then unused vendor caches.
             --runs-older-than prunes only old terminal run records (no Docker work).
  help      Show this help.

Global options:
  --worktree <path>   Target the worktree containing <path> instead of the current directory.
  -h, --help          Show this help.

Test options:
  --no-wait           Exit with 73 instead of waiting when the instance is busy.
  --config <file>     Integration XML relative to dev/tests/integration
                      (project default: phpunit.xml.dist). The manifest's
                      optional config uses the same base and precedence.
  --junit <path>      Write a JUnit XML report to <path> on the host.
  --timings <path>    Write phase timings (TSV) to <path> on the host.
  --test-memory      Direct test only: record per-test PHP allocation changes in the
                      private run log. Pass before --; off by default.
  --tag key=value    Correlate runs: workflow_run, issue, stage (repeatable).

Examples for an initialized project:
  m2t unit app/code/Vendor/Module/Test/Unit --filter testMethod
  m2t test app/code/Vendor/Module/Test/Integration
  m2t test --manifest manifest.json

Output:  test and graphql retain stages, PHPUnit output and per-test diagnostics
         in private m2t runs output.log. unit, static, rest, soap, functional and exec retain preparation and
         program output in private $XDG_STATE_HOME/m2t/executions/<id>/output.log.
         Batch dependency preparation has a separate dependency-preparation
         execution receipt; its success is not a test result.
         The caller receives a bounded result on stderr; errors include stage,
         exit code and an accessible host log path when capture succeeded.
         Execution commands have no verbose or streaming mode. --junit,
         --timings, literal exec argv and program exit codes remain unchanged.

Private logs: only the separate reader can stream (#46 exception).
  Operator in another terminal: m2t logs -f
  Agent after failure:          m2t logs <id> --tail 30
  Agents: use summaries first. Never follow unless the user explicitly asks
  you to follow. Running tests or implementing logs does not authorize it.
  Never fill waits with tail -f, repeated reads, polling or streaming subprocesses.
  Skip complete success logs. Expand excerpts only for a concrete diagnostic need.
  Protect unredacted output.

Exit codes:
EOF
  m2t_exit_code_table
  cat <<'EOF'

Test and exec credentials: only $HOME/.composer/auth.json is used, even on vendor cache hits.
No environment or project-local credential fallback. Exact unselected exec -- php -v,
help, status, doctor and lockless exec do not require the file; a selected or
authorized php -v on a locked project still requires it.
Environment: see README.md (M2T_STARTUP_TIMEOUT,
M2T_DB_IMAGE, M2T_AMQP_IMAGE, M2T_DB_TMPFS_SIZE, M2T_SEARCH_HEAP,
M2T_RUNNER_IMAGE, XDG_STATE_HOME).
Test, GraphQL, REST and SOAP start dedicated OpenSearch Minimum on Linux amd64 Docker servers.
M2T_SEARCH_HEAP sets both heaps (default 128m) on a fresh selection.
EOF
}

# Docker Engine and Compose v2 must be usable before any command that touches Docker.
m2t_require_docker() {
  command -v docker >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" "docker not found in PATH; m2t needs Docker Engine and Docker Compose v2"
  docker compose version >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" "'docker compose' is not available; m2t needs Docker Compose v2"
  docker version --format '{{.Server.Version}}' >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" "cannot reach the Docker daemon (is it running, and may this user use it?)"
}

m2t_main() {
  unset M2T_SUITE_RUNTIME M2T_STATIC_FAILURE M2T_STATIC_EXPORT_FAILED
  unset M2T_API_SUITE M2T_API_JOB M2T_API_TARGET M2T_API_DETAIL M2T_API_ERROR M2T_API_OWNED M2T_API_STATUS
  # E2E owns even selector failures, before normal project resolution/capture.
  local -a original=("$@")
  local worktree_count=0
  M2T_WORKTREE_ARG=
  M2T_WORKTREE_GIVEN=0
  while [[ $# -gt 0 ]]; do
    case $1 in
      --version)
        if [[ -n $M2T_SOURCE ]]; then
          git -C "$M2T_SOURCE" describe --tags --always
        else
          python3 -IB "$M2T_HOME/lib/image_catalog.py" "$(realpath -e -- "$M2T_HOME/../../..")" --version ||
            m2t_die "$M2T_EX_CONFIG" "cannot verify installed M2T version"
        fi
        return
        ;;
      -h | --help)
        m2t_usage
        return 0
        ;;
      --worktree)
        ((++worktree_count))
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--worktree needs a path"
        M2T_WORKTREE_ARG=$2
        M2T_WORKTREE_GIVEN=1
        shift 2
        ;;
      --worktree=*)
        ((++worktree_count))
        M2T_WORKTREE_ARG=${1#--worktree=}
        M2T_WORKTREE_GIVEN=1
        shift
        ;;
      e2e)
        exec python3 -IB "$M2T_HOME/lib/e2e.py" "$M2T_SOURCE" "${original[@]}" </dev/null
        ;;
      -*)
        m2t_die "$M2T_EX_USAGE" "unknown option '$1' (see m2t --help)"
        ;;
      *) break ;;
    esac
  done

  [[ $# -gt 0 ]] || {
    m2t_usage >&2
    return "$M2T_EX_USAGE"
  }
  local command=$1
  shift
  if [[ $command == functional && $worktree_count -gt 1 ]]; then
    m2t_die "$M2T_EX_USAGE" "Specify --worktree only once for functional."
  fi
  if [[ $command == logs ]]; then
    exec python3 -IB "$M2T_HOME/lib/logs.py" "$M2T_WORKTREE_GIVEN" "$M2T_WORKTREE_ARG" "$@" </dev/null
  fi
  if [[ $command == gc && ${1:-} == selected ]]; then
    shift
    exec python3 -IB "$M2T_HOME/lib/lifecycle_gc.py" selected "$M2T_WORKTREE_GIVEN" "$M2T_WORKTREE_ARG" "$@" </dev/null
  fi
  if [[ $command == init ]]; then
    if [[ $# == 1 && ( $1 == -h || $1 == --help ) ]]; then
      m2t_usage
      return
    fi
    m2t_project init "$@" </dev/null
    return
  fi
  if [[ $command == doctor ]]; then
    m2t_cmd_doctor "$@"
    return
  fi
  M2T_TMP=$(mktemp -d "${TMPDIR:-/tmp}/m2t.XXXXXX")
  trap 'm2t_cli_exit "$?"' EXIT
  case $command in
    help) m2t_usage ;;
    test) m2t_cmd_test "$@" ;;
    unit) m2t_cmd_unit "$@" ;;
    static) m2t_cmd_static "$@" ;;
    exec) m2t_cmd_exec "$@" ;;
    git) m2t_cmd_git "$@" ;;
    hooks) m2t_cmd_hooks "$@" ;;
    graphql) m2t_cmd_graphql "$@" ;;
    rest|soap|functional) m2t_cmd_api "$command" "$@" </dev/null ;;
    db:sql) m2t_cmd_db_sql "$@" ;;
    down) m2t_cmd_down "$@" ;;
    reset) m2t_cmd_reset "$@" ;;
    status) m2t_cmd_status "$@" ;;
    runs) m2t_cmd_runs "$@" ;;
    batches) m2t_cmd_batches "$@" ;;
    gc) m2t_cmd_gc "$@" ;;
    *) m2t_die "$M2T_EX_USAGE" "unknown command '$command' (see m2t --help)" ;;
  esac
}

m2t_cli_exit() {
  local status=$1
  local phase=${M2T_STAGE:-unknown}
  trap - EXIT
  # Once EXIT captured the result, a second signal cannot interrupt publication
  # and turn that recorded status into a different process result. Docker probes
  # have a KILL fallback, so ignored TERM cannot make cleanup unbounded.
  trap '' INT TERM HUP
  m2t_stage_fail "$status" || true
  phase=${M2T_STAGE_FAILED:-$phase}
  if [[ -n ${M2T_API_SUITE:-} && $status == 0 ]]; then phase=complete; fi
  local cleanup_status=0
  if [[ -n ${M2T_API_OWNED:-} ]]; then
    local api_interrupted=0
    trap 'api_interrupted=1' INT TERM HUP
    m2t_stage_start "${M2T_API_SUITE^^} cleanup"
    m2t_api_dispose || cleanup_status=$?
    m2t_stage_end "$cleanup_status"
    trap '' INT TERM HUP
    if ((status == 0 && api_interrupted)); then status=130; phase=cleanup; fi
    if ((cleanup_status)); then
      if [[ $M2T_API_SUITE == functional ]]; then
        M2T_API_ERROR="${M2T_API_ERROR:+$M2T_API_ERROR }Functional cleanup incomplete. Preserve job $M2T_API_JOB in the selected worktree. See Daily use for verified recovery."
      else
        M2T_API_ERROR="${M2T_API_ERROR:+$M2T_API_ERROR }${M2T_API_SUITE^^} cleanup incomplete. Inspect m2t down --scope graphql --sandbox-id $M2T_API_JOB --dry-run before retrying with --yes."
      fi
      if ((status == 0)); then phase=cleanup; fi
    fi
  fi
  m2t_php_finish || cleanup_status=$?
  if [[ -n ${M2T_UNIT_CONTAINER:-} ]]; then
    m2t_unit_cleanup || cleanup_status=$?
  fi
  if [[ -n ${M2T_EXEC_RECEIPT:-} && -n ${M2T_EXEC_LOCK_FD:-} ]]; then
    m2t_exec_container_capture || true
    m2t_exec_cleanup || cleanup_status=$?
  fi
  if ((status == 0 && cleanup_status != 0)); then status=$cleanup_status; fi
  local final_status=0
  [[ -z ${M2T_RUN_DIR:-} ]] || m2t_run_finalize "$status" || final_status=$?
  if ((status == 0 && final_status != 0)); then status=$final_status; fi
  m2t_output_finish "$status" "$phase" || final_status=$?
  if ((status == 0 && final_status != 0)); then status=$final_status; fi
  rm -rf -- "$M2T_TMP" || true
  exit "$status"
}
