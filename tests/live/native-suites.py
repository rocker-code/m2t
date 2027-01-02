"""Run a pinned native case on an already selected disposable v1 fixture.

Use a clean disposable Docker daemon and a private HOME. The caller owns the
fixture copy, report directory and sandbox lifecycle across invocations.
"""
import argparse
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import xml.etree.ElementTree as ET


CASES = {
    "functional": ("M2tStorefrontProductTest", r"Magento\AcceptanceTest\_default\Backend\M2tStorefrontProductTestCest",
                   "M2tStorefrontProductTest"),
    "soap": ("dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php",
             r"Magento\Customer\Api\GroupRepositoryTest", "testCreateGroupSoap"),
    "rest": ("dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php",
             r"Magento\Customer\Api\GroupRepositoryTest", "testCreateGroupDuplicateGroupRest"),
    "static": ("app/code/Magento/Store/Model/StoreDimensionProvider.php",
               r"Magento\Test\Php\LiveCodeTest", "testStrictTypes"),
    "unit": ("app/code/Magento/Store/Test/Unit/Model/StoreTest.php",
             r"Magento\Store\Test\Unit\Model\StoreTest", "testSetWebsite"),
    "test": ("dev/tests/integration/testsuite/Magento/Store/Model/StoreTest.php",
             r"Magento\Store\Model\StoreTest", "testLoad"),
    "graphql": ("dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php",
                r"Magento\GraphQl\Catalog\ProductSearchTest", "testFilterProductsByDropDownCustomAttribute"),
}

GUEST_CONTROL = "app/code/M2t/Control/Test/Mftf/Test/WrongSkuTest.xml"
GUEST_XML = Path(__file__).resolve().parents[2] / "runner/bin/M2tStorefrontProductTest.xml"


def guest_control():
    data = GUEST_XML.read_bytes()
    if data.count(b"24-MB01") != 1 or data.count(b"M2tStorefrontProductTest") != 1:
        raise ValueError("unexpected guest journey")
    return data.replace(b"M2tStorefrontProductTest", b"WrongSkuTest").replace(b"24-MB01", b"WRONG-SKU")


def soap_control(contents):
    method = CASES["soap"][2].encode()
    before = b"'service' => self::SERVICE_NAME,"
    head, match, rest = contents.partition(method)
    body, end, tail = rest.partition(b"function ")
    if contents.count(method) != 1 or body.count(before) != 1:
        raise ValueError("unexpected SOAP service")
    return head + match + body.replace(before, b"'service' => 'missingGroupServiceV1',") + end + tail


def rest_control(contents):
    before = b"'Customer Group already exists.',\n                $errorData['message']"
    method = CASES["rest"][2].encode()
    if contents.count(before) != 1 or before not in contents.partition(method)[2].split(b"function ")[0]:
        raise ValueError("unexpected REST assertion")
    return contents.replace(before, before.replace(b"already exists", b"control mismatch"))


