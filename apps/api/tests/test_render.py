import base64
import socket
import struct
import time

import pytest

from et.crawler import CrawlError, Page
from et.engine import assess, report
from et.isolated import render_root
from et.process import WorkerTimeout, WorkerFailure
from et.render_broker import bundle
from et.render_protocol import receive, send, MAX_REQUEST, MAX_ASSETS


def test_bundle_prefetches_only_same_origin_declared_assets(monkeypatch):
    fetched = []
    def fetch(url, allowed, deadline, **kwargs):
        fetched.append((url, allowed, kwargs))
        return url, b"fixture", next(iter(kwargs["content_types"]))
    monkeypatch.setattr("et.render_broker.fetch_resource", fetch)
    html = b"""<script src="/app.js"></script><script src="https://cdn.example.com/js"></script>
    <script src="http://example.com/downgrade.js"></script><script src="http://127.0.0.1/secret"></script>
    <link rel="stylesheet" href="/theme.css"><img src="/image.png"><script src="/app.js"></script>"""
    result = bundle("https://example.com/", html, time.monotonic() + 5)
    assert set(result["assets"]) == {"https://example.com/app.js", "https://example.com/theme.css"}
    assert all(allowed == {"example.com"} and not kw["redirects"] for _,allowed,kw in fetched)
    assert len(fetched) == 2


def test_bundle_bounds_attempts_and_rejects_failures(monkeypatch):
    attempts = []
    def blocked(url, allowed, deadline, **kwargs):
        attempts.append(url)
        raise CrawlError("Destination blocked")
    monkeypatch.setattr("et.render_broker.fetch_resource", blocked)
    html = "".join(f'<script src="/asset{i}.js"></script>' for i in range(40)).encode()
    assert bundle("https://example.com/", html, time.monotonic() + 5)["assets"] == {}
    assert len(attempts) == MAX_ASSETS


def test_cross_origin_base_does_not_prefetch(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("cross-origin bundle asset fetched")
    monkeypatch.setattr("et.render_broker.fetch_resource", fail)
    html = b'<base href="https://other.example.com/"><script src="app.js"></script>'
    assert bundle("https://example.com/", html, time.monotonic()+5)["assets"] == {}


def test_frame_roundtrip():
    left, right = socket.socketpair()
    with left, right:
        send(left, {"ok": True, "text": "ARN-123456"}, 100)
        assert receive(right, 100)["ok"] is True


def test_oversize_frame_rejected_without_reading_body():
    left, right = socket.socketpair()
    with left, right:
        left.sendall(struct.pack("!I", MAX_REQUEST+1))
        with pytest.raises(ValueError):
            receive(right, MAX_REQUEST)


@pytest.mark.parametrize("failure", [WorkerTimeout(), WorkerFailure()])
def test_renderer_failure_preserves_static_page(monkeypatch, failure):
    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr("et.isolated.invoke_json_worker", fail)
    page = Page("https://example.com/", "ARN-12345", [])
    render_root(page, "fixture")
    assert page.render_status == "unavailable"
    assert page.text == "ARN-12345"


def test_rendered_evidence_has_provenance(monkeypatch):
    monkeypatch.setattr("et.isolated.invoke_json_worker", lambda *a,**k: {
        "ok": True, "text": "ARN-12345. AMFI-registered Mutual Fund Distributor.", "blocked": 1})
    page = Page("https://example.com/", "ARN-12345", [])
    render_root(page, base64.b64encode(b"<html></html>").decode())
    data = report([page], [], "mfd")
    assert data["rendering"][0]["status"] == "limited"
    findings = {c["id"]: c for c in data["checks"]}
    assert findings["MFD-01"]["evidence"][0]["capture"] == "static-html"
    assert findings["MFD-02"]["evidence"][0]["capture"] == "rendered-dom"


def test_render_response_validation(monkeypatch):
    monkeypatch.setattr("et.isolated.invoke_json_worker", lambda *a,**k: {
        "ok": True, "text": ["not text"], "blocked": 0})
    page = Page("https://example.com/", "Static", [])
    render_root(page, "fixture")
    assert page.render_status == "unavailable"
    assert page.rendered_text is None


def test_duplicate_capture_not_reported_twice():
    page = Page("https://example.com/", "ARN-12345", [], rendered_text="ARN-12345")
    findings = {c["id"]: c for c in assess([page], "mfd")}
    assert len(findings["MFD-01"]["evidence"]) == 1
