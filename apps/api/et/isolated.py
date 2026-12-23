"""API-facing crawler adapter. Rendering is deliberately not enabled."""
from .crawler import CrawlError, Page, validate_url
from .process import WorkerFailure, invoke_worker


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
        return pages, missed
    except (KeyError, TypeError, ValueError):
        raise WorkerFailure("Scanner worker returned an invalid response.") from None
