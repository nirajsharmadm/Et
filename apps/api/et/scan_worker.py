"""Private subprocess protocol for the existing IP-pinned static crawler."""
import base64
import http.client
import os
import json
import sys
from dataclasses import asdict

from .crawler import CrawlError, crawl_with_root


def main():
    request = json.load(sys.stdin)
    try:
        pages, missed, root_html = crawl_with_root(request["url"])
        result = {"pages": [asdict(page) for page in pages], "missed": missed}
        if os.environ.get("ET_RENDERER_SOCKET"):
            result["rootHtml"] = base64.b64encode(root_html).decode("ascii")
    except CrawlError as exc:
        result = {"error": "crawl", "detail": str(exc)}
    except (OSError, http.client.HTTPException, UnicodeError):
        result = {"error": "upstream"}
    json.dump(result, sys.stdout, ensure_ascii=True)


if __name__ == "__main__":
    main()
