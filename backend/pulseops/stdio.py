"""One JSON object per line between the Electron main process and Python.

stdout carries only protocol messages. File descriptor 1 is redirected to stderr
so that a stray print or a library log handler cannot corrupt the stream.
"""

import io
import json
import os
import sys
import threading
from collections.abc import Callable

Emit = Callable[[dict], None]


def claim_stdout() -> Emit:
    """Reserve the real stdout for messages. Call before anything logs."""
    channel = io.TextIOWrapper(os.fdopen(os.dup(1), "wb"), encoding="utf-8",
                               newline="\n")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    lock = threading.Lock()  # messages are sent from several threads

    def emit(message: dict) -> None:
        with lock:
            channel.write(json.dumps(message, ensure_ascii=False) + "\n")
            channel.flush()

    return emit


def read_requests(on_request: Callable[[dict], None],
                  on_end: Callable[[], None]) -> None:
    """Read requests on a daemon thread. ``on_end`` runs when stdin closes, which
    also happens when the parent process dies: the child must then exit."""

    def run() -> None:
        for line in sys.stdin.buffer:
            try:
                request = json.loads(line.decode("utf-8"))
                if not isinstance(request, dict):
                    raise ValueError("request must be an object")
            except (UnicodeDecodeError, ValueError) as error:
                print(f"ignored request: {error}", file=sys.stderr, flush=True)
                continue
            on_request(request)
        on_end()

    threading.Thread(target=run, daemon=True).start()
