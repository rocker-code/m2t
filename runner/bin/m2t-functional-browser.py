"""Private Chromium namespace: fixed WebDriver and storefront channels."""
import hashlib
import http.client
import http.server
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import stat
import subprocess
import threading
import time

ROOT = Path("/etc/chromium/policies/managed/io")
ORIGIN = "http://m2t.test:8080"
VERSION = "156.0.8078.149"
OPTIONS_SHA256 = "d60ea5cdd98ae6ef5d2e53f8ec251962817698cc97047c470a283a7ff938a619"
ACTIVE = threading.Event()
PROOF_LOCK = threading.Lock()


def private_files(launcher):
    # The launcher runs in a fresh 0700 tmpfs owned by the browser UID.
    directory = launcher.parent
    info = directory.lstat()
    if (launcher.name != "m2t-functional-browser.py" or info.st_uid != os.geteuid()
            or info.st_mode != stat.S_IFDIR | 0o700):
        raise ValueError("invalid browser workspace")
    for path in (launcher, directory / "m2t-functional.json"):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(fd)
            if (info.st_mode != stat.S_IFREG | 0o400 or info.st_nlink != 1
                    or info.st_uid != os.geteuid()):
                raise ValueError("invalid browser input")
            if path != launcher:
                settings = source.read(8193)
                if hashlib.sha256(settings).hexdigest() != OPTIONS_SHA256:
                    raise ValueError("invalid browser settings")
    proof = os.open(directory / "browser.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    return json.loads(settings), os.fdopen(proof, "w", buffering=1)


def record(**entry):
    with PROOF_LOCK:
        PROOF.write(json.dumps(entry) + "\n")


class Proxy(http.server.BaseHTTPRequestHandler):
    """Send one GET to the fixed peer. Never tunnel, reuse or forward authority."""
    timeout = 40

    def do_CONNECT(self):
        self.send_error(403)

    def do_GET(self):
        if (not self.path.startswith(ORIGIN + "/") or self.headers.get_all("Host") != ["m2t.test:8080"]
                or any(c in self.path for c in "\\\r\n\t #") or self.headers.get("Upgrade")):
            if ACTIVE.is_set():
                record(denied=True)
            self.send_error(403)
            return
        path = self.path[len(ORIGIN):]
        with socket.socket(socket.AF_UNIX) as channel:
            channel.settimeout(35)
            channel.connect(str(ROOT / "store"))
            cookie = self.headers.get("Cookie", "")
            if "\n" in cookie or "\r" in cookie:
                self.send_error(400)
                return
            request = (f"GET {path} HTTP/1.1\r\nHost: m2t.test:8080\r\nConnection: close\r\n"
                       f"Cookie: {cookie}\r\nUser-Agent: M2T Chromium\r\n\r\n")
            channel.sendall(request.encode("latin1"))
            response = http.client.HTTPResponse(channel)
            response.begin()
            for key, value in response.getheaders():
                if key.lower() == "x-m2t-denied" or (key.lower() == "location" and not (
                        value.startswith(ORIGIN + "/") or re.match(r"^/(?![/\\])", value))):
                    record(denied=True)
                    self.send_error(403)
                    return
            self.send_response_only(response.status)
            for key, value in response.getheaders():
                if key.lower() not in ("connection", "transfer-encoding", "refresh", "alt-svc", "link"):
                    self.send_header(key, value)
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                             "object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'")
            self.end_headers()
            while data := response.read(65536):
                self.wfile.write(data)


COMMANDS = {
    "GET": ("url", "window/handles", "source", "screenshot"),
    "POST": ("url", "element", "elements", "execute/sync", "log", "timeouts", "window/rect"),
}
ELEMENT = re.compile(r"f\.([A-F0-9]{32})\.d\.([A-F0-9]{32})\.e\.([1-9][0-9]{0,9})")
ELEMENT_COMMANDS = {
    ("GET", "displayed"): "displayed", ("GET", "text"): "text", ("GET", "name"): "name",
    ("GET", "property/href"): "property/href", ("POST", "click"): "click",
}


