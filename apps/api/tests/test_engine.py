import pytest
from et.crawler import Page, CrawlError, validate_url, public_address, parse_page, resolve
from et.engine import PACKS, assess, report
from fastapi.testclient import TestClient
from et.main import app

@pytest.mark.parametrize("url",["http://localhost","http://127.0.0.1","http://[::1]","https://user:pw@example.com","http://example.com:8080","file:///etc/passwd","http://169.254.169.254","https://example.local","http://2130706433"])
def test_reject_url(url):
    with pytest.raises(CrawlError): validate_url(url)

@pytest.mark.parametrize("ip",["127.0.0.1","169.254.169.254","10.0.0.1","100.64.0.1","0.0.0.0","::1","::ffff:127.0.0.1","fe80::1","fc00::1","2002:7f00:1::","224.0.0.1"])
def test_reject_ip(ip): assert not public_address(ip)

def test_dns_rebinding_mixed_answer(monkeypatch):
    monkeypatch.setattr("socket.getaddrinfo",lambda *a,**kw:[(2,1,6,"",("8.8.8.8",443)),(2,1,6,"",("127.0.0.1",443))])
    with pytest.raises(CrawlError): resolve("example.com",443)

def test_parse_links_and_exclude_scripts():
    p=parse_page("https://example.org/",b'<script>Guaranteed return</script><a href="/legal/disclosures.html">Disclosures</a><p>ARN-12345</p>')
    assert "Guaranteed" not in p.text
    assert p.links==["https://example.org/legal/disclosures.html"]

def test_mfd_evidence():
    p=Page("https://example.org","ARN-12345. AMFI-registered Mutual Fund Distributor. Guaranteed returns.",[])
    result={c["id"]:c for c in assess([p],"mfd")}
    assert result["MFD-01"]["status"]=="observed"
    assert result["MFD-05"]["status"]=="needs-review"
    assert "Guaranteed returns" in result["MFD-05"]["evidence"][0]["excerpt"]

def test_catalog_integrity():
    assert len(PACKS)==7
    ids=[]
    for name,pack in PACKS.items():
        assert pack["version"] and pack["reviewed"]
        for r in pack["rules"]:
            assert r["source"].startswith("https://")
            ids.append(r["id"])
        assert assess([Page("https://example.org","",[])],name)
    assert len(ids)==len(set(ids))

def test_scan_api(monkeypatch):
    monkeypatch.setattr("et.main.crawl",lambda u:([Page("https://example.org","ARN-12345",[])],[]))
    with TestClient(app) as client:
        assert client.get("/health").json()=={"status":"ok"}
        assert len(client.get("/api/frameworks").json())==7
        response=client.post("/api/scan",json={"url":"example.org","type":"mfd"})
        assert response.status_code==200,response.text
        assert response.json()["ruleVersion"]
        assert client.post("/api/scan",json={"url":"example.org","type":"invalid"}).status_code==400
        assert client.post("/api/scan",content=b"x"*4097).status_code==413


def test_scan_worker_timeout(monkeypatch):
    from et.process import WorkerTimeout
    def timeout(_url):
        raise WorkerTimeout()
    monkeypatch.setattr("et.main.crawl", timeout)
    with TestClient(app) as client:
        response = client.post("/api/scan", json={"url":"example.org","type":"mfd"})
    assert response.status_code == 504


def test_scan_worker_failure(monkeypatch):
    from et.process import WorkerFailure
    def failed(_url):
        raise WorkerFailure("do not expose subprocess details")
    monkeypatch.setattr("et.main.crawl", failed)
    with TestClient(app) as client:
        response = client.post("/api/scan", json={"url":"example.org","type":"mfd"})
    assert response.status_code == 502
    assert "subprocess details" not in response.text
