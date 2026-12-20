"""Host-side Magento project discovery and settings. Never execute checkout code."""
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import xml.etree.ElementTree as ET


CONFIG = ".m2t/config.json"
DEFAULTS = {
    "version": 1,
    "magento_root": "src",
    "unit": {"phpunit": "phpunit-m2t.xml.dist"},
    "integration": {
        "phpunit": "phpunit-m2t.xml.dist",
        "install_config": "etc/install-config-m2t-mysql.php.dist",
    },
    "graphql": {
        "phpunit": "phpunit-m2t-graphql.xml.dist",
        "install_config": "config/install-config-m2t-mysql.php.dist",
        "dump": "db/dump.sql",
        "env_template": ".m2t/templates/env.php.template",
    },
}
SUITES = {"unit": "unit", "integration": "integration", "graphql": "api-functional"}
PROTECTED = {
    "TESTS_BASE_URL": "http://m2t.test:8080/",
    "TESTS_MAGENTO_INSTALLATION": "disabled",
    "TESTS_CLEANUP": "enabled",
    "TESTS_INSTALL_CONFIG_FILE": "config/install-config-mysql.php",
    "TESTS_GLOBAL_CONFIG_DIR": "../../../app/etc",
}
MAX_INPUT = 2 * 1024 * 1024
SKIP = {".git", ".hg", ".svn", "vendor", "node_modules", "generated", "var"}
MARKERS = ("composer.json", "bin/magento", "app/bootstrap.php")
PRIVATE = {"env.php", "auth.json", ".composer", ".ssh", "nginx.conf",
           "install-config-mysql.php", ".aws", ".gnupg"}
SUFFIXES = {"phpunit": (".xml", ".xml.dist"), "install_config": (".php.dist",),
            "dump": (".sql",), "env_template": (".php.template",)}


class Problem(Exception):
    def __init__(self, code, guidance, status=78):
        super().__init__(guidance)
        self.code = code
        self.status = status


