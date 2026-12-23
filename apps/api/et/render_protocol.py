"""Bounded length-prefix protocol, shared by the broker and offline renderer."""
import json
import socket
import struct

MAX_REQUEST = 3_000_000
MAX_RESPONSE = 1_500_000
MAX_TEXT = 120_000
MAX_ASSETS = 12
MAX_ASSET_BYTES = 180_000
MAX_ASSET_TOTAL = 1_000_000
MAX_HTML = 800_000


def read_exact(conn: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        part = conn.recv(min(size - len(data), 65536))
        if not part:
            raise ValueError("Incomplete renderer frame")
        data.extend(part)
    return bytes(data)


def receive(conn: socket.socket, max_size: int) -> dict:
    size, = struct.unpack("!I", read_exact(conn, 4))
    if not 0 < size <= max_size:
        raise ValueError("Renderer frame exceeds limit")
    payload = json.loads(read_exact(conn, size))
    if not isinstance(payload, dict):
        raise ValueError("Invalid renderer payload")
    return payload


def send(conn: socket.socket, payload: dict, max_size: int) -> None:
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode()
    if not 0 < len(raw) <= max_size:
        raise ValueError("Renderer frame exceeds limit")
    conn.sendall(struct.pack("!I", len(raw)) + raw)
