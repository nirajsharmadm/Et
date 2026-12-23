import http.client
import os
import threading
import time
from collections import deque
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from .crawler import CrawlError
from .isolated import crawl
from .process import WorkerTimeout, WorkerFailure
from .engine import PACKS, report

app = FastAPI(title="ET Regulatory Scanner", version="0.2.0")
slots = threading.BoundedSemaphore(2)
lock = threading.Lock()
requests = deque()
MAX_PER_MINUTE = int(os.environ.get("ET_GLOBAL_SCANS_PER_MINUTE", "12"))

class ScanRequest(BaseModel):
    url: str = Field(min_length=1,max_length=2048)
    type: str = Field(min_length=1,max_length=64)

@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        # Bound actual body even if Content-Length is absent.
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 4096:
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail":"Request too large."}, status_code=413)
        request._body = bytes(body)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/frameworks")
def frameworks():
    return [{"id":k,"label":p["label"],"regulator":p["regulator"],"version":p["version"],"checks":len(p["rules"])} for k,p in sorted(PACKS.items())]

@app.post("/api/scan")
def scan(data: ScanRequest):
    if data.type not in PACKS:
        raise HTTPException(400, "Select a supported framework.")
    with lock:
        now = time.monotonic()
        while requests and requests[0] <= now - 60:
            requests.popleft()
        if len(requests) >= MAX_PER_MINUTE:
            raise HTTPException(429, "Scan rate limit reached. Try again shortly.")
        if not slots.acquire(blocking=False):
            raise HTTPException(429,"Scanner is busy. Try again shortly.")
        requests.append(now)
    try:
        pages, missed = crawl(data.url)
        return report(pages, missed, data.type)
    except WorkerTimeout:
        raise HTTPException(504, "Website scan exceeded its time limit.") from None
    except WorkerFailure:
        raise HTTPException(502, "Scanner service could not complete the review.") from None
    except CrawlError as exc:
        raise HTTPException(400, str(exc)) from None
    except (OSError, http.client.HTTPException, UnicodeError):
        raise HTTPException(502, "Unable to retrieve the submitted website.") from None
    finally:
        slots.release()
