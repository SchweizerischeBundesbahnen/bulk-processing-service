"""Tests for the probe of the container healthcheck."""

import shutil
import socket
import ssl
import subprocess
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from app import healthcheck_probe

Serve = Callable[..., list[str]]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("PORT", "TLS_CERT_FILE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Iterator[Serve]:
    """Serve one status on a free port and point the probe at it. Returns the requested paths."""
    servers = []

    def start(status: int, tls: ssl.SSLContext | None = None) -> list[str]:
        paths: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                paths.append(self.path)
                self.send_response(status)
                self.end_headers()

        server = HTTPServer(("127.0.0.1", 0), Handler)
        if tls:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        monkeypatch.setenv("PORT", str(server.server_port))
        return paths

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def certificate(tmp_path: Path) -> tuple[str, ssl.SSLContext]:
    """A self-signed certificate for another host name, and a server context which presents it."""
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("openssl is not available")
    cert, key = str(tmp_path / "server.pem"), str(tmp_path / "server.key")
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=pdf.example.com", "-keyout", key, "-out", cert],
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    return cert, context


def test_healthy(serve: Serve) -> None:
    paths = serve(200)

    assert healthcheck_probe.main() == 0
    assert paths == ["/health"]


def test_https_follows_the_configured_certificate(serve: Serve, certificate: tuple[str, ssl.SSLContext], monkeypatch: pytest.MonkeyPatch) -> None:
    cert, context = certificate
    paths = serve(200, context)
    monkeypatch.setenv("TLS_CERT_FILE", f" {cert} ")

    assert healthcheck_probe.main() == 0
    assert paths == ["/health"]


def test_blank_values_count_as_unset(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    serve(200)
    monkeypatch.setenv("TLS_CERT_FILE", "   ")

    assert healthcheck_probe.main() == 0


def test_proxy_is_not_used(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    serve(200)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")

    assert healthcheck_probe.main() == 0


def test_unhealthy_status(serve: Serve, capsys: pytest.CaptureFixture[str]) -> None:
    serve(503)

    assert healthcheck_probe.main() == 1
    assert "503" in capsys.readouterr().err


def test_nothing_listens(monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        monkeypatch.setenv("PORT", str(sock.getsockname()[1]))

        assert healthcheck_probe.main() == 1


def test_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "abc")

    assert healthcheck_probe.main() == 1
