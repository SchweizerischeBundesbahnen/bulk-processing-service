"""Probe of the container healthcheck: exits with 0 if the service answers on /health.

It follows the scheme the API server was configured with. http.client uses no proxy, so a proxy configured for the
container does not get the probe.
"""

import http.client
import os
import ssl
import sys

# The healthcheck of the image gives the probe 5 seconds
TIMEOUT_SECONDS = 4.0


def _read(name: str, default: str = "") -> str:
    """Read an environment value. app/tls.py takes a blank value as unset, and the probe has to agree with it."""
    return os.environ.get(name, default).strip()


def _connect(port: int) -> http.client.HTTPConnection:
    if not _read("TLS_CERT_FILE"):
        return http.client.HTTPConnection("localhost", port, timeout=TIMEOUT_SECONDS)
    # The callers of the service verify its certificate, not the probe: it talks to its own process over the loopback
    # interface and asks only whether that process still answers.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False  # NOSONAR
    context.verify_mode = ssl.CERT_NONE  # NOSONAR
    return http.client.HTTPSConnection("localhost", port, timeout=TIMEOUT_SECONDS, context=context)


def main() -> int:
    try:
        connection = _connect(int(_read("PORT", "9070")))
        connection.request("GET", "/health")
        status = connection.getresponse().status
    except (OSError, ValueError, http.client.HTTPException) as error:
        sys.stderr.write(f"{error}\n")
        return 1
    if status != http.HTTPStatus.OK:
        sys.stderr.write(f"The service answered {status}\n")
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
