"""Offline Magento compatibility policy shared by host and release tooling."""
import json
import operator
from pathlib import Path
import re

import project


POLICY = Path(__file__).with_suffix(".json")
SERVICES = {"db", "search", "amqp", "cache"}
NUMBER = r"(?:0|[1-9][0-9]*)"
BASE = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
VERSION = rf"{BASE}(?:-p[1-9][0-9]*)?"
MATRIX_GUIDANCE = "Restore the reviewed M2T compatibility.json and matching resolver."
PRODUCTS = {"magento/product-community-edition", "magento/product-enterprise-edition"}
COMPARE = {"": operator.eq, "=": operator.eq, "==": operator.eq, "!=": operator.ne,
           ">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


def reject_constant(_):
    raise ValueError


def document(data):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=project.unique,
                       parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise ValueError
    return value


def require(condition):
    if not condition:
        raise ValueError


def matrix(data):
    """Validate every row before exposing the index of supported bases."""
    try:
        policy = document(data)
        require(policy.keys() == {"schema", "revision", "variants", "profiles"})
        require(type(policy["schema"]) is int and policy["schema"] == 2)
        require(type(policy["revision"]) is int and policy["revision"] == 2)
        variants = policy["variants"]
        require(isinstance(variants, dict) and variants.keys() == SERVICES | {"runner", "composer"})
        ids = set()
        for inventory in variants.values():
            require(isinstance(inventory, dict) and inventory)
            for name, version in inventory.items():
                require(re.fullmatch("[a-z][a-z0-9]*", name) and name not in ids)
                require(re.fullmatch(rf"{NUMBER}(?:\.{NUMBER})*", version))
                ids.add(name)

        index = {}
        require(isinstance(policy["profiles"], list) and policy["profiles"])
        for row in policy["profiles"]:
            require(isinstance(row, dict) and row.keys() == {
                "id", "base", "fixture", "runner", "composer", "services"})
            name = row["id"]
            require(re.fullmatch("[a-z][a-z0-9]*", name) and name not in ids)
            ids.add(name)
            require(isinstance(row["services"], dict) and row["services"].keys() == SERVICES)
            for kind in variants:
                ref = row["services"][kind] if kind in SERVICES else row[kind]
                require(ref in variants[kind])
            base = row["base"]
            require(re.fullmatch(BASE, base) and base not in index)
            require(re.fullmatch(VERSION, row["fixture"]) and row["fixture"].partition("-p")[0] == base)
            index[base] = dict(schema=policy["schema"], revision=policy["revision"],
                               profile=name, runner=row["runner"], services=row["services"].copy())
        return index
    except (ValueError, TypeError, RecursionError):
        raise project.Problem("invalid_matrix", MATRIX_GUIDANCE) from None


def metadata(root, app, filename):
    path = str(Path(app) / filename)
    try:
        if filename == "composer.lock" and not project.present(root, path):
            return {"packages": []}
        return document(project.read_input(root, path, project.MAX_INPUT))
    except (project.Problem, OSError, ValueError, RecursionError):
        raise project.Problem("invalid_metadata", f"Check {filename}: use regular UTF-8 JSON within 2 MiB.") from None


def locked_versions(lock):
    products = {}
    try:
        for packages in (lock.get("packages"), lock.get("packages-dev", [])):
            require(isinstance(packages, list))
            for package in packages:
                require(isinstance(package, dict))
                name = package.get("name")
                require(isinstance(name, str) and name)
                if name in PRODUCTS:
                    require(name not in products and re.fullmatch(VERSION, package.get("version")))
                    products[name] = package["version"]
    except (ValueError, TypeError):
        raise project.Problem("invalid_metadata", "Check composer.lock packages and exact product versions.") from None
    return list(products.values())


def numeric(version):
    base, _, patch = version.partition("-p")
    parts = [int(n) for n in base.split(".")]
    # Canonical patches have no leading zeros. Compare even long suffixes without int conversion.
    return tuple(parts + [0] * (3 - len(parts)) + [len(patch), patch])


def matches_term(candidate, term):
    if term == "*":
        return True
    if re.fullmatch(rf"{NUMBER}(?:\.{NUMBER})?\.\*", term):
        prefix = tuple(map(int, term.split(".")[:-1]))
        return candidate[:len(prefix)] == prefix
    match = re.fullmatch(rf"(>=|<=|==|!=|[=<>~^])?({VERSION}|{NUMBER}(?:\.{NUMBER})?)", term)
    require(match)
    op, value = match.groups("")
    lower = numeric(value)
    if op in COMPARE:
        require(op not in ("", "=", "==") or re.fullmatch(VERSION, value))
        return COMPARE[op](candidate, lower)
    # Tilde holds the minor for full triples. Caret holds the first
    # nonzero component, up to the precision supplied by the requirement.
    precision = value.count(".") + 1
    if op == "~":
        fixed = 2 if precision == 3 else 1
    else:
        fixed = next((i + 1 for i in range(precision) if lower[i]), precision)
    return candidate >= lower and candidate[:fixed] == lower[:fixed]


def satisfies(candidate, constraint):
    # Evaluate every branch: an unsupported alternative invalidates the input.
    results = []
    for branch in re.split(r"\|\|?", constraint):
        branch = re.sub(r"([=<>!~^])\s+(?=[0-9])", r"\1", branch.strip())
        terms = re.split(r"\s*,\s*|\s+", branch)
        results.append(all([matches_term(candidate, term) for term in terms]))
    return any(results)


def resolve(start):
    try:
        root, initialized = project.locate(start)
        app = project.resolve(root, initialized)["magento_root"]
    except (OSError, RecursionError, ValueError):
        raise project.Problem("invalid_config", "Check project paths and permissions.") from None
    return resolve_root(root, app)


def resolve_root(root, app):
    """Resolve an application already selected by project.resolve."""
    manifest = metadata(root, app, "composer.json")
    pins = locked_versions(metadata(root, app, "composer.lock"))
    try:
        require(isinstance(manifest.get("name", ""), str))
        if manifest.get("name") == "magento/magento2ce" and "version" in manifest:
            require(re.fullmatch(VERSION, manifest["version"]))
            pins.append(manifest["version"])
        requirements = manifest.get("require", {})
        require(isinstance(requirements, dict))
        constraints = []
        for name in PRODUCTS & requirements.keys():
            value = requirements[name].strip() if isinstance(requirements[name], str) else ""
            require(0 < len(value) <= 1024)
            constraints.append(value)
            exact = re.fullmatch(rf"(?:==?\s*)?({VERSION})", value)
            if exact:
                pins.append(exact[1])
        candidate = numeric(pins[0] if pins else "0.0.0")
        matches = [satisfies(candidate, value) for value in constraints]
    except (TypeError, ValueError):
        raise project.Problem("invalid_metadata", "Check composer.json source version and product requirements.") from None

    if not pins:
        raise project.Problem("ambiguous_version", "Provide an exact Magento source or product version in composer.json or composer.lock.")
    version = pins[0]
    if len(set(pins)) != 1 or not all(matches):
        raise project.Problem("conflicting_version", "Reconcile Magento versions in composer.json and composer.lock.")
    try:
        index = matrix(project.read_input(POLICY.parent, POLICY.name, project.MAX_INPUT))
    except (OSError, project.Problem):
        raise project.Problem("invalid_matrix", MATRIX_GUIDANCE) from None
    base = version.partition("-p")[0]
    if base not in index:
        raise project.Problem("unsupported_version", "Check the supported Magento bases in M2T compatibility.json.")
    return dict(index[base], magento=version)
