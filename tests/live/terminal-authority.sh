#!/usr/bin/env bash
# Service-free candidate proof. Only this disposable helper is root; production
# readiness/writer/reader remain the unprivileged runtime UID.
set -euo pipefail
image=${1:?immutable candidate image required}
docker run --rm --network none --user root --entrypoint bash "$image" -c '
  set -euo pipefail
  runuser -u m2t -- php /m2t/bin/m2t-operation-receipt.php ready
  mkdir -m 700 /m2t/state/operations-v1
  printf "{}\n" >/m2t/state/operations-v1/terminal.json
  chmod 600 /m2t/state/operations-v1/terminal.json
  export M2T_ENVIRONMENT_DIGEST=1111111111111111111111111111111111111111111111111111111111111111
  export M2T_OPERATION_RUNTIME=3333333333333333333333333333333333333333333333333333333333333333
  export M2T_RUNNER_IMAGE_ID=sha256:4444444444444444444444444444444444444444444444444444444444444444
  export M2T_DB_OPERATION=2222222222222222222222222222222222222222222222222222222222222222
  export M2T_RUN_ID=run-20261125T000000Z-11111111
  before=$(sha256sum /m2t/state/operations-v1/terminal.json)
  status=0
  output=$(runuser -u m2t -- php /m2t/bin/m2t-operation-receipt.php read 2>&1) || status=$?
  [[ $status == 78 && $output == "m2t: durable terminal receipt missing/invalid" ]]
  status=0
  output=$(runuser -u m2t -- php /m2t/bin/m2t-operation-receipt.php write 0 2>&1) || status=$?
  [[ $status == 78 && $output == "m2t: durable terminal receipt write failed; preserve operation journal" ]]
  [[ $(sha256sum /m2t/state/operations-v1/terminal.json) == "$before" ]]
  mv /m2t/bin/m2t-graphql /m2t/bin/m2t-graphql.disabled
  status=0
  output=$(runuser -u m2t -- php /m2t/bin/m2t-operation-receipt.php ready 2>&1) || status=$?
  [[ $status == 78 && $output == "m2t: runner PHP/helper readiness failed" ]]
'
echo 'PASS: real readiness success/missing-helper refusal and foreign-owner receipt refusal'
