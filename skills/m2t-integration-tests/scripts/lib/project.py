"""Host-side Magento project discovery and settings. Never execute checkout code."""
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import sys
import xml.etree.ElementTree as ET


CONFIG = ".m2t/config.json"
GIT_MOUNTS = {
    "composer_home": "~/.composer",
    "ssh_identity": "~/.ssh/id_rsa",
    "ssh_known_hosts": "~/.ssh/known_hosts",
}
DEFAULTS = {
    "version": 1,
    "magento_root": "src",
    "unit": {"phpunit": "phpunit.xml.dist"},
    "integration": {
        "phpunit": "phpunit.xml.dist",
        "install_config": "etc/install-config-mysql.php.dist",
    },
    "graphql": {
        "phpunit": "phpunit_graphql.xml.dist",
        "install_config": "config/install-config-mysql.php.dist",
        "dump": "db/dump.sql",
        "env_template": ".m2t/templates/env.php.template",
    },
}
SUITES = {"unit": "unit", "integration": "integration", "graphql": "api-functional"}
PROTECTED = {"TESTS_BASE_URL", "TESTS_MAGENTO_INSTALLATION", "TESTS_CLEANUP",
             "TESTS_INSTALL_CONFIG_FILE", "TESTS_GLOBAL_CONFIG_DIR"}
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


def relative(name, root=False, *, source=False):
    path = Path(name)
    pattern = r"[\w. /@+-]{1,512}" if source else r"[a-zA-Z0-9_. /@+-]{1,512}"
    if (not re.fullmatch(pattern, name)
            or path.is_absolute() or (not root and str(path) != name)
            or (not root and not path.parts) or ".." in path.parts
            or any(part in SKIP | PRIVATE or part.startswith(".env")
                   or part.endswith((".key", ".pem")) for part in path.parts)
            or "/dev/tests/integration/tmp/" in f"/{path}/"
            or "/.m2t/e2e/" in f"/{path}/"):
        raise Problem("invalid_config", "Use safe relative paths within the selected project.")
    return path


@contextmanager
def parent_fd(project, name, create=False, *, source=False):
    """Walk component by component, retaining the verified parent for openat."""
    path = relative(name, source=source)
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


