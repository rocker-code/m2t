#!/usr/bin/env bats
load helpers

setup() {
  common_setup
  cat >"$STUB_BIN/python3" <<'SH'
#!/usr/bin/env bash
printf "python\n" >>"$BATS_TEST_TMPDIR/entrypoint-python"
exec /usr/bin/python3 "$@"
SH
  chmod +x "$STUB_BIN/python3"
  # Execute the exact entrypoint's credential-bootstrap payload inside this
  # existing test container. Only image builds and recursive Bats launch are
  # substituted; Python, common/vendor libraries and auth validation are real.
  stub_docker '
case $1 in
  build) exit 0 ;;
  run)
    shift
    while [[ $# -gt 0 && $1 != bash && $1 != bats ]]; do shift; done
    case ${1:-} in
      bash)
        printf "bootstrap\n" >>"$BATS_TEST_TMPDIR/entrypoint-order"
        exec "$@" ;;
      bats)
        printf "bats\n" >>"$BATS_TEST_TMPDIR/entrypoint-order"
        printf "%s\n" "$@" >"$BATS_TEST_TMPDIR/entrypoint-bats-args"
        exit 0 ;;
    esac ;;
esac
exit 125'
}

@test "test entrypoint validates valid and malformed auth before Bats without inherited scripts root" {
  local inherited
  for inherited in absent misleading; do
    : >"$BATS_TEST_TMPDIR/entrypoint-python"
    if [[ $inherited == absent ]]; then
      run env -u M2T_HOME bash "$M2T_REPO/tests/run.sh" tests/cli/vendor.bats
    else
      run env M2T_HOME=/untrusted-scripts-root bash "$M2T_REPO/tests/run.sh" tests/cli/vendor.bats
    fi
    [ "$status" -eq 0 ]
    [ "$(wc -l <"$BATS_TEST_TMPDIR/entrypoint-python")" -eq 2 ]
    [ "$(tail -n 2 "$BATS_TEST_TMPDIR/entrypoint-order")" = $'bootstrap\nbats' ]
    [ "$(cat "$BATS_TEST_TMPDIR/entrypoint-bats-args")" = $'bats\ntests/cli/vendor.bats' ]
  done
}
