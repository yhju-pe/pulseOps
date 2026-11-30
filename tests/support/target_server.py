"""Local HTTP and TCP monitoring targets with reproducible failures.

    python tests/support/target_server.py --http-port 18080 --tcp-port 18081

HTTP routes:  / and /ok  200,  /slow  200 after SLOW_S,  /error  500,
              /hang  no answer until the server stops (causes a client timeout)

Everything listens on 127.0.0.1 only. This is test data, never a real service.
"""

import argparse
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
SLOW_S = 1.0
HANG_LIMIT_S = 30.0


def free_port() -> int:
    """A port number that nothing is listening on right now."""
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return probe.getsockname()[1]


class _Server(ThreadingHTTPServer):
    # On Windows, address reuse would let two servers silently share a port.
    allow_reuse_address = False

    def __init__(self, address, handler) -> None:
        super().__init__(address, handler)
        self.release = threading.Event()  # frees /hang requests on shutdown

    def handle_error(self, request, client_address) -> None:
        # A monitor that is killed or times out drops the connection: expected.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class _Handler(BaseHTTPRequestHandler):
    server: _Server

    def do_GET(self) -> None:  # name required by http.server
        if self.path == "/hang":
            self.server.release.wait(HANG_LIMIT_S)
            return
        if self.path == "/slow":
            time.sleep(SLOW_S)
        status = {"/": 200, "/ok": 200, "/slow": 200, "/error": 500}.get(self.path, 404)
        try:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except OSError:
            pass  # the client gave up first

    def log_message(self, format: str, *args) -> None:
        pass


class HttpTarget:
    """Can be stopped and started again on the same port."""

    def __init__(self, port: int = 0) -> None:
        self.port = port or free_port()
        self.url = f"http://{HOST}:{self.port}"
        self._server: _Server | None = None

    def start(self) -> None:
        if self._server is None:
            self._server = _Server((HOST, self.port), _Handler)
            threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.release.set()
            self._server.shutdown()
            self._server.server_close()
            self._server = None


class TcpTarget:
    """Accepts connections and closes them immediately."""

    def __init__(self, port: int = 0) -> None:
        self.port = port or free_port()
        self._listener: socket.socket | None = None

    def start(self) -> None:
        if self._listener is None:
            listener = socket.socket()
            listener.bind((HOST, self.port))
            listener.listen(128)
            self._listener = listener
            threading.Thread(target=self._accept, args=(listener,), daemon=True).start()

    @staticmethod
    def _accept(listener: socket.socket) -> None:
        # Without accept() the backlog fills up and later checks are refused.
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return  # listener closed
            connection.close()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.close()
            self._listener = None


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseOps local test targets")
    parser.add_argument("--http-port", type=int, default=18080)
    parser.add_argument("--tcp-port", type=int, default=18081)
    args = parser.parse_args()

    http, tcp = HttpTarget(args.http_port), TcpTarget(args.tcp_port)
    http.start()
    tcp.start()
    print(f"[test targets] {http.url} /ok /slow /error /hang, tcp {HOST}:{tcp.port}",
          flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        http.stop()
        tcp.stop()


if __name__ == "__main__":
    main()