def read_input(project, name, limit, *, source=False, single_link=False):
    with parent_fd(project, name, source=source) as (fd, leaf):
        info = check_file(fd, leaf)
        if info.st_size > limit:
            raise Problem("invalid_config", "Check input size.")
        source = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(source, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(info, opened):
            raise Problem("invalid_config", "Input changed during selection.")
        if single_link and (info.st_nlink != 1 or opened.st_nlink != 1):
            raise Problem("invalid_config", "Use a regular input without hard links.")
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
        git = value.pop("git", {})
        config = complete(value, DEFAULTS)
        config["git"] = git_settings(git)
        return config
    except (ValueError, RecursionError):
        raise Problem("invalid_config", "Check .m2t/config.json against the version 1 schema.")


def git_settings(value):
    if not isinstance(value, dict) or value.keys() - (GIT_MOUNTS.keys() | {"composer_dir"}):
        raise Problem("invalid_config", "Check the git object in .m2t/config.json.")
    for field, name in value.items():
        guidance = f"Check git.{field} in .m2t/config.json."
        if not isinstance(name, str) or not name.isprintable() or not name or ',' in name or '"' in name:
            raise Problem("invalid_config", guidance)
        if field == "composer_dir":
            try:
                if name != ".":
                    relative(name)
            except Problem:
                raise Problem("invalid_config", guidance) from None
            continue
        path = name[2:] if name.startswith("~/") else name
        if (not path or (not name.startswith("~/") and not name.startswith("/"))
                or (name.startswith("~/") and path.startswith("/"))
                or str(Path(path)) != path or ".." in Path(path).parts):
            raise Problem("invalid_config", guidance)
    return {**GIT_MOUNTS, **value}


def git_mount_paths(project, mode, protected):
    config = settings(project)["git"] if present(project, CONFIG) else GIT_MOUNTS.copy()
    home = Path.home().resolve(strict=True)
    mounted = [project, *protected]
    fields = ["composer_home"]
    if mode == "push":
        fields.extend(("ssh_identity", "ssh_known_hosts"))
    for field in fields:
        name = config[field]
        path = home / name[2:] if name.startswith("~/") else Path(name)
        directory = field == "composer_home"
        try:
            kind = stat.S_ISDIR if directory else stat.S_ISREG
            if path.resolve(strict=True) != path or not kind(path.stat().st_mode):
                raise ValueError
            if not os.access(path, os.R_OK | (os.X_OK if directory else 0)):
                raise ValueError
            if any(path.is_relative_to(other) or other.is_relative_to(path) for other in mounted):
                raise ValueError
            if directory and (home.is_relative_to(path) or path.is_relative_to(home / ".ssh")):
                raise ValueError
            if not str(path).isprintable() or any(c in str(path) for c in ',"'):
                raise ValueError
        except (OSError, RuntimeError, ValueError):
            raise Problem("invalid_config",
                          f"git.{field}: {name!r} must be an accessible canonical "
                          f"{'directory' if directory else 'regular file'} that does not overlap other mounts.") from None
        mounted.append(path)
        config[field] = str(path)
    return config


def resolve(project, initialized, selected=None):
    if not initialized:
        config = complete({"magento_root": discover(project, selected)}, DEFAULTS)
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
    for suite in SUITES:
        name = options.get(f"--{suite}-config")
        if name is not None:
            if relative(name).name != name or not name.endswith(SUFFIXES["phpunit"]):
                raise Problem("invalid_config", "Select an XML filename in its suite.")
            if initialized and config[suite]["phpunit"] != name:
                raise Problem("configuration_conflict", f"Use the configured {suite} XML.")
            config[suite]["phpunit"] = name
            if not present(project, input_paths(config, suite)["phpunit"]):
                raise Problem("missing_source", "Check the requested PHPUnit source.")
    return config


class PhpunitTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError


def phpunit(data, suite):
    """Check source structure only. The runner sets and verifies private values."""
    try:
        parser = ET.XMLParser(target=PhpunitTree())
        xml = ET.fromstring(data, parser)
        if xml.tag != "phpunit" or len(xml.findall("php")) > 1:
            raise ValueError
        seen = set()
        for node in xml.iterfind("php/const"):
            name = node.get("name")
            if name in PROTECTED and name in seen:
                raise ValueError
            seen.add(name)
        return xml
    except (ValueError, LookupError, RecursionError, ET.ParseError):
        raise Problem("invalid_xml", f"Check {suite} PHPUnit XML and protected constants.")


STOREFRONT = "M2tStorefrontProductTest"
# Container metadata only. Match the runner's scratch path literally without
# interpreting the reported file as a host path.
GUEST_SCRATCH = PurePosixPath("/", "tmp", "m2t-functional")
SCHEMA = "{http://www.w3.org/2001/XMLSchema-instance}noNamespaceSchemaLocation"


def guest_steps(data, name):
    # MFTF interpolates even some quoted strings during generation. Only pass
    # literals that are safe in generated PHP, docblocks and URL components.
    if b"<!" in data or b"\0" in data or b"<?" in data.removeprefix(b"<?xml "):
        raise ValueError
    tree = ET.fromstring(data.decode("utf-8"), ET.XMLParser(target=PhpunitTree()))
    if (tree.tag != "tests" or tree.attrib not in ({}, {SCHEMA: "urn:magento:mftf:Test/etc/testSchema.xsd"})
            or len(tree) != 1 or tree[0].tag != "test" or tree[0].attrib != {"name": name}
            or any((n.text or "").strip() or (n.tail or "").strip() for n in tree.iter())):
        raise ValueError
    annotations, page, click, see = tree[0]
    if annotations.tag != "annotations" or annotations.attrib or not len(annotations):
        raise ValueError
    seen = set()
    for node in annotations:
        if (node.tag not in ("features", "stories", "title", "description", "severity", "testCaseId", "group")
                or node.tag in seen or len(node) or set(node.attrib) != {"value"}
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,_-]{0,199}", node.get("value"))):
            raise ValueError
        seen.add(node.tag)
    keys = set()
    for node, action, fields in ((page, "amOnPage", {"url"}), (click, "click", {"selector"}),
                                 (see, "see", {"selector", "userInput"})):
        key = node.get("stepKey", "")
        if (node.tag != action or len(node) or set(node.attrib) != fields | {"stepKey"}
                or not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,79}", key) or key in keys):
            raise ValueError
        keys.add(key)
    url, link, text, selector = page.get("url"), click.get("selector"), see.get("userInput"), see.get("selector")
    if (not re.fullmatch(r"/(?!/)[A-Za-z0-9_./-]{0,250}(?:\?[A-Za-z0-9_=&.-]{1,200})?", url)
            or ".." in url or not re.fullmatch(r"[A-Za-z0-9#._-][A-Za-z0-9#._ -]{0,159}", link)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ., _-]{0,159}", text)
            or not re.fullmatch(r"[A-Za-z.#][A-Za-z0-9#._ >-]{0,159}", selector)):
        raise ValueError
    return [url, link, text, selector]


def guest_project_name(target):
    match = re.fullmatch(r"app/code/[A-Za-z0-9_ -]+/[A-Za-z0-9_ -]+/Test/Mftf/Test/([A-Za-z][A-Za-z0-9_]{0,99}Test)\.xml", target)
    if not match or match[1].lower() == STOREFRONT.lower():
        raise ValueError
    return match[1]


