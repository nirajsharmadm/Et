"""Bounded HTML-only crawler. Every connection uses a vetted literal IP."""
import http.client
import ipaddress
import re
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

MAX_PAGES = 7
MAX_BYTES = 800_000
MAX_ATTEMPTS = 12
DISCOVERY = re.compile(r"disclos|disclaim|charter|complaint|griev|privacy|about|contact|legal|regulat|lending|partner|terms", re.I)
FALLBACKS = ("/disclaimer", "/disclosures", "/about", "/contact", "/privacy-policy", "/investor-charter", "/grievance")

class CrawlError(Exception):
    pass

@dataclass
class Page:
    url: str
    text: str
    links: list[str]
    rendered_text: str | None = None
    render_status: str = "not-requested"
    blocked_requests: int = 0

def validate_url(value: str) -> str:
    if not value or len(value) > 2048 or any(ord(c) < 33 or c == "\\" for c in value):
        raise CrawlError("Enter a valid public website URL.")
    try:
        u = urlsplit(value if "://" in value else "https://" + value)
        host = (u.hostname or "").encode("idna").decode("ascii").lower()
        if u.scheme not in ("http", "https") or u.username is not None or u.password is not None or u.port not in (None, 443 if u.scheme == "https" else 80):
            raise ValueError
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}", host):
            raise ValueError
        if host.endswith((".local", ".localhost", ".internal", ".test", ".invalid", ".example", ".onion")):
            raise ValueError
        return urlunsplit((u.scheme, host, u.path or "/", u.query, ""))
    except (ValueError, UnicodeError):
        raise CrawlError("Only public HTTP(S) domain names on standard ports are allowed.") from None

def public_address(raw: str) -> bool:
    try:
        ip = ipaddress.ip_address(raw)
        # Reject transition mechanisms; only ordinary global unicast.
        return ip.is_global and not ip.is_multicast and not ip.is_reserved and not (ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip not in ipaddress.ip_network("2000::/3")))
    except ValueError:
        return False

def resolve(host: str, port: int) -> str:
    records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = [r[4][0] for r in records]
    if not addresses or not all(public_address(a) for a in addresses):
        raise CrawlError("Destination resolves to a non-public IP address.")
    return addresses[0]

def fetch_resource(url: str, allowed: set[str], deadline: float, *,
                   content_types: set[str], max_bytes: int, redirects: bool = True) -> tuple[str, bytes, str]:
    for _ in range(4):
        url = validate_url(url)
        u = urlsplit(url)
        if u.hostname not in allowed:
            raise CrawlError("Redirect outside the submitted website was blocked.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CrawlError("Scan time limit reached.")
        port = 443 if u.scheme == "https" else 80
        ip = resolve(u.hostname, port)
        timeout = min(6, remaining)
        # Connect to the validated IP, keeping the original hostname for TLS/SNI.
        conn = http.client.HTTPSConnection(u.hostname, port, timeout=timeout, context=ssl.create_default_context()) if u.scheme == "https" else http.client.HTTPConnection(u.hostname, port, timeout=timeout)
        conn._create_connection = lambda _address, t, source_address=None: socket.create_connection((ip, port), t, source_address)
        try:
            path = u.path + ("?" + u.query if u.query else "")
            conn.request("GET", path, headers={"User-Agent": "ET-Compliance-Review/0.2", "Accept": ", ".join(sorted(content_types)), "Accept-Encoding": "identity"})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                if not redirects:
                    raise CrawlError("Asset redirects are not followed.")
                loc = response.getheader("Location")
                if not loc:
                    raise CrawlError("Redirect without location.")
                target = urljoin(url, loc)
                if u.scheme == "https" and urlsplit(target).scheme != "https":
                    raise CrawlError("HTTPS downgrade blocked.")
                url = target
                continue
            if response.status != 200:
                raise CrawlError(f"HTTP {response.status}")
            mime = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            if mime not in content_types:
                raise CrawlError("Unsupported content type.")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise CrawlError("Unsupported compressed response.")
            content = bytearray()
            while True:
                if time.monotonic() >= deadline:
                    raise CrawlError("Scan time limit reached.")
                block = response.read1(16384)
                if not block:
                    break
                content.extend(block)
                if len(content) > max_bytes:
                    raise CrawlError("Page exceeds size limit.")
            return url, bytes(content), mime
        finally:
            conn.close()
    raise CrawlError("Too many redirects.")

def fetch(url: str, allowed: set[str], deadline: float) -> tuple[str, bytes]:
    final, content, _ = fetch_resource(url, allowed, deadline,
        content_types={"text/html"}, max_bytes=MAX_BYTES)
    return final, content

def parse_page(url: str, html: bytes) -> Page:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script, style, template, noscript, svg, [hidden], [aria-hidden=true]"):
        tag.decompose()
    links = []
    for a in soup.find_all("a", href=True):
        try:
            target = validate_url(urljoin(url, a["href"]))
        except CrawlError:
            continue
        if DISCOVERY.search(a.get_text(" ", strip=True) + " " + target):
            links.append(target)
    return Page(url, re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:120_000], list(dict.fromkeys(links)))

def crawl_with_root(value: str):
    root = validate_url(value)
    host = urlsplit(root).hostname
    allowed = {host, host[4:] if host.startswith("www.") else "www." + host}
    deadline = time.monotonic() + 30
    final, content = fetch(root, allowed, deadline)
    first = parse_page(final, content)
    pages, missed, visited = [first], [], {root, final}
    pending = first.links + [urljoin(final, p) for p in FALLBACKS]
    attempts = 0
    while pending and len(pages) < MAX_PAGES and attempts < MAX_ATTEMPTS and time.monotonic() < deadline:
        url = pending.pop(0)
        if url in visited or urlsplit(url).hostname not in allowed or urlsplit(url).query:
            continue
        visited.add(url)
        attempts += 1
        try:
            final_url, raw = fetch(url, allowed, deadline)
            if final_url != url and final_url in visited:
                continue
            visited.add(final_url)
            page = parse_page(final_url, raw)
            pages.append(page)
            pending.extend(page.links)
        except (CrawlError, OSError, http.client.HTTPException) as exc:
            missed.append({"url": url, "reason": str(exc) if isinstance(exc, CrawlError) else "Connection failed"})
    return pages, missed, content

def crawl(value: str):
    pages, missed, _ = crawl_with_root(value)
    return pages, missed
