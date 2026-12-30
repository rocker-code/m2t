# shellcheck shell=bash
# The runner image: M2T_RUNNER_IMAGE when set; else, in a checkout of the m2t repository, built
# from its sources and tagged with their hash, so a source change yields a new image (and thus
# new vendor keys) automatically; else, in an installed skill, the published image.

readonly M2T_PUBLISHED_IMAGE=ghcr.io/rocker-code/m2t-runner:main

m2t_runner_source_hash() {
  (
    cd "$M2T_SOURCE" || exit
    find runner skills/m2t-integration-tests/scripts/lib/common.sh .dockerignore LICENSE NOTICE -type f -print0 | sort -z | xargs -0 sha256sum
  ) | sha256sum | cut -c1-12
}

# Sets M2T_RUNNER_IMAGE (reference) and M2T_RUNNER_IMAGE_ID (content ID used in vendor keys).
m2t_ensure_runner_image() {
  if (($#)); then
    local result
    result=$(python3 -IB "$M2T_HOME/lib/project_images.py" "$M2T_WORKTREE" "$M2T_MAGENTO_ROOT" "$1") ||
      m2t_die "$M2T_EX_CONFIG" "cannot prepare suite images; check the selected Magento version and image settings"
    M2T_SUITE_RUNTIME=${result%%$'\n'*}
    read -r M2T_RUNNER_IMAGE M2T_RUNNER_IMAGE_ID M2T_DB_IMAGE M2T_AMQP_IMAGE M2T_VALKEY_IMAGE <<<"${result#*$'\n'}"
    export M2T_SUITE_RUNTIME M2T_RUNNER_IMAGE M2T_RUNNER_IMAGE_ID M2T_DB_IMAGE M2T_AMQP_IMAGE M2T_VALKEY_IMAGE
    return
  fi
  if [[ -z ${M2T_RUNNER_IMAGE:-} && -z $M2T_SOURCE ]]; then
    local package
    package=$(realpath -e -- "$M2T_HOME/../../..") || m2t_die "$M2T_EX_CONFIG" "cannot locate installed package"
    if [[ -e $package/manifest.json || -L $package/manifest.json || -e $package/runner-image ||
          -L $package/runner-image || $package =~ /versions/[0-9a-f]{40}-[0-9a-f]{64}$ ]]; then
      local verified
      verified=$(python3 -IB "$M2T_HOME/lib/image_catalog.py" "$package" --runner) ||
        m2t_die "$M2T_EX_CONFIG" "runner image verification failed; check Docker and network access or restore a verified M2T version"
      read -r M2T_RUNNER_IMAGE M2T_RUNNER_IMAGE_ID <<<"$verified"
      export M2T_RUNNER_IMAGE M2T_RUNNER_IMAGE_ID
      return
    else
      M2T_RUNNER_IMAGE=$M2T_PUBLISHED_IMAGE
    fi
  fi
  if [[ -z ${M2T_RUNNER_IMAGE:-} ]]; then
    local revision
    revision=$(git -C "$M2T_SOURCE" rev-parse HEAD 2>/dev/null) || revision=unversioned
    M2T_RUNNER_IMAGE="m2t-runner:php84-$revision-$(m2t_runner_source_hash)"
    if ! docker image inspect "$M2T_RUNNER_IMAGE" >/dev/null 2>&1; then
      m2t_log "building runner image $M2T_RUNNER_IMAGE"
      docker build -q --build-arg PHP_MINOR=8.4 --label m2t.kind=runner -f "$M2T_SOURCE/runner/Dockerfile" \
        -t "$M2T_RUNNER_IMAGE" "$M2T_SOURCE" >/dev/null \
        || m2t_die "$M2T_EX_CONFIG" "building the runner image failed"
    fi
  elif ! docker image inspect "$M2T_RUNNER_IMAGE" >/dev/null 2>&1; then
    m2t_log "pulling runner image $M2T_RUNNER_IMAGE"
    if ! docker pull -q "$M2T_RUNNER_IMAGE" >/dev/null 2>&1; then
      case $M2T_RUNNER_IMAGE in
        ghcr.io/rocker-code/m2t-runner[:@]*)
          m2t_die "$M2T_EX_CONFIG" "cannot pull runner image; check Docker, network and public release availability, then retry" ;;
        *)
          m2t_die "$M2T_EX_CONFIG" "cannot pull runner image; check M2T_RUNNER_IMAGE and registry access, then retry" ;;
      esac
    fi
  fi
  M2T_RUNNER_IMAGE_ID=$(docker image inspect -f '{{.Id}}' "$M2T_RUNNER_IMAGE" 2>/dev/null) \
    || m2t_die "$M2T_EX_CONFIG" "runner image $M2T_RUNNER_IMAGE not found (M2T_RUNNER_IMAGE)"
  export M2T_RUNNER_IMAGE M2T_RUNNER_IMAGE_ID
}