def functional_inputs(project, config, target):
    root = project / config["magento_root"]
    digest = "-"
    if target != STOREFRONT:
        try:
            name = guest_project_name(target)
            data = read_input(root, target, 32768, source=True, single_link=True)
            guest_steps(data, name)
            digest = hashlib.sha256(data).hexdigest()
        except (Problem, ValueError, OSError, ET.ParseError, LookupError):
            raise Problem("invalid_target", "Select one Functional test. See m2t functional --help.", 64)
    paths = input_paths(config, "graphql")
    for key in ("install_config", "dump", "env_template"):
        if not present(project, paths[key]) or not (project / paths[key]).stat().st_size:
            raise Problem("missing_input", "Restore the Functional installation, dump and template.")
    install = suite_source(project, "graphql", "install_config", paths["install_config"])
    return hashlib.sha256(install).hexdigest() + ":" + digest


def api_inputs(project, config, suite, target):
    root = project / config["magento_root"]
    api = "dev/tests/api-functional/"
    xml = api + f"phpunit_{suite}.xml.dist"
    if not present(root, xml):
        raise Problem("missing_input", f"Restore {xml}.")
    data = read_input(root, xml, MAX_INPUT, single_link=True)
    tree = phpunit(data, suite.upper())
    adapters = tree.findall("php/const[@name='TESTS_WEB_API_ADAPTER']")
    suites = tree.findall("testsuites/testsuite")
    directories = {"testsuite", "../../../app/code/*/*/Test/Api"}
    real = [s for s in suites if s.findall("directory")]
    if (tree.get("bootstrap") not in ("./framework/bootstrap.php", "framework/bootstrap.php")
            or len(adapters) != 1 or adapters[0].get("value") != suite
            or len(real) != 1 or len(real[0].findall("directory")) != 2
            or {(n.text or "").strip() for n in real[0].findall("directory")} != directories
            or any(n.tag not in ("directory", "exclude") or n.attrib or len(n) for n in real[0])):
        raise Problem("invalid_xml", f"Restore the native {suite.upper()} suite and adapter in {xml}.")
    try:
        name = str(relative(target, source=True))
        modules = "../../../app/code/"
        if name.startswith(api + "testsuite/"):
            selected = name.removeprefix(api)
        elif re.fullmatch(r"app/code/[^/]+/[^/]+/Test/Api/.+", name):
            selected = "../../../" + name
        else:
            raise ValueError
        if (not name.endswith("Test.php") or selected == "testsuite/Magento/WebApiTest.php"
                or selected.startswith("testsuite/Magento/GraphQl/")):
            raise ValueError
        for node in real[0].findall("exclude"):
            excluded = (node.text or "").strip().removeprefix("./").rstrip("/")
            relative(excluded.removeprefix(modules), source=True)
            if selected == excluded or selected.startswith(excluded + "/"):
                raise ValueError
        contents = read_input(root, name, MAX_INPUT, source=True, single_link=True)
    except (Problem, OSError, ValueError):
        raise Problem("invalid_target", f"Select one included {suite.upper()} *Test.php without links. See m2t {suite} --help.", 64)
    config["graphql"]["phpunit"] = f"phpunit_{suite}.xml.dist"
    hashes = suite_inputs(project, config, "graphql", "")
    if hashes.partition(":")[0] != hashlib.sha256(data).hexdigest():
        raise Problem("invalid_xml", f"{suite.upper()} configuration changed during selection.")
    bootstrap = read_input(root, api + "framework/bootstrap.php", MAX_INPUT, single_link=True)
    return ":".join((hashes, hashlib.sha256(bootstrap).hexdigest(), hashlib.sha256(contents).hexdigest()))


def static_inputs(project, config, suite, target):
    root = project / config["magento_root"]
    xml = "dev/tests/static/phpunit.xml.dist"
    if not present(root, xml):
        raise Problem("missing_input", f"Static configuration missing. Restore {xml}.")
    data = read_input(root, xml, MAX_INPUT, single_link=True)
    tree = phpunit(data, "static")
    if tree.get("bootstrap") not in ("./framework/bootstrap.php", "framework/bootstrap.php"):
        raise Problem("invalid_xml", "Restore the static framework/bootstrap.php configuration.")
    matches = [s for s in tree.findall("testsuites/testsuite") if s.get("name") == suite]
    native = "testsuite/Magento/Test/Php/LiveCodeTest.php"
    if (not suite.isprintable() or not 0 < len(suite) <= 256 or "," in suite
            or suite != suite.strip() or len(matches) != 1
            or sum((node.text or "").strip() in (native, "./" + native)
                   for node in matches[0].findall("file")) != 1):
        raise Problem("invalid_suite", "Select one exact static suite containing PHP LiveCodeTest.php.", 64)
    try:
        if not target.endswith(".php") or target.startswith("-"):
            raise ValueError
        contents = read_input(root, target, MAX_INPUT, source=True, single_link=True)
    except (Problem, OSError, ValueError):
        raise Problem("invalid_target", "Select one regular Magento-relative PHP file without links (up to 2 MiB).", 64)
    return ":".join(hashlib.sha256(value).hexdigest() for value in (data, contents))