def metadata(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def locate(start):
    if not start or not os.path.isdir(start):
        raise Problem("invalid_worktree", "Select an existing worktree directory.", 65)
    start = Path(start).resolve(strict=True)
    # Linked worktrees and submodules have a .git file. Never consult ambient
    # GIT_DIR or traverse an enclosing checkout from a nested repository.
    boundary = next((p for p in (start, *start.parents) if metadata(p / ".git")), start)
    for directory in (start, *start.parents):
        folder = metadata(directory / ".m2t")
        if folder:
            if not stat.S_ISDIR(folder.st_mode):
                raise Problem("invalid_config", "Check the project .m2t directory.")
            if metadata(directory / CONFIG):
                return directory, True
        if directory == boundary:
            break
    return boundary, False


def application(directory):
    for marker in MARKERS:
        if "/" in marker:
            parent = metadata((directory / marker).parent)
            if not parent or not stat.S_ISDIR(parent.st_mode):
                return False
        item = metadata(directory / marker)
        if not item or not stat.S_ISREG(item.st_mode):
            return False
    return True


def discover(project, selected=None):
    if selected is not None:
        relative(selected, root=True)
        directory = project
        if selected and not Path(selected).is_absolute():
            for part in Path(selected).parts:
                if part in SKIP or part == "..":
                    break
                directory /= part
                entry = metadata(directory)
                if not entry or not stat.S_ISDIR(entry.st_mode) or metadata(directory / ".git"):
                    break
            else:
                if application(directory):
                    return str(directory.relative_to(project))
        raise Problem("invalid_magento_root", "Select a Magento directory within the project.")

    def incomplete(error):
        raise error

    found = None
    for path, children, _ in os.walk(project, onerror=incomplete):
        directory = Path(path)
        children[:] = [name for name in children if name not in SKIP
                       and not (directory / name).is_symlink()
                       and not metadata(directory / name / ".git")]
        if application(directory):
            if found is not None:
                raise Problem("ambiguous_magento_root", "Select the application with --magento-root.")
            found = str(directory.relative_to(project))
    if found is None:
        raise Problem("missing_magento_root", "Check composer.json, bin/magento and app/bootstrap.php.")
    relative(found, root=True)
    return found


def relative(name, root=False):
    path = Path(name)
    if (not re.fullmatch(r"[a-zA-Z0-9_. /@+-]{1,512}", name)
            or path.is_absolute() or (not root and str(path) != name)
            or (not root and not path.parts) or ".." in path.parts
            or any(part in SKIP | PRIVATE or part.startswith(".env")
                   or part.endswith((".key", ".pem")) for part in path.parts)
            or "/dev/tests/integration/tmp/" in f"/{path}/"
            or "/.m2t/e2e/" in f"/{path}/"):
        raise Problem("invalid_config", "Use safe relative paths within the selected project.")
    return path


@contextmanager
def parent_fd(project, name, create=False):
    """Walk component by component, retaining the verified parent for openat."""
    path = relative(name)
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(project, flags)
    try:
        for part in path.parts[:-1]:
            if create:
                try:
                    os.mkdir(part, 0o755, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            try:
                os.stat(".git", dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise Problem("invalid_config", "Inputs cannot cross checkout boundaries.")
        yield fd, path.name
    finally:
        os.close(fd)


def check_file(fd, leaf):
    info = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise Problem("invalid_config", "Use regular files without symlinks.")
    return info


def present(project, name):
    try:
        with parent_fd(project, name) as (fd, leaf):
            check_file(fd, leaf)
        return True
    except FileNotFoundError:
        return False


def input_paths(config, suite):
    base = Path(config["magento_root"]) / "dev/tests" / SUITES[suite]
    paths = {}
    for field, value in config[suite].items():
        path = relative(value)
        if not value.endswith(SUFFIXES[field]):
            raise Problem("invalid_config", "Check the selected test file type.")
        paths[field] = str(path if field in ("dump", "env_template") else base / path)
    return paths


def snapshot_exclusions(project, config):
    """Additional rsync exclusions relative to the application, never shell patterns."""
    app = project / config["magento_root"]
    excluded = set()
    if app == project:
        excluded.add(".m2t")
    for field in ("dump", "env_template"):
        path = project / config["graphql"][field]
        if path.is_relative_to(app):
            excluded.add(str(path.relative_to(app)))

    def fail(error):
        raise error

    # Use the directory listing we already have. Only a composer.json candidate
    # needs Magento marker checks. A linked worktree has a .git file.
    skip = {str(app / name) for name in (
        ".git", "vendor", "generated", "var", "dev/tests/integration/tmp", *excluded
    )}
    for path, children, files in os.walk(app, onerror=fail):
        if path != str(app):
            checkout = ".git" in children or ".git" in files
            if checkout or ("composer.json" in files and application(Path(path))):
                name = str(Path(path).relative_to(app))
                relative(name, root=True)
                excluded.add(name)
                children.clear()
                continue
        children[:] = [child for child in children if os.path.join(path, child) not in skip]
    return sorted(excluded)


def read_input(project, name, limit):
    with parent_fd(project, name) as (fd, leaf):
        info = check_file(fd, leaf)
        if info.st_size > limit:
            raise Problem("invalid_config", "Check input size.")
        source = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(source, "rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise Problem("invalid_config", "Input changed during selection.")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Problem("invalid_config", "Check input size.")
    return data


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def complete(value, default):
    if type(value) is not type(default):
        raise ValueError
    if isinstance(default, dict):
        if value.keys() - default.keys():
            raise ValueError
        return {k: complete(value.get(k, v), v) for k, v in default.items()}
    if not value:
        raise ValueError
    return value


def settings(project):
    try:
        data = read_input(project, CONFIG, 65536)
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
        if not isinstance(value, dict) or value.get("version") != 1:
            raise ValueError
        return complete(value, DEFAULTS)
    except (ValueError, RecursionError):
        raise Problem("invalid_config", "Check .m2t/config.json against the version 1 schema.")


def resolve(project, initialized, selected=None):
    if not initialized:
        config = dict(DEFAULTS, magento_root=discover(project, selected))
    else:
        config = settings(project)
        root = discover(project, config["magento_root"])
        if selected is not None and discover(project, selected) != root:
            raise Problem("configuration_conflict", "Use the configured Magento root.")
        config["magento_root"] = root
    for suite in SUITES:
        for name in input_paths(config, suite).values():
            present(project, name)
    return config


def init_options(args):
    options = {}
    names = {"--magento-root", "--json"} | {f"--{s}-config" for s in SUITES}
    tokens = iter(args)
    for token in tokens:
        name, sep, value = token.partition("=")
        if name not in names or name in options or (name == "--json" and sep):
            raise Problem("invalid_arguments", "Check m2t init --help.", 64)
        if name != "--json":
            if not sep:
                value = next(tokens, "")
            if not value or value.startswith("-"):
                raise Problem("invalid_arguments", "Provide a value for each selector.", 64)
        options[name] = value
    return options


def init_selection(project, initialized, options):
    config = resolve(project, initialized, options.get("--magento-root"))
    sources = {}
    for suite in SUITES:
        name = options.get(f"--{suite}-config")
        if name is not None:
            if relative(name).name != name or not name.endswith(SUFFIXES["phpunit"]):
                raise Problem("invalid_config", "Select an XML filename in its suite.")
            path = str(Path(config["magento_root"]) / "dev/tests" / SUITES[suite] / name)
            if not present(project, path):
                raise Problem("missing_source", "Check the requested PHPUnit source.")
            sources[suite] = path
    return config, sources


class PhpunitTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError


def phpunit(data, suite, derive=False):
    try:
        parser = ET.XMLParser(target=PhpunitTree(insert_comments=True, insert_pis=True))
        xml = ET.fromstring(data, parser)
        if xml.tag != "phpunit" or len(xml.findall("php")) > 1:
            raise ValueError
        php = xml.find("php")
        if php is None:
            php = ET.SubElement(xml, "php")
        for name, value in PROTECTED.items():
            matches = php.findall(f"const[@name='{name}']")
            if len(matches) > 1:
                raise ValueError
            if suite != "graphql":
                continue
            if not derive and (not matches or matches[0].get("value") != value):
                raise ValueError
            node = matches[0] if matches else ET.SubElement(php, "const", name=name)
            node.set("value", value)
        if derive and suite == "graphql":
            return ET.tostring(xml, encoding="utf-8", xml_declaration=True) + b"\n"
        return data
    except (ValueError, LookupError, RecursionError, ET.ParseError):
        raise Problem("invalid_xml", f"Check {suite} PHPUnit XML and protected constants.")


def suite_inputs(project, config, suite, override):
    """Validate the effective suite selection before provisioning."""
    if suite == "graphql" and override and override != config[suite]["phpunit"]:
        raise Problem("configuration_conflict", "GraphQL --config must match graphql.phpunit.", 64)
    if override:
        config[suite]["phpunit"] = override
    hashes = []
    for field, name in input_paths(config, suite).items():
        if not present(project, name):
            raise Problem("missing_input", f"Restore {suite} input: {name}")
        if suite == "graphql" and not (project / name).lstat().st_size:
            raise Problem("missing_input", f"Empty GraphQL input: {name}")
        if field in ("phpunit", "install_config"):
            data = read_input(project, name, MAX_INPUT)
            if field == "phpunit":
                phpunit(data, suite)
            elif not data.lstrip().startswith(b"<?php"):
                raise Problem("invalid_config", f"Check {suite} installation template.")
            hashes.append(hashlib.sha256(data).hexdigest())
    return ":".join(hashes)


def derivatives(project, config, sources):
    writes = {}
    for suite, directory in SUITES.items():
        base = Path(config["magento_root"]) / "dev/tests" / directory
        stock = "phpunit_graphql.xml.dist" if suite == "graphql" else "phpunit.xml.dist"
        inputs = {"phpunit": sources.get(suite, str(base / stock))}
        if suite != "unit":
            inputs["install_config"] = str(base / DEFAULTS[suite]["install_config"].replace("-m2t-", "-"))
        paths = input_paths(config, suite)
        for field, source in inputs.items():
            target = paths[field]
            exists = present(project, target)
            if exists:
                original = read_input(project, target, MAX_INPUT)
                if field == "phpunit":
                    phpunit(original, suite)
                elif not original.lstrip().startswith(b"<?php"):
                    raise Problem("invalid_config", "Check the installation derivative.")
                if field != "phpunit" or suite not in sources or source == target:
                    continue
            if config[suite][field] != DEFAULTS[suite][field]:
                if field == "phpunit" and suite in sources:
                    raise Problem("configuration_conflict", "Restore the configured custom XML.")
                continue
            if not present(project, source):
                continue
            data = read_input(project, source, MAX_INPUT)
            if field == "phpunit":
                data = phpunit(data, suite, derive=True)
            elif not data.lstrip().startswith(b"<?php"):
                raise Problem("invalid_config", "Check the installation distribution file.")
            if exists:
                if data != original:
                    raise Problem("configuration_conflict", "Review the existing XML before changing sources.")
            else:
                writes[target] = data
    return writes


def plan(project, initialized, config, sources):
    writes = derivatives(project, config, sources)
    template = config["graphql"]["env_template"]
    if present(project, template):
        data = read_input(project, template, MAX_INPUT)
        if not data.lstrip().startswith(b"<?php") or not re.search(
                rb"""['"]key['"]\s*=>\s*['"](?:base64:[A-Za-z0-9+/]{43}=|[A-Za-z0-9]{32})['"]""", data):
            raise Problem("invalid_template", "Restore the reviewed template with its fixed test key.")
    elif initialized:
        raise Problem("missing_template", "Restore the reviewed environment template from version control.")
    else:
        source = Path(__file__).parent.parent / "templates/env.php.template"
        key = b"base64:" + base64.b64encode(secrets.token_bytes(32))
        writes[template] = source.read_bytes().replace(b"@TEST_KEY@", key)
    if not initialized:
        writes[CONFIG] = (json.dumps(config, indent=2) + "\n").encode()
    return writes


def owned(info):
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or not info.st_mode & stat.S_IWUSR or info.st_mode & stat.S_IWOTH):
        raise Problem("write_failed", "Check project directory ownership and permissions.")
    return info


def preflight(project, writes):
    parents = {}
    for name in writes:
        folder = (project / name).parent
        while folder != project:
            info = metadata(folder)
            if info:
                parents[folder] = owned(info)
                break
            folder = folder.parent
        if present(project, name):
            raise Problem("configuration_conflict", "Review existing project files.")
    return parents


def publish(project, name, data, parents, created):
    folder = (project / name).parent
    with parent_fd(project, name, create=True) as (fd, leaf):
        info = owned(os.fstat(fd))
        if not os.path.samestat(info, parents.setdefault(folder, info)):
            raise Problem("write_failed", "Project directory changed. Review and retry.")
        temporary = ".m2t-init-" + secrets.token_hex(16)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        stage = os.open(temporary, flags, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                with parent_fd(project, name) as (current, _):
                    if (not os.path.samestat(info, owned(os.fstat(current)))
                            or not os.path.samestat(os.fstat(stage), check_file(fd, temporary))):
                        raise Problem("write_failed", "Project changed. Review and retry.")
                    # linkat publishes complete bytes and fails if the name already exists.
                    os.link(temporary, leaf, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
                    created.append(name)
                    # Only new, published, versionable inputs need to be readable
                    # by the non-root runner during source-side phase rechecks.
                    mask = os.umask(0o077)
                    os.umask(mask)
                    os.fchmod(stage, 0o644 & ~mask)
        finally:
            os.unlink(temporary, dir_fd=fd)


def findings(project, config, result):
    for suite in SUITES:
        paths = input_paths(config, suite).values()
        missing = [name for name in paths if not present(project, name)]
        result["capabilities"][suite] = {"configured": not missing, "missing": missing}


def initialize(start, options, result):
    project, _ = locate(start)
    lock = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current, initialized = locate(start)
        if current != project or not os.path.samestat(os.fstat(lock), project.lstat()):
            raise Problem("configuration_conflict", "Project changed. Review and retry.")
        config, sources = init_selection(project, initialized, options)
        result["magento_root"] = config["magento_root"]
        for suite in SUITES:
            for name in input_paths(config, suite).values():
                if present(project, name):
                    result["preserved"].append(name)
        if initialized:
            result["preserved"].append(CONFIG)
        findings(project, config, result)
        writes = plan(project, initialized, config, sources)
        if writes:
            owned(os.fstat(lock))
        parents = preflight(project, writes)
        try:
            for name, data in writes.items():
                if not os.path.samestat(os.fstat(lock), project.lstat()):
                    raise Problem("write_failed", "Project changed. Review and retry.")
                publish(project, name, data, parents, result["created"])
        except OSError:
            raise Problem("write_failed", "Check permissions and completed files, then retry.")
        finally:
            findings(project, config, result)
    finally:
        os.close(lock)


def init_command(start, args):
    result = {
        "version": 1, "action": "init", "result": "failure", "magento_root": None,
        "created": [], "preserved": [],
        "capabilities": {s: {"configured": False, "missing": []} for s in SUITES},
        "exit_code": 78, "error_code": "invalid_config",
        "guidance": "Check project paths and permissions.",
    }
    try:
        initialize(start, init_options(args), result)
    except Problem as error:
        result.update(exit_code=error.status, error_code=error.code, guidance=str(error))
    except (OSError, RecursionError, ValueError):
        pass  # Keep native errors, contents and rejected values out of the result.
    else:
        result.update(result="success", exit_code=0, error_code=None,
                      guidance="Review and version test files. Check missing inputs before execution.")
    if "--json" in args:
        print(json.dumps(result))
    elif result["exit_code"]:
        print(f"m2t: {result['error_code']}: {result['guidance']}", file=sys.stderr)
    else:
        print(f"Magento: {result['magento_root']}")
        for key in ("created", "preserved"):
            for name in result[key]:
                print(f"{key}: {name}")
        for suite, info in result["capabilities"].items():
            print(f"{suite}: " + ("configured" if info["configured"] else "missing " + ", ".join(info["missing"])))
        print(result["guidance"])
    sys.exit(result["exit_code"])


def main(action, start, *args):
    if action == "init":
        init_command(start, args)
        return
    project, initialized = locate(start)
    if action == "batch":
        digest, override = args
        if not initialized or hashlib.sha256(read_input(project, CONFIG, 65536)).hexdigest() != digest:
            raise Problem("configuration_conflict", "Project settings changed during batch preparation.")
        config = resolve(project, initialized)
        try:
            relative(override)
        except Problem:
            raise Problem("invalid_manifest", "Unsafe manifest configuration path.", 64)
        print(suite_inputs(project, config, "integration", override))
        return
    if action == "lifecycle":
        if initialized:
            resolve(project, initialized)
            print(project)
        return
    if action in ("select", "roots"):
        if not initialized:
            return
        digest = hashlib.sha256(read_input(project, CONFIG, 65536)).hexdigest()
        config = resolve(project, initialized)
        if not str(project).isprintable():
            raise Problem("invalid_worktree", "Select a printable project path.", 65)
        fields = [str(project), config["magento_root"]]
        if action == "select":
            inputs = suite_inputs(project, config, *args) if args else "-"
            for suite in SUITES:
                fields.extend(config[suite].values())
            fields.extend([digest, inputs, ":".join(snapshot_exclusions(project, config))])
        if hashlib.sha256(read_input(project, CONFIG, 65536)).hexdigest() != digest:
            raise Problem("configuration_conflict", "Configuration changed during selection.")
        print("\t".join(fields))
        return
    result = {"project": str(project), "initialized": initialized}
    if action != "locate":
        result.update(resolve(project, initialized, *args))
        if action == "paths":
            result = {suite: input_paths(result, suite) for suite in SUITES}
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Problem as error:
        print(f"m2t: {error.code}: {error}", file=sys.stderr)
        sys.exit(error.status)
    except (OSError, RecursionError):
        print("m2t: invalid_config: Check project paths and permissions.", file=sys.stderr)
        sys.exit(78)
