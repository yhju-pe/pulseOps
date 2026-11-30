"""Real HTTP and TCP checks.

Both functions are blocking. The IOC calls them through ``asyncio.to_thread`` so
a slow target never stalls the Channel Access server.
"""

import socket
import time
from dataclasses import dataclass

import requests

from .config import Target


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    latency_ms: float | None  # None when the check failed
    message: str


def _elapsed_ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000


def check_http(url: str, timeout_s: float) -> CheckResult:
    """GET the url. Success is a final status code below 400.

    ``stream=True`` returns as soon as the response headers arrive, so the
    latency is "time to headers" and large bodies are not downloaded.
    ``timeout`` limits connecting and each wait for data, not the whole request.
    """
    start = time.perf_counter()
    try:
        with requests.Session() as session:
            # Ignore HTTP(S)_PROXY: we want to measure the target itself.
            session.trust_env = False
            with session.get(url, timeout=timeout_s, stream=True) as response:
                latency = _elapsed_ms(start)
                code = response.status_code
    except requests.Timeout:
        return CheckResult(False, None, "timeout")
    except requests.ConnectionError:
        return CheckResult(False, None, "connection failed")
    except requests.RequestException as error:
        return CheckResult(False, None, type(error).__name__)
    if code >= 400:
        return CheckResult(False, None, f"HTTP {code}")
    return CheckResult(True, latency, f"HTTP {code}")


def check_tcp(host: str, port: int, timeout_s: float) -> CheckResult:
    """Measure the time needed to complete a TCP handshake."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            latency = _elapsed_ms(start)
    except TimeoutError:
        return CheckResult(False, None, "timeout")
    except ConnectionRefusedError:
        return CheckResult(False, None, "connection refused")
    except socket.gaierror:
        return CheckResult(False, None, "name resolution failed")
    except OSError as error:
        return CheckResult(False, None, f"socket error {error.errno}")
    return CheckResult(True, latency, "connected")


def run_check(target: Target) -> CheckResult:
    if target.kind == "http":
        return check_http(target.url, target.timeout_s)
    return check_tcp(target.host, target.port, target.timeout_s)