def suite_source(project, suite, field, name):
    data = read_input(project, name, MAX_INPUT)
    if field == "phpunit":
        phpunit(data, suite)
    elif not data.lstrip().startswith(b"<?php"):
        raise Problem("invalid_config", f"Check {suite} installation template.")
    return data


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
            data = suite_source(project, suite, field, name)
            hashes.append(hashlib.sha256(data).hexdigest())
    return ":".join(hashes)


def plan(project, initialized, config):
    writes = {}
    for suite in SUITES:
        for field, name in input_paths(config, suite).items():
            if field not in ("phpunit", "install_config") or not present(project, name):
                continue
            suite_source(project, suite, field, name)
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


def prospective_suites(result, writes):
    return {suite for suite, info in result["capabilities"].items()
            if not set(info["missing"]).difference(writes)}


def initialize(start, options, result):
    import compatibility
    import project_images
    project, _ = locate(start)
    lock = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current, initialized = locate(start)
        if current != project or not os.path.samestat(os.fstat(lock), project.lstat()):
            raise Problem("configuration_conflict", "Project changed. Review and retry.")
        config = init_selection(project, initialized, options)
        result["magento_root"] = config["magento_root"]
        selection = compatibility.resolve_root(project, config["magento_root"])
        result["runtime"] = dict(magento=selection["magento"], profile=selection["profile"],
                                 pulled=0, built=0, reused=0)
        for suite in SUITES:
            for name in input_paths(config, suite).values():
                if present(project, name):
                    result["preserved"].append(name)
        if initialized:
            result["preserved"].append(CONFIG)
        findings(project, config, result)
        writes = plan(project, initialized, config)
        if writes:
            owned(os.fstat(lock))
        parents = preflight(project, writes)
        suites = prospective_suites(result, writes)
        project_images.prepare(selection, suites, result["runtime"])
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
        "created": [], "preserved": [], "runtime": None,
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
    except Exception:
        result.update(error_code="init_failed", guidance="Check the M2T installation and retry m2t init.")
    else:
        result.update(result="success", exit_code=0, error_code=None,
                      guidance="Review and version test files. Check missing inputs before execution.")
    if "--json" in args:
        print(json.dumps(result))
    elif result["exit_code"]:
        print(f"m2t: {result['error_code']}: {result['guidance']}", file=sys.stderr)
    else:
        print(f"Magento: {result['magento_root']}")
        runtime = result["runtime"]
        print(f"Magento {runtime['magento']} · {runtime['profile']}")
        if not runtime["pulled"] and not runtime["built"]:
            print("All required images cached")
        else:
            for key, action in (("pulled", "downloaded"), ("built", "built"), ("reused", "reused")):
                count = runtime[key]
                if count:
                    print(f"{count} image{'s' if count != 1 else ''} {action}")
        for key in ("created", "preserved"):
            for name in result[key]:
                print(f"{key}: {name}")
        for suite, info in result["capabilities"].items():
            print(f"{suite}: " + ("configured" if info["configured"] else "missing " + ", ".join(info["missing"])))
        print(result["guidance"])
    sys.exit(result["exit_code"])