def driver_route(method, path, session):
    """Rebuild only commands used by readiness and the locked native suites."""
    if (method, path) == ("GET", "/status"):
        return "/status", None
    if session is None:
        if (method, path) == ("POST", "/session"):
            return "/session", None
        raise ValueError
    base = "/session/" + session
    if method == "DELETE" and path == base:
        return base, None
    for command in COMMANDS.get(method, ()):
        if path == base + "/" + command:
            return base + "/" + command, None
    prefix = base + "/element/"
    if not path.startswith(prefix):
        raise ValueError
    token, _, action = path[len(prefix):].partition("/")
    parts = ELEMENT.fullmatch(token)
    command = ELEMENT_COMMANDS.get((method, action))
    if not parts or not command:
        raise ValueError
    element = f"f.{int(parts[1], 16):032X}.d.{int(parts[2], 16):032X}.e.{int(parts[3])}"
    return prefix + element + "/" + command, element


class Driver(http.server.BaseHTTPRequestHandler):
    timeout = 45

    def forward(self):
        try:
            route, element = driver_route(self.command, self.path, self.server.session)
            size = int(self.headers.get("Content-Length", "0"))
            if (not 0 <= size <= 1048576 or self.headers.get("Transfer-Encoding")
                    or self.requestline.split()[1] != route):
                raise ValueError
        except ValueError:
            record(denied=True)
            self.send_error(400)
            return
        body = self.rfile.read(size)
        if route == "/session":
            try:
                caps, = json.loads(body)["capabilities"]["firstMatch"]
                if caps["goog:chromeOptions"] != OPTIONS or caps["browserName"] != "chrome":
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                record(denied=True)
                self.send_error(403)
                return
            # No caller-controlled vendor capabilities, replacement proxy,
            # binary, profile, extension or alternate firstMatch.
            body = json.dumps({"capabilities": {"alwaysMatch": {
                "browserName": "chrome", "goog:chromeOptions": OPTIONS}}}).encode()
        with_server = http.client.HTTPConnection("127.0.0.1", 9515, timeout=40)
        try:
            with_server.request(self.command, route, body, {"Content-Type": "application/json"})
            response = with_server.getresponse()
            data = response.read()
            if response.status == 200 and route == "/session":
                value = json.loads(data)["value"]
                caps = value["capabilities"]
                if (not re.fullmatch("[a-f0-9]{32}", value["sessionId"])
                        or caps["browserVersion"] != VERSION or caps["browserName"] != "chrome"
                        or caps["chrome"]["chromedriverVersion"].split()[0] != VERSION):
                    record(denied=True)
                    self.send_error(503)
                    return
                self.server.session = value["sessionId"]
                ACTIVE.set()
                record(session=hashlib.sha256(value["sessionId"].encode()).hexdigest(),
                       browser=caps["browserVersion"], driver=caps["chrome"]["chromedriverVersion"].split()[0],
                       name=caps["browserName"])
            if self.command == "DELETE" and response.status == 200:
                ACTIVE.clear()
                record(closed=hashlib.sha256(self.server.session.encode()).hexdigest())
                self.server.session = None
            if response.status == 200 and element and self.command == "POST":
                record(click=hashlib.sha256(self.server.session.encode()).hexdigest(),
                       element=hashlib.sha256(element.encode()).hexdigest())
            self.send_response(response.status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            with_server.close()

    do_GET = do_POST = do_DELETE = forward


class Channel(socketserver.UnixStreamServer):
    # Serialize session creation, commands and deletion for this one job.
    session = None

    def get_request(self):
        conn, _ = super().get_request()
        return conn, ("127.0.0.1", 0)


if __name__ == "__main__":
    OPTIONS, PROOF = private_files(Path(__file__))
    for tool in ("chromium", "chromedriver"):
        if subprocess.check_output([tool, "--version"], timeout=5).decode().split()[1] != VERSION:
            raise SystemExit(69)
    proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 8888), Proxy)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    with subprocess.Popen(["chromedriver", "--port=9515", "--allowed-ips=127.0.0.1"]) as driver:
        for _ in range(80):
            try:
                probe = http.client.HTTPConnection("127.0.0.1", 9515, timeout=1)
                probe.request("GET", "/status")
                if json.loads(probe.getresponse().read())["value"]["ready"] is True:
                    break
            except OSError:
                time.sleep(.1)
        else:
            driver.kill()
            raise SystemExit(69)
        Channel(str(ROOT / "driver"), Driver).serve_forever()
