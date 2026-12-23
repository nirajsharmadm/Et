"""Playwright renderer with no real network fetches; serve only bundle entries."""
import base64
import json
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from et.render_protocol import MAX_HTML, MAX_TEXT, MAX_ASSETS, MAX_ASSET_BYTES, MAX_ASSET_TOTAL

MIMES = {"application/javascript", "text/javascript", "application/ecmascript", "text/ecmascript", "text/css"}
CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "base-uri 'self'; form-action 'none'; frame-src 'none'; object-src 'none'; "
       "connect-src 'none'; worker-src 'none'")


def decode(payload: dict):
    url = payload["url"]
    origin = urlsplit(url)
    if origin.scheme not in ("http", "https") or not origin.hostname or origin.username or origin.password:
        raise ValueError("Invalid document URL")
    html = base64.b64decode(payload["html"], validate=True)
    if len(html) > MAX_HTML:
        raise ValueError("HTML too large")
    assets = payload["assets"]
    if not isinstance(assets, dict) or len(assets) > MAX_ASSETS:
        raise ValueError("Invalid asset map")
    decoded = {}
    total = 0
    for key, asset in assets.items():
        parsed = urlsplit(key)
        if (parsed.scheme, parsed.netloc) != (origin.scheme, origin.netloc) or key == url:
            raise ValueError("Cross-origin asset")
        mime = asset["contentType"]
        body = base64.b64decode(asset["body"], validate=True)
        total += len(body)
        if mime not in MIMES or len(body) > MAX_ASSET_BYTES or total > MAX_ASSET_TOTAL:
            raise ValueError("Invalid asset")
        decoded[key] = (mime, body)
    return url, html, decoded


def render(payload: dict) -> dict:
    url, html, assets = decode(payload)
    blocked = 0
    document_served = False
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(chromium_sandbox=True, timeout=3500)
        except Exception as exc:
            # Launch precedes page navigation, so these diagnostics contain no website content.
            print(f"Chromium launch failed: {str(exc)[:4000]}", file=sys.stderr)
            raise
        try:
            context = browser.new_context(service_workers="block", accept_downloads=False)
            page = context.new_page()
            def route_request(route):
                nonlocal blocked, document_served
                request = route.request
                if (not document_served and request.url == url and request.method == "GET"
                        and request.is_navigation_request() and request.frame == page.main_frame):
                    document_served = True
                    route.fulfill(status=200, body=html, headers={
                        "content-type": "text/html",
                        "content-security-policy": CSP,
                        "x-content-type-options": "nosniff",
                    })
                elif (request.method == "GET" and request.url in assets
                        and request.resource_type in ("script", "stylesheet")):
                    mime, body = assets[request.url]
                    route.fulfill(status=200, body=body, headers={"content-type": mime,
                                  "x-content-type-options": "nosniff"})
                else:
                    blocked = min(blocked + 1, 1_000_000)
                    route.abort()
            context.route("**/*", route_request)
            context.route_web_socket("**/*", lambda ws: ws.close())
            page.goto(url, wait_until="domcontentloaded", timeout=5000)
            page.wait_for_timeout(350)
            if not document_served or page.url != url:
                return {"ok": False}
            text = page.locator("body").inner_text(timeout=1000)
            return {"ok": True, "text": text[:MAX_TEXT], "blocked": blocked}
        finally:
            browser.close()


def main():
    try:
        result = render(json.load(sys.stdin))
    except Exception as exc:
        reason = "sandbox/browser launch" if any(x in str(exc).lower() for x in ("sandbox", "namespace", "launch")) else "render operation"
        print(f"Renderer failed during {reason}: {type(exc).__name__}", file=sys.stderr)
        result = {"ok": False}
    json.dump(result, sys.stdout, ensure_ascii=True)


if __name__ == "__main__":
    main()