def static_export(project, name, data=None):
    """Publish by link in a pinned directory. Never follow or replace a destination."""
    path = Path(name).absolute()
    try:
        if (not name.isprintable() or name.endswith("/") or ".." in path.parts
                or path.is_relative_to(project) or path.parent.resolve(strict=True) != path.parent):
            raise ValueError
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open("/", flags)
        try:
            for part in path.parent.parts[1:]:
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            try:
                os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError
            if data is not None:
                temp = ".m2t-static-" + secrets.token_hex(16)
                file = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd)
                try:
                    with os.fdopen(file, "wb") as out:
                        out.write(data)
                    os.link(temp, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
                finally:
                    os.unlink(temp, dir_fd=fd)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        raise Problem("invalid_export", "Use a fresh JUnit path outside the worktree with safe existing parents.",
                      64 if data is None else 78)


def static_case(tree, status):
    if tree.tag not in ("testsuites", "testsuite") or status not in ("0", "1"):
        raise ValueError
    cases = list(tree.iter("testcase"))
    if not cases:
        raise Problem("empty_selection", "No matching tests ran. Check the selected static target.", 64)
    case, = cases
    rule = r"Magento\Test\Php\LiveCodeTest"
    native = "/app/src/dev/tests/static/testsuite/Magento/Test/Php/LiveCodeTest.php"
    if (case.get("class") != rule or case.get("name") != "testStrictTypes"
            or case.get("file") != native or case.get("classname") != rule.replace("\\", ".")
            or case.get("assertions") != "1" or len(case.findall("failure")) != int(status)):
        raise ValueError
    if any(child.tag not in ("system-out", "system-err", "failure") for child in case):
        raise ValueError
    return case


def validate_static_structure(tree, case, status):
    totals = {"tests": "1", "assertions": "1", "failures": status, "errors": "0",
              "skipped": "0", "incomplete": "0", "warnings": "0"}
    required = {"tests", "assertions", "failures", "errors", "skipped"}
    for node in tree.iter():
        if node.tag in ("testsuite", "testsuites"):
            if (len(node) != 1 or node[0].tag not in ("testsuite", "testcase")
                    or (node.tag == "testsuites" and node[0].tag != "testsuite")
                    or any(node.get(key, value) != value for key, value in totals.items())
                    or (node.tag == "testsuite" and not required <= node.attrib.keys())):
                raise ValueError
        elif node is not case and len(node):
            raise ValueError


def static_report(project, destination, report, status, suite, target, hashes):
    path = Path(report)
    try:
        data = read_input(path.parent, path.name, MAX_INPUT)
        tree = ET.fromstring(data, ET.XMLParser(target=PhpunitTree()))
        case = static_case(tree, status)
        validate_static_structure(tree, case, status)
        if status == "1":
            message = (case.findtext("failure") or "").splitlines()
            index = message.index("Following files are missing strict type declaration:")
            if message[index + 1:index + 2] != ["/app/src/" + target]:
                raise ValueError
    except (ET.ParseError, ValueError, LookupError, OSError):
        raise Problem("invalid_evidence", "Static execution failed. Check the private log.")
    receipt = {"target": target, "suite": suite, "rule": case.get("class") + "::testStrictTypes",
               "inputs": hashes, "status": int(status), "junit": hashlib.sha256(data).hexdigest()}
    with path.with_suffix(".json").open("x") as stream:
        json.dump(receipt, stream)
    if destination:
        try:
            static_export(project, destination, data)
        except Problem:
            # Only a fully verified private receipt can reach this point.
            print("export_failed")
            raise


def api_cases(tree, target, method):
    """Check each enclosing suite, including totals outside the selected class."""
    cases = {}
    totals = {"tests": 0, "assertions": 0, "failures": 0, "errors": 0, "skipped": 0}
    if tree.tag not in ("testsuite", "testsuites"):
        raise ValueError

    def visit(node):
        before = totals.copy()
        for child in node:
            if child.tag == "testsuite":
                visit(child)
                continue
            if child.tag != "testcase" or node.tag != "testsuite":
                raise ValueError
            cls, name = child.attrib["class"], child.attrib["name"]
            base, _, dataset = name.partition(" with data set ")
            if (child.get("file") != "/app/src/" + target or (cls, name) in cases
                    or not re.fullmatch(r"(?:[A-Za-z_]\w*\\)*[A-Za-z_]\w*", cls)
                    or child.get("classname", cls.replace("\\", ".")) != cls.replace("\\", ".")
                    or not re.fullmatch(r"[A-Za-z_]\w*", base) or (method and base != method)
                    or (name != base and not re.fullmatch(r'#\d+|".*"', dataset))
                    or any(len(e) or e.tag not in ("failure", "skipped", "system-out", "system-err")
                           for e in child)):
                raise ValueError
            failures, skipped = len(child.findall("failure")), len(child.findall("skipped"))
            assertions = int(child.attrib["assertions"])
            if failures + skipped > 1 or assertions < (0 if skipped else 1):
                raise ValueError
            totals["tests"] += 1
            totals["assertions"] += assertions
            totals["failures"] += failures
            totals["skipped"] += skipped
            cases[cls, name] = child
        for key, value in totals.items():
            if key in node.attrib or node.tag == "testsuite":
                if int(node.attrib[key]) != value - before[key]:
                    raise ValueError
        if (any(node.get(key, "0") != "0" for key in ("incomplete", "warnings"))
                or (node is not tree and totals["tests"] == before["tests"])):
            raise ValueError

    visit(tree)
    return cases, totals


def soap_exchanges(lines, cases, job):
    observations = []
    seen = set()
    if not isinstance(lines, list) or not re.fullmatch(r"soap-[a-f0-9]{32}", job):
        raise ValueError
    for line in lines:
        item = json.loads(line)
        if (not isinstance(item, dict) or set(item) != {"job", "class", "case", "wsdl", "service", "operation", "outcome"}
                or item["job"] != job or item["outcome"] != "response"
                or not re.fullmatch(r"[a-f0-9]{64}", item["wsdl"])
                or not all(re.fullmatch(r"[A-Za-z]\w*", item[key]) for key in ("service", "operation"))):
            raise ValueError
        seen.add((item["class"], item["case"]))
        observations.append(item)
    if seen != {(cls, hashlib.sha256(name.encode()).hexdigest()) for cls, name in cases}:
        raise ValueError
    return observations


def api_report(project, suite, directory, status, target, method, resource, destination, hashes):
    directory = Path(directory)
    try:
        if suite == "soap":
            packet = read_input(directory, "soap.report", MAX_INPUT * 3, single_link=True)
            exchanges, _, data = packet.partition(b"\n")
            if len(data) > MAX_INPUT:
                raise ValueError
            with (directory / "native.xml").open("xb") as stream:
                stream.write(data)
        else:
            data = read_input(directory, "native.xml", MAX_INPUT, single_link=True)
        tree = ET.fromstring(data, ET.XMLParser(target=PhpunitTree()))
        cases, totals = api_cases(tree, target, method)
        if status == "0" and totals["tests"] == totals["skipped"] and not totals["failures"]:
            raise Problem("empty_selection", f"No matching tests ran. Check the selected {suite} target.", 64)
        if not cases or totals["skipped"] or status != str(int(bool(totals["failures"]))):
            raise ValueError
        # Rebuild instead of copying output, named dataset payloads or assertion text.
        report = ET.Element("testsuite", {key: str(value) for key, value in totals.items()})
        for index, ((cls, name), node) in enumerate(cases.items()):
            if " with data set " in name:
                name = name.partition(" with data set ")[0] + f" with data set #{index}"
            duration = node.attrib["time"]
            if not re.fullmatch(r"\d{1,8}(?:\.\d{1,12})?", duration):
                raise ValueError
            case = ET.SubElement(report, "testcase", {"class": cls, "name": name, "file": node.attrib["file"],
                                 "assertions": node.attrib["assertions"], "time": duration})
            if node.find("failure") is not None:
                ET.SubElement(case, "failure").text = f"{suite.upper()} assertion failed"
        sanitized = ET.tostring(report, encoding="utf-8", xml_declaration=True)
        receipt = dict(execution=directory.name, job=(directory / "job").read_text().strip(),
                       target=target, method=method, resource=resource, adapter=suite, status=int(status),
                       inputs=hashes, runtime=json.loads(os.environ["M2T_SUITE_RUNTIME"]),
                       junit=hashlib.sha256(sanitized).hexdigest(), native=hashlib.sha256(data).hexdigest())
        if suite == "soap":
            receipt["exchanges"] = soap_exchanges(json.loads(exchanges), cases, receipt["job"])
        with (directory / f"{suite}.json").open("x") as stream:
            json.dump(receipt, stream)
    except (ValueError, TypeError, LookupError, RecursionError, ET.ParseError, OSError) as exc:
        raise Problem("invalid_report", f"{suite.upper()} execution failed. Check the private log.") from exc
    print(f"{totals['tests']} executed, {totals['assertions']} assertions")
    if destination:
        try:
            static_export(project, destination, sanitized)
        except Problem:
            raise Problem("export_failed", f"{suite.upper()} JUnit export failed.", 74)


def guest_case(data, identity, status):
    """Return counts and duration for an executed case, or None for an empty report."""
    tree = ET.fromstring(data, ET.XMLParser(target=PhpunitTree()))
    if tree.tag != "testsuites" or tree.attrib or (tree.text or "").strip():
        raise ValueError
    if not len(tree):
        return None
    if len(tree) != 1 or tree[0].tag != "testsuite" or (tree[0].tail or "").strip():
        raise ValueError
    suite, = tree
    if (suite.get("name") != r"Magento\FunctionalTestingFramework.functional"
            or set(suite.attrib) - {"name", "tests", "assertions", "errors", "failures", "skipped",
                                    "useless", "incomplete", "time"}
            or suite.get("errors") != "0" or suite.get("useless", "0") != "0" or suite.get("incomplete", "0") != "0"
            or suite.get("tests") != str(len(suite)) or len(suite) > 1 or (suite.text or "").strip()
            or not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,12})?", suite.get("time", "0"))):
        raise ValueError
    empty = suite.get("skipped") == str(len(suite))
    if empty and (suite.get("failures") != "0" or suite.get("assertions", "0") != "0"):
        raise ValueError
    if empty and not len(suite):
        return None
    case, = suite
    if (case.tag != "testcase" or set(case.attrib) - {"name", "class", "file", "time", "assertions", "feature"}
            or (case.tail or "").strip() or case.get("time", suite.get("time")) != suite.get("time")):
        raise ValueError
    if empty:
        # A bare skipped case may omit identity fields, but cannot contradict the selection.
        if (any(case.get(key, value) != value for key, value in identity.items())
                or case.get("assertions", "0") != "0" or (case.text or "").strip() or len(case) != 1
                or case[0].tag != "skipped" or len(case[0]) or (case[0].tail or "").strip()):
            raise ValueError
        return None
    if (status not in ("0", "1") or not identity.items() <= case.attrib.items() or suite.get("skipped") != "0"
            or suite.get("failures") != status or len(case.findall("failure")) != int(status)
            or any(n.tag not in ("failure", "system-out", "system-err") or len(n) for n in case)
            or not re.fullmatch("[1-9][0-9]{0,5}", case.get("assertions", ""))
            or case.get("assertions") != suite.get("assertions") or case.get("time") != suite.get("time")
            or not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,12}", case.get("time", ""))):
        raise ValueError
    return int(case.get("assertions")), case.get("time")


