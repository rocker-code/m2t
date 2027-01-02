"""Private Chromium namespace: fixed WebDriver and storefront channels."""
import hashlib
import http.client
import http.server
import json
from pathlib import Path
import re
import socket
import socketserver
import subprocess
import threading
import time

ROOT = Path("/etc/chromium/policies/managed/io")
ORIGIN = "http://m2t.test:8080"
VERSION = "156.0.8078.149"
PROOF = Path("/tmp/browser.jsonl")
ACTIVE = threading.Event()


def record(**entry):
    with PROOF.open("a") as out:
        out.write(json.dumps(entry) + "\n")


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
                if key.lower() == "location" and not (
                        value.startswith(ORIGIN + "/") or re.match(r"^/(?![/\\])", value)):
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


class Driver(http.server.BaseHTTPRequestHandler):
    timeout = 45

    def forward(self):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 <= size <= 1048576 or not re.fullmatch(r"/(?:session|status)(?:/[A-Za-z0-9_./-]+)?", self.path):
            self.send_error(400)
            return
        body = self.rfile.read(size)
        if self.path == "/session":
            caps, = json.loads(body)["capabilities"]["firstMatch"]
            if caps["goog:chromeOptions"] != OPTIONS or caps["browserName"] != "chrome":
                record(denied=True)
                self.send_error(403)
                return
            # No caller-controlled vendor capabilities, replacement proxy,
            # binary, profile, extension or alternate firstMatch.
            body = json.dumps({"capabilities": {"alwaysMatch": {
                "browserName": "chrome", "goog:chromeOptions": OPTIONS}}}).encode()
        with_server = http.client.HTTPConnection("127.0.0.1", 9515, timeout=40)
        try:
            with_server.request(self.command, self.path, body, {"Content-Type": "application/json"})
            response = with_server.getresponse()
            data = response.read()
            if response.status == 200 and self.path == "/session":
                value = json.loads(data)["value"]
                caps = value["capabilities"]
                if (caps["browserVersion"] != VERSION or caps["browserName"] != "chrome"
                        or caps["chrome"]["chromedriverVersion"].split()[0] != VERSION):
                    record(denied=True)
                    self.send_error(503)
                    return
                ACTIVE.set()
                record(session=hashlib.sha256(value["sessionId"].encode()).hexdigest(),
                       browser=caps["browserVersion"], driver=caps["chrome"]["chromedriverVersion"].split()[0],
                       name=caps["browserName"])
            if self.command == "DELETE" and response.status == 200 and re.fullmatch(r"/session/[^/]+", self.path):
                ACTIVE.clear()
                record(closed=hashlib.sha256(self.path.split("/")[2].encode()).hexdigest())
            if response.status == 200 and re.fullmatch(r"/session/[^/]+/element/[^/]+/click", self.path):
                record(click=hashlib.sha256(self.path.split("/")[2].encode()).hexdigest())
            self.send_response(response.status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            with_server.close()

    do_GET = do_POST = do_DELETE = forward


class Channel(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def get_request(self):
        conn, _ = super().get_request()
        return conn, ("127.0.0.1", 0)


if __name__ == "__main__":
    OPTIONS = json.loads(Path("/tmp/m2t-functional.json").read_bytes())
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
