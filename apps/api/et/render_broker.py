"""Prefetch a bounded offline bundle via the existing pinned-IP fetcher.

No browser-originated requests ever reach this broker.
"""
import base64
import http.client
import json
import os
import socket
import sys
import time
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .crawler import CrawlError, fetch_resource, validate_url
from .render_protocol import (
    MAX_REQUEST, MAX_RESPONSE, MAX_ASSETS, MAX_ASSET_BYTES, MAX_ASSET_TOTAL,
    MAX_HTML, receive, send,
)

SCRIPT_TYPES = {"application/javascript", "text/javascript", "application/ecmascript", "text/ecmascript"}
STYLE_TYPES = {"text/css"}


def origin(url: str) -> tuple[str, str | None]:
    parsed = urlsplit(url)
    return parsed.scheme, parsed.hostname


def bundle(url: str, html: bytes, deadline: float) -> dict:
    url = validate_url(url)
    if len(html) > MAX_HTML:
        raise ValueError("Root HTML exceeds limit")
    soup = BeautifulSoup(html, "html.parser")
    base = soup.find("base", href=True)
    base_url = urljoin(url, base["href"]) if base else url
    assets = {}
    total = attempts = 0
    for tag in soup.select("script[src], link[rel~=stylesheet][href]"):
        if attempts >= MAX_ASSETS or total >= MAX_ASSET_TOTAL or time.monotonic() >= deadline:
            break
        try:
            target = validate_url(urljoin(base_url, tag.get("src") or tag.get("href") or ""))
        except CrawlError:
            continue
        if origin(target) != origin(url) or target == url or target in assets:
            continue
        attempts += 1
        try:
            _, raw, mime = fetch_resource(target, {urlsplit(url).hostname}, deadline,
                content_types=SCRIPT_TYPES if tag.name == "script" else STYLE_TYPES,
                max_bytes=min(MAX_ASSET_BYTES, MAX_ASSET_TOTAL - total), redirects=False)
        except (CrawlError, OSError, http.client.HTTPException, UnicodeError):
            continue
        total += len(raw)
        assets[target] = {"contentType": mime, "body": base64.b64encode(raw).decode("ascii")}
    return {"url": url, "html": base64.b64encode(html).decode("ascii"), "assets": assets}


def main():
    data = json.load(sys.stdin)
    try:
        payload = bundle(data["url"], base64.b64decode(data["html"], validate=True), time.monotonic() + 5)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(12)
            conn.connect(os.environ["ET_RENDERER_SOCKET"])
            send(conn, payload, MAX_REQUEST)
            result = receive(conn, MAX_RESPONSE)
    except (ValueError, OSError, KeyError, TypeError, CrawlError):
        result = {"ok": False}
    json.dump(result, sys.stdout, ensure_ascii=True)


if __name__ == "__main__":
    main()