def guest_browser(data):
    """Every execution, even an empty selection, must close its readiness session."""
    from image_catalog import BROWSER_VERSION
    trace = [json.loads(line, object_pairs_hook=unique) for line in data.splitlines()]
    ready, stopped = trace[:2]
    if (not re.fullmatch("[a-f0-9]{64}", ready["session"])
            or ready != dict(name="chrome", browser=BROWSER_VERSION, driver=BROWSER_VERSION, session=ready["session"])
            or stopped != dict(closed=ready["session"])):
        raise ValueError
    return trace


def guest_observation(events, browser, receipt, steps):
    from image_catalog import BROWSER_VERSION
    start, page, click, see, outcome, end = events
    ready, _, launched, hit, closed = browser
    session = launched["session"]
    expected = dict(name="chrome", browser=BROWSER_VERSION, driver=BROWSER_VERSION)
    failure = receipt["status"] == 1
    origin = "http://m2t.test:8080"
    first, link, text, selector = steps
    for item in events:
        if item.pop("job") != receipt["job"] or item.pop("execution") != receipt["execution"]:
            raise ValueError
    if (not re.fullmatch("[a-f0-9]{64}", session) or ready["session"] == session
            or launched != dict(expected, session=session) or closed != dict(closed=session)
            or not re.fullmatch("[a-f0-9]{64}", hit["element"]) or hit != dict(click=session, element=hit["element"])
            or start != dict(event="start", identity=receipt["identity"], generated=receipt["generated"])
            or end != dict(event="end", identity=receipt["identity"], assertions=receipt["assertions"])
            or type(end["assertions"]) is not int
            or outcome != (dict(event="failure", assertion=True) if failure else dict(event="success"))
            or (failure and outcome["assertion"] is not True)):
        raise ValueError
    for step, action, args in ((page, "amOnPage", [first]), (click, "click", [link]), (see, "see", [text, selector])):
        if (step["event"] != action or step["args"] != args or step["session"] != session
                or step["failed"] is not (failure and action == "see") or type(step["windows"]) is not int
                or step["windows"] != 1
                or not step["url"].startswith(origin + "/")):
            raise ValueError
    if (page["url"] != origin + first or click["url"] != see["url"]
            or type(see["visible"]) is not int or see["visible"] <= 0
            or type(see["matched"]) is not int or not 0 <= see["matched"] <= see["visible"]
            or type(see["exact"]) is not bool or (see["exact"] and failure) or bool(see["matched"]) == failure):
        raise ValueError
    if receipt["target"] == STOREFRONT:
        product = origin + "/joust-duffle-bag.html"
        if (click["url"] != product or see["exact"] is not (not failure)
                or click["anchor"] != dict(session=session, element=hit["element"], text=link, href=product)):
            raise ValueError
    return dict(session=session, version=BROWSER_VERSION, steps=steps, url=click["url"],
                visible=see["visible"], matched=see["matched"], exact=see["exact"])


