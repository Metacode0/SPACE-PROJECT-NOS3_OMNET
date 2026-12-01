"""Immutable, role-scoped JSON transfers over mutually authenticated TLS."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODE = os.environ["NODE"]
ROOT = Path(os.environ.get("ASSURANCE_STORE", "/var/lib/assurance"))
CERTS = Path(os.environ.get("ASSURANCE_CERTS", "/certs"))
MAX_BYTES = 2 * 1024 * 1024
WORK = re.compile(r"WF-[a-f0-9]{32}")
# Readers and writers are identities from the client certificate.
ROUTES = {
    "dev-objects": {"package": ("test-gw rel-gw dev-api", "dev-api"),
                    "report": ("rel-gw dev-api", "dev-api"),
                    "manifest": ("rel-gw dev-api", "dev-api")},
    "test-gw": {"request": ("test-api", "dev-api"), "input": ("test-api", ""),
                "report": ("dev-api", "test-api")},
    "test-objects": {"package": ("test-api", "test-api"), "report": ("test-api", "test-api")},
    "dev-api": {"result": ("", "test-gw"), "receipt": ("", "rel-gw")},
    "rel-gw": {"offer": ("ops-api", "dev-api"), "package": ("ops-api", ""),
               "manifest": ("ops-api", ""), "report": ("ops-api", ""),
               "receipt": ("", "ops-api")},
    "ops-objects": {"package": ("ops-api", "ops-api"), "report": ("ops-api", "ops-api"),
                    "manifest": ("ops-api", "ops-api"), "observation": ("ops-api", "ops-api")},
}
KEYS = {key for routes in ROUTES.values() for key in routes} | {"approval"}


def encode(item):
    return json.dumps(item, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def kind(key):
    if re.fullmatch(r"observation-[0-9a-f]{64}", key):
        return "observation"
    return key


def path_for(work, key):
    if not WORK.fullmatch(work) or kind(key) not in KEYS:
        raise ValueError("invalid workflow or record name")
    return ROOT / work / key


def save(work, key, data):
    path = path_for(work, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, path)
                directory = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            except FileExistsError:
                if path.read_bytes() != data:
                    raise ValueError("conflicting immutable record: " + key)
        finally:
            os.unlink(tmp.name)


def read(work, key):
    return path_for(work, key).read_bytes()


def tls(server=False):
    purpose = ssl.Purpose.CLIENT_AUTH if server else ssl.Purpose.SERVER_AUTH
    ctx = ssl.create_default_context(purpose, cafile=str(CERTS / "ca.crt"))
    ctx.load_cert_chain(str(CERTS / "node.crt"), str(CERTS / "node.key"))
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def transfer(node, work, key, data=None):
    path_for(work, key)
    conn = http.client.HTTPSConnection(node, 443, timeout=20, context=tls())
    try:
        conn.request("GET" if data is None else "PUT", f"/assurance/{work}/{key}", body=data)
        res = conn.getresponse()
        body = res.read(MAX_BYTES + 1)
        if res.status != 200 or len(body) > MAX_BYTES:
            raise ValueError(f"{node}/{key}: {res.status} {body[:120]!r}")
        return body
    finally:
        conn.close()


class Handler(BaseHTTPRequestHandler):
    def answer(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def process(self):
        if not self.path.startswith("/assurance/"):
            # Existing probes and OT equipment use a plain HTTP status endpoint.
            self.answer(200, ("placeholder " + NODE).encode())
            return
        try:
            if not isinstance(self.connection, ssl.SSLSocket):
                self.answer(403, b"client certificate required")
                return
            _, _, work, key = self.path.split("/")
            path_for(work, key)
            peer = dict(pair for group in self.connection.getpeercert()["subject"] for pair in group)["commonName"]
            access = ROUTES.get(NODE, {}).get(kind(key), ("", ""))
            if peer not in access[1 if self.command == "PUT" else 0].split():
                self.answer(403, b"role denied")
                return
            if self.command == "PUT":
                length = int(self.headers["Content-Length"])
                if not 0 < length <= MAX_BYTES:
                    raise ValueError("invalid length")
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError("incomplete record")
                json.loads(data)
                save(work, key, data)
                self.answer(200, b"ok")
            else:
                self.answer(200, read(work, key))
        except FileNotFoundError:
            self.answer(404, b"record missing")
        except (KeyError, TypeError, ValueError, RecursionError) as err:
            self.answer(409, str(err).encode()[:160])

    do_GET = process
    do_PUT = process
    def do_POST(self):
        if self.path.startswith("/assurance/"):
            self.answer(405, b"use GET or PUT")
        else:
            self.process()


class Server(ThreadingHTTPServer):
    # Demultiplex legacy HTTP probes and TLS research traffic on the existing ACL port.
    def finish_request(self, sock, addr):
        sock.settimeout(20)
        if sock.recv(1, socket.MSG_PEEK) == b"\x16":
            with self.context.wrap_socket(sock, server_side=True) as secure:
                super().finish_request(secure, addr)
        else:
            super().finish_request(sock, addr)


if __name__ == "__main__":
    server = Server(("", 443), Handler)
    server.context = tls(server=True)
    server.serve_forever()
