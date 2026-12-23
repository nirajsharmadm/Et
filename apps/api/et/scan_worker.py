"""Private subprocess protocol for the existing IP-pinned static crawler."""
import http.client
import json
import sys
from dataclasses import asdict

from .crawler import CrawlError, crawl


def main():
    request = json.load(sys.stdin)
    try:
        pages, missed = crawl(request["url"])
        result = {"pages": [asdict(page) for page in pages], "missed": missed}
    except CrawlError as exc:
        result = {"error": "crawl", "detail": str(exc)}
    except (OSError, http.client.HTTPException, UnicodeError):
        result = {"error": "upstream"}
    json.dump(result, sys.stdout, ensure_ascii=True)


if __name__ == "__main__":
    main()
