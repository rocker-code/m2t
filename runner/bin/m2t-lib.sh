# shellcheck shell=bash
# Sourced by every in-container script: shared logging and exit codes, plus runner helpers.
# shellcheck source=../../skills/m2t-integration-tests/scripts/lib/common.sh
source /m2t/lib/common.sh

# m2t_check_platform <dir with composer.lock>: exit 76 unless this runner satisfies the lock:
# every locked package's requirements and the root requirements (`composer check-platform-reqs
# --lock`), plus the root platform recorded in the lock, which `composer install` also enforces.
m2t_check_platform() {
  local output unmet= lock_label=${2:-src/composer.lock}
  if ! output=$(cd "$1" && composer check-platform-reqs --lock --no-interaction 2>&1); then
    unmet=$(grep -Ei 'failed|missing' <<<"$output" || printf '%s\n' "$output")
  fi
  unmet+=$(php -r '
    Phar::loadPhar("/usr/local/bin/composer", "composer.phar");
    require "phar://composer.phar/vendor/autoload.php";
    $lock = json_decode(file_get_contents($argv[1] . "/composer.lock"), true);
    foreach ($lock["platform"] ?? [] as $name => $constraint) {
        if ($name === "php") {
            $ok = Composer\Semver\Semver::satisfies(PHP_VERSION, $constraint);
            $actual = PHP_VERSION;
        } elseif (str_starts_with($name, "ext-")) {
            $ok = extension_loaded(substr($name, 4));
            $actual = $ok ? "present" : "missing";
        } else {
            continue;
        }
        if (!$ok) {
            echo PHP_EOL, "$name $actual composer.lock platform requires $name ($constraint) failed";
        }
    }
  ' "$1")
  [[ -n ${unmet//[[:space:]]/} ]] || return 0
  m2t_error "platform mismatch: this runner (PHP $(php -r 'echo PHP_VERSION;')) does not satisfy" \
    "$lock_label; unmet requirements:"
  grep -v '^[[:space:]]*$' <<<"$unmet" | sed 's/^/  /' >&2
  exit "$M2T_EX_PLATFORM"
}

# PHPUnit 10 options whose value is a separate argument: that value is not a test path.
m2t_phpunit_takes_value() {
  case $1 in
    --filter | --group | --exclude-group | --covers | --uses | --test-suffix | --testsuite | \
      --exclude-testsuite | --bootstrap | --cache-directory | --include-path | -d | \
      --order-by | --random-order-seed | --columns | --extension | --generate-baseline | \
      --use-baseline | --log-junit | --log-teamcity | --log-events-text | \
      --log-events-verbose-text | --testdox-html | --testdox-text | --list-tests-xml | \
      --coverage-clover | --coverage-cobertura | --coverage-crap4j | --coverage-html | \
      --coverage-php | --coverage-xml | --coverage-filter | -c | --configuration) return 0 ;;
  esac
  return 1
}

# m2t_expand_test_args <src dir> <arg>...: sets M2T_PHPUNIT_ARGS. Test paths are relative to
# src/ and may be globs, expanded in sorted order; options (and their values) pass unchanged.
# A path that matches nothing exits 64.
m2t_expand_test_args() {
  local src=$1 arg matches match paths=0
  shift
  M2T_PHPUNIT_ARGS=()
  while [[ $# -gt 0 ]]; do
    arg=$1
    shift
    if [[ $arg == -* ]]; then
      case $arg in
        -c|-c?*|--configuration|--configuration=*|--bootstrap|--bootstrap=*|--no-configuration)
          m2t_die "$M2T_EX_USAGE" 'configuration must come from the selected suite' ;;
      esac
      M2T_PHPUNIT_ARGS+=("$arg")
      if m2t_phpunit_takes_value "$arg"; then
        (($#)) || m2t_die "$M2T_EX_USAGE" "$arg needs a value"
        M2T_PHPUNIT_ARGS+=("$1")
        shift
      fi
    elif [[ -z $arg || $arg == /* || /$arg/ == */../* ]]; then
      m2t_die "$M2T_EX_USAGE" 'give paths relative to the Magento root'
    else
      mapfile -t matches < <(compgen -G "$src/$arg" | LC_ALL=C sort)
      [[ ${#matches[@]} -gt 0 ]] || m2t_die "$M2T_EX_USAGE" "no test path matches '$arg' (relative to Magento)"
      for match in "${matches[@]}"; do
        [[ $match == "$src/"* && $(realpath -e -- "$match") == "$match" && ( -f $match || -d $match ) ]] \
          || m2t_die "$M2T_EX_USAGE" 'unsafe test selection'
        ((paths+=1))
      done
      M2T_PHPUNIT_ARGS+=("${matches[@]}")
    fi
  done
  ((paths)) || m2t_die "$M2T_EX_USAGE" 'select at least one test path'
}

# m2t_select_config <integration dir> [requested]: prints the PHPUnit configuration to use:
# the validated project selection, with the v1 default for direct runner use.
m2t_select_config() {
  local dir=$1 requested=${2:-phpunit-m2t.xml.dist}
  [[ -f $dir/$requested && $(realpath -e -- "$dir/$requested") == "$dir/$requested" ]] \
    || m2t_die "$M2T_EX_USAGE" 'missing or unsafe suite configuration'
  printf '%s\n' "$requested"
}
