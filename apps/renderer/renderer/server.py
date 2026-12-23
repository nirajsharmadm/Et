"""Single-job Unix socket service. No TCP listener and no outbound connection."""
import json
import os
import signal
import socket
import subprocess
import sys

from et.render_protocol import MAX_REQUEST, MAX_RESPONSE, receive, send

SOCKET = "/run/et-render/renderer.sock"


def handle(conn: socket.socket) -> bool:
    """False after a wedged browser; the container must restart to reap descendants."""
    conn.settimeout(3)
    try:
        payload = receive(conn, MAX_REQUEST)
    except (OSError, ValueError):
        return True
    proc = subprocess.Popen([sys.executable, "-m", "renderer.browser"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            start_new_session=True)
    healthy = True
    try:
        out, _ = proc.communicate(json.dumps(payload).encode(), timeout=10)
        result = json.loads(out) if proc.returncode == 0 and len(out) <= MAX_RESPONSE else {"ok": False}
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        result, healthy = {"ok": False}, False
    except (ValueError, OSError):
        result = {"ok": False}
    try:
        send(conn, result if isinstance(result, dict) else {"ok": False}, MAX_RESPONSE)
    except (OSError, ValueError):
        pass
    return healthy


def main():
    os.umask(0o077)
    try:
        os.unlink(SOCKET)
    except FileNotFoundError:
        pass
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(SOCKET)
        server.listen(2)
        while True:
            conn, _ = server.accept()
            with conn:
                if not handle(conn):
                    sys.exit(1)


if __name__ == "__main__":
    main()
