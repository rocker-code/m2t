#!/usr/bin/env bash
# Fingerprint classification using read-only overlays; never edits the pinned Rancho worktree.
set -euo pipefail
image=${1:?pass the candidate image}
worktree=${2:?pass the pinned Rancho test worktree}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-inputs.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
chmod 0755 "$tmp"

fingerprint() {
  local overlay=${1:-} target=${2:-} args=()
  if [[ -n $overlay ]]; then args+=(-v "$overlay:/app/$target:ro"); fi
  docker run --rm --network none -v "$worktree:/app:ro" "${args[@]}" \
    -e M2T_RUNNER_IMAGE_ID=representative-image -e M2T_VENDOR_KEY=representative-vendor \
    "$image" bash -c '
      src=/app/src
      eval "$(sed -n "/^inputs() {$/,/^}$/p" /m2t/bin/m2t-graphql)"
      inputs
    '
}

baseline=$(fingerprint)
[[ $baseline == "$(fingerprint)" ]] || { echo 'unchanged inputs differ' >&2; exit 1; }
business=src/app/code/Rancho/Club/Ui/DataProvider/Product/Form/Modifier/GiftCosts.php
cp -- "$worktree/$business" "$tmp/business.php"
printf '\n// test-only edit\n' >>"$tmp/business.php"
[[ $baseline == "$(fingerprint "$tmp/business.php" "$business")" ]] \
  || { echo 'business PHP incorrectly invalidated installation' >&2; exit 1; }
testpath=src/app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
cp -- "$worktree/$testpath" "$tmp/test.php"
printf '\n// test-only edit\n' >>"$tmp/test.php"
[[ $baseline == "$(fingerprint "$tmp/test.php" "$testpath")" ]] \
  || { echo 'test PHP incorrectly invalidated installation' >&2; exit 1; }
for target in src/app/code/Rancho/Club/etc/di.xml \
  src/app/code/Rancho/Club/Setup/Patch/Data/CreateGiftProductAttributes.php; do
  cp -- "$worktree/$target" "$tmp/install-input"
  printf '\n<!-- changed input -->\n' >>"$tmp/install-input"
  [[ $baseline != "$(fingerprint "$tmp/install-input" "$target")" ]] \
    || { echo "installation edit missed: $target" >&2; exit 1; }
done
echo 'GraphQL fingerprint classification passed (unchanged, business/test, DI, patch)'
