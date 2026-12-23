"""Static-first crawler with a separately bounded optional renderer."""
import os
import sys
from .crawler import CrawlError, Page, validate_url
from .process import WorkerFailure, WorkerTimeout, invoke_worker, invoke_json_worker
from .render_protocol import MAX_TEXT


def crawl(value: str):
    url = validate_url(value)
    result = invoke_worker(url)
    if result.get("error") == "crawl":
        raise CrawlError(result["detail"])
    if result.get("error") == "upstream":
        raise OSError("Upstream fetch failed.")
    try:
        pages = [Page(**page) for page in result["pages"]]
        missed = result["missed"]
        if not pages or not isinstance(missed, list):
            raise ValueError
        if os.environ.get("ET_RENDERER_SOCKET"):
            render_root(pages[0], result.get("rootHtml"))
        return pages, missed
    except (KeyError, TypeError, ValueError):
        raise WorkerFailure("Scanner worker returned an invalid response.") from None


def render_root(page: Page, html: str | None):
    """Failure of the optional renderer never discards the static report."""
    page.render_status = "unavailable"
    if not isinstance(html, str):
        return
    try:
        result = invoke_json_worker({"url": page.url, "html": html}, 18,
                                    [sys.executable, "-m", "et.render_broker"])
        text = result.get("text")
        blocked = result.get("blocked")
        if (result.get("ok") is True and isinstance(text, str) and len(text) <= MAX_TEXT
                and type(blocked) is int and 0 <= blocked <= 1_000_000):
            page.rendered_text = text
            page.blocked_requests = blocked
            page.render_status = "limited"
    except (WorkerFailure, WorkerTimeout):
        pass