def functional_report(project, directory, status, target, destination, hashes):
    directory = Path(directory)
    try:
        name = STOREFRONT if target == STOREFRONT else guest_project_name(target)
        cls = "Magento\\AcceptanceTest\\_default\\Backend\\" + name + "Cest"
        generated = GUEST_SCRATCH / "dev/tests/acceptance/tests/functional/Magento/_generated/default"
        path = str(generated / (name + "Cest.php"))
        job = read_input(directory, "job", 128, single_link=True).decode().strip()
        if (not re.fullmatch("functional-[a-f0-9]{32}", job)
                or not re.fullmatch(r"functional-\d{8}T\d{6}Z-[a-f0-9]{8}", directory.name)):
            raise ValueError
        packet = read_input(directory, "functional.report", MAX_INPUT * 2, single_link=True)
        generation, raw, data = packet.split(b"\n", 2)
        proof = json.loads(generation, object_pairs_hook=unique)
        native = base64.b64decode(raw, validate=True)
        browser = read_input(directory, "browser.jsonl", 65536, single_link=True)
        trace = guest_browser(browser)
        if target == STOREFRONT:
            digest = "374bb997d8d4a61aa2916ce33d1f050c1e9780ab204d1bac5c4b7885eb2dfe27"
            steps = ["/catalogsearch/result/?q=Joust", "Joust Duffle Bag", "24-MB01", ".product.attribute.sku .value"]
        else:
            xml = read_input(project / os.environ["M2T_MAGENTO_ROOT"], target, 32768, source=True, single_link=True)
            digest = hashlib.sha256(xml).hexdigest()
            steps = guest_steps(xml, name)
        install, selected = hashes.split(":")
        if (not re.fullmatch("[a-f0-9]{64}", install) or selected != ("-" if target == STOREFRONT else digest)
                or proof != dict(name=name, path=path, steps=steps, xml=digest, generated=proof["generated"])
                or not re.fullmatch("[a-f0-9]{64}", proof["generated"])):
            raise ValueError
        runtime = json.loads(os.environ["M2T_SUITE_RUNTIME"], object_pairs_hook=unique)
        if not isinstance(runtime, dict):
            raise ValueError
        result = guest_case(data, {"name": name, "class": cls, "file": path}, status)
        if result is None:
            if status != "0" or raw or len(trace) != 2:
                raise ValueError
            raise Problem("empty_selection", "No matching tests ran. Check the selected functional target.", 64)
        assertions, duration = result
        receipt = dict(execution=directory.name, job=job, target=target, status=int(status), inputs=hashes,
                       identity=cls + ":" + name, generated=proof["generated"], xml=digest,
                       runtime=runtime, executed=1, assertions=assertions,
                       native=hashlib.sha256(data).hexdigest(), events=hashlib.sha256(native).hexdigest(),
                       browser=hashlib.sha256(browser).hexdigest())
        receipt["observation"] = guest_observation(
            [json.loads(line, object_pairs_hook=unique) for line in native.splitlines()], trace, receipt, steps)
        suite = ET.Element("testsuite", tests="1", errors="0", skipped="0", failures=status, assertions=str(assertions))
        case = ET.SubElement(suite, "testcase", {"class": cls, "name": name, "assertions": str(assertions), "time": duration})
        if status == "1":
            ET.SubElement(case, "failure").text = "Functional assertion failed"
        sanitized = ET.tostring(suite, encoding="utf-8", xml_declaration=True)
        receipt["junit"] = hashlib.sha256(sanitized).hexdigest()
        with os.fdopen(os.open(directory / "functional.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
            json.dump(receipt, out)
    except (ValueError, TypeError, LookupError, RecursionError, ET.ParseError, OSError, AttributeError) as exc:
        raise Problem("invalid_report", "Functional execution failed. Check the private log.") from exc
    print(f"1 executed, {assertions} assertion" + ("s" if assertions != 1 else ""))
    if destination:
        try:
            static_export(project, destination, sanitized)
        except Problem:
            raise Problem("export_failed", "Functional JUnit export failed.", 74)


def main(action, start, *args):
    if action == "functional-report":
        return functional_report(Path(start), *args)
    if action in ("rest-report", "soap-report"):
        return api_report(Path(start), action.split("-")[0], *args)
    if action == "static-export":
        return static_export(Path(start), *args)
    if action == "static-report":
        return static_report(Path(start), *args)
    if action == "init":
        init_command(start, args)
        return
    if action == "git":
        mode, *protected = args
        config = git_mount_paths(Path(start), mode, [Path(path) for path in protected])
        fields = [config["composer_home"], config.get("composer_dir", "")]
        if mode == "push":
            fields.extend((config["ssh_identity"], config["ssh_known_hosts"]))
        print("\n".join(fields))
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
            if args and args[0] == "functional":
                inputs = functional_inputs(project, config, args[1])
            elif args and args[0] in ("rest", "soap"):
                inputs = api_inputs(project, config, *args)
            elif args and args[0] == "static":
                inputs = static_inputs(project, config, *args[1:])
            else:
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
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.modules["project"] = sys.modules[__name__]
    try:
        main(*sys.argv[1:])
    except Problem as error:
        print(f"m2t: {error.code}: {error}", file=sys.stderr)
        sys.exit(error.status)
    except (OSError, RecursionError):
        print("m2t: invalid_config: Check project paths and permissions.", file=sys.stderr)
        sys.exit(78)