def verify(path, suite, failing, *, summary=True, guest_control=False):
    _, expected, method = CASES[suite]
    if suite == "functional" and guest_control:
        expected = expected.replace(method, "WrongSkuTest")
        method = "WrongSkuTest"
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1048576:
        raise ValueError("missing or unsafe JUnit")
    root = ET.parse(path).getroot()
    if root.tag not in ("testsuites", "testsuite") or any(
            element.tag in ("error", "skipped", "incomplete") for element in root.iter()):
        raise ValueError("unexpected report")
    cases = root.findall(".//testcase")
    count = 3 if suite == "test" else 1
    if len(cases) != count:
        raise ValueError(f"expected {count} native cases; observed {len(cases)}")
    failures = len(root.findall(".//failure"))
    if bool(failures) != failing or failures != sum(len(c.findall("failure")) for c in cases):
        raise ValueError("inconsistent failure count")
    assertions = 0
    for index, case in enumerate(cases):
        name = method if count == 1 else f"{method} with data set #{index}"
        if case.get("class") != expected or case.get("name") != name:
            raise ValueError("unexpected native class, method or dataset")
        if any(node.tag not in ("failure", "system-out", "system-err") for node in case):
            raise ValueError("unexecuted or errored native case")
        if len(case.findall("failure")) > 1 or int(case.get("assertions", "0")) <= 0:
            raise ValueError("unexpected assertion outcome")
        assertions += int(case.get("assertions"))
    if suite == "static" and failing:
        lines = (cases[0].findtext("failure") or "").splitlines()
        index = lines.index("Following files are missing strict type declaration:")
        if lines[index + 1:index + 2] != ["/app/src/" + CASES[suite][0]]:
            raise ValueError("wrong static violation")
    maximum = {"unit": 2, "test": 3, "graphql": 39, "static": 1, "rest": 6, "soap": 4,
               "functional": 1}[suite]
    if assertions > maximum or (not failing and assertions != maximum):
        raise ValueError("unexpected assertion count")
    for group in root.iter():
        if group.tag not in ("testsuite", "testsuites"):
            continue
        leaves = group.findall(".//testcase")
        totals = dict(tests=len(leaves), assertions=sum(int(c.get("assertions")) for c in leaves),
                      failures=len(group.findall(".//failure")), skipped=0, errors=0, incomplete=0)
        if not leaves or any(int(group.get(k, v)) != v for k, v in totals.items()):
            raise ValueError("inconsistent native report")
    if summary:
        print(json.dumps(dict(suite=suite, method=method, count=count, assertions=assertions,
                              failing=failing, junit=str(path))))
    return assertions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("suite", choices=CASES)
    parser.add_argument("report", type=Path)
    parser.add_argument("--sandbox-id")
    parser.add_argument("--cli", type=Path, default=Path(__file__).resolve().parents[2] / "bin/m2t")
    parser.add_argument("--fail-unit", action="store_true", help="inject and restore a known failing assertion")
    parser.add_argument("--fail-static", action="store_true", help="remove and restore one disposable declaration")
    parser.add_argument("--fail-rest", action="store_true", help="change and restore the expected JSON message")
    parser.add_argument("--fail-soap", action="store_true", help="break and restore the local WSDL selection")
    parser.add_argument("--fail-functional", action="store_true", help="assert a wrong SKU in disposable guest XML")
    parser.add_argument("--matrix", action="store_true", help="preserve native exit for compatibility checks")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    config = json.loads((root / ".m2t/config.json").read_bytes())
    store = config["magento_root"]
    if (not re.fullmatch(r"magento-2\.4\.[789]", store)
            or config["graphql"]["dump"] != f"db/{store}/dump.sql"
            or config["graphql"]["env_template"] != f".m2t/templates/{store}/env.php.template"):
        parser.error("select the three matching fixture inputs")
    if args.report.exists() or args.report.is_symlink():
        parser.error("a fresh JUnit destination is required")
    if (args.suite == "graphql") != bool(args.sandbox_id):
        parser.error("provide a dedicated sandbox ID for GraphQL only")
    relative, _, method = CASES[args.suite]
    source = root / store / relative
    contents = GUEST_XML.read_bytes() if args.suite == "functional" else source.read_bytes()
    command = [args.cli.resolve(), "--worktree", root, args.suite, "--junit", args.report]
    if args.sandbox_id:
        command.extend(["--sandbox-id", args.sandbox_id])
    if args.suite == "functional":
        command.insert(4, GUEST_CONTROL if args.fail_functional else relative)
        source = root / store / GUEST_CONTROL
    elif args.suite in ("rest", "soap"):
        command = [args.cli.resolve(), "--worktree", root, args.suite, relative, "--filter", method,
                   "--resource", "Magento_Customer::group", "--junit", args.report]
    else:
        command.append(relative)
    if args.suite not in ("static", "rest", "soap", "functional"):
        command.extend(["--filter", f"/::{method}(?: with data set #\\d+)?$/"])
    api_control = args.fail_rest or args.fail_soap or args.fail_functional
    failing = args.fail_unit or args.fail_static or api_control
    if failing:
        controls = {"unit": args.fail_unit, "static": args.fail_static, "rest": args.fail_rest, "soap": args.fail_soap,
                    "functional": args.fail_functional}
        if (sum(controls.values()) != 1 or not controls.get(args.suite)
                or source.resolve() != source or (not args.fail_functional and source.stat().st_nlink != 1)
                or (args.matrix and (args.fail_static or args.fail_soap))):
            parser.error("select only the matching disposable native file")
        pin = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
        if pin != "0216215efa40e9216d97b117c570850beca24b7b":
            parser.error("unexpected fixture revision")
        before = b"$this->assertEquals(2, $model->getWebsiteId());" if args.fail_unit else b"declare(strict_types=1);"
        replacement = before.replace(b"(2,", b"(999,") if args.fail_unit else b""
        def state():
            return subprocess.check_output(["git", "-C", root, "status", "--porcelain", "--untracked-files=all"])
        original = state()
        if (args.fail_static or api_control) and (original.strip() != b"M .m2t/config.json" or
                                 subprocess.check_output(["git", "-C", root, "branch", "--show-current"]).strip()):
            parser.error("use a fresh detached fixture with only the matrix configuration selected")
        if api_control:
            expected = contents if args.fail_functional else subprocess.check_output(
                ["git", "-C", root, "show", f"HEAD:{store}/{relative}"])
            pinned = json.loads(subprocess.check_output(["git", "-C", root, "show", "HEAD:.m2t/config.json"]))
            pinned["magento_root"] = store
            pinned["graphql"].update(dump=f"db/{store}/dump.sql",
                                     env_template=f".m2t/templates/{store}/env.php.template")
            if config != pinned or contents != expected:
                parser.error("unexpected API fixture contents")
            if args.fail_functional:
                module = root / store / "app/code/M2t"
                if module.exists() or module.is_symlink():
                    parser.error("guest control directory already exists")
                changed = guest_control()
            else:
                changed = soap_control(contents) if args.fail_soap else rest_control(contents)
        elif contents.count(before) != 1:
            parser.error("unexpected native assertion")
        else:
            changed = contents.replace(before, replacement)
    if api_control:
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        if args.fail_functional:
            module.mkdir()
            source.parent.mkdir(parents=True)
            with source.open("xb") as out:
                out.write(changed)
        elif failing:
            source.write_bytes(changed)
        if args.fail_soap:
            result = subprocess.run(command, check=False, capture_output=True)
            if (result.returncode <= 0 or result.stdout or args.report.exists()
                    or not result.stderr.startswith(b"SOAP WSDL unavailable. Check the sandbox service and permission.\n")
                    or b"cleanup incomplete" in result.stderr or b"private log available" not in result.stderr):
                raise ValueError("expected a clean local WSDL refusal")
            print("SOAP WSDL refusal verified", file=sys.stderr)
            raise SystemExit(result.returncode)
        status = subprocess.run(command, check=False).returncode
    finally:
        try:
            if failing:
                if source.read_bytes() != changed:
                    raise RuntimeError("unexpected fixture edit; preserve the worktree")
                if args.fail_functional:
                    source.unlink()
                    for parent in source.parents:
                        parent.rmdir()
                        if parent == module:
                            break
                else:
                    source.write_bytes(contents)
                if (not args.fail_functional and source.read_bytes() != contents) or state() != original:
                    raise RuntimeError("fixture restoration failed")
        finally:
            if api_control:
                signal.signal(signal.SIGTERM, previous)
    if args.matrix and status:
        raise SystemExit(status)
    if status != int(failing) or (args.matrix and failing):
        raise SystemExit(f"unexpected native CLI exit {status}")
    assertions = verify(args.report, args.suite, failing, guest_control=args.fail_functional)
    if args.fail_rest and assertions != 5:
        raise ValueError("unexpected REST failure location")


if __name__ == "__main__":
    main()
