"""Container acceptance fixture, run from the API container (trusted data only)."""
import base64
import os
import socket
from et.render_protocol import MAX_REQUEST, MAX_RESPONSE, receive, send


def b64(value: str) -> str:
    return base64.b64encode(value.encode()).decode()


payload = {
    "url": "https://example.com/",
    "html": b64("""<!doctype html><html><body><p>Static signal</p>
        <script src="/app.js"></script>
        <script src="https://outside.example.com/blocked.js"></script>
        <script>fetch('http://127.0.0.1:8000/health').then(()=>document.body.append('EGRESS FAILED')).catch(()=>document.body.append('EGRESS BLOCKED'));</script>
        </body></html>"""),
    "assets": {"https://example.com/app.js": {
        "contentType": "application/javascript",
        "body": b64("document.body.append('Rendered ARN-123456');"),
    }},
}
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
    conn.settimeout(15)
    conn.connect(os.environ["ET_RENDERER_SOCKET"])
    send(conn, payload, MAX_REQUEST)
    result = receive(conn, MAX_RESPONSE)
assert result.get("ok") is True, result
assert "Rendered ARN-123456" in result["text"], result
assert "Static signal" in result["text"], result
assert "EGRESS FAILED" not in result["text"], result
assert "EGRESS BLOCKED" in result["text"], result
print("PASS: sandboxed renderer executed bundled JavaScript and blocked network fetch.")
