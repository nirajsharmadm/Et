import json
import re
from pathlib import Path
from datetime import datetime, timezone

PACKS = {p.stem: json.loads(p.read_text()) for p in (Path(__file__).parent.parent / "rules").glob("*.json")}

def assess(pages, framework):
    pack = PACKS[framework]
    findings = []
    for rule in pack["rules"]:
        hits = []
        for page in pages:
            seen = set()
            for source, value in (("static-html", page.text), ("rendered-dom", page.rendered_text)):
                if value is None:
                    continue
                value = re.sub(r"\s+", " ", value)
                for pattern in rule["patterns"]:
                    match = re.search(pattern, value, re.I)
                    if match:
                        start, end = match.span()
                        excerpt = value[max(0,start-95):end+95]
                        key = (match.group(), excerpt)
                        if key not in seen:
                            hits.append({"url": page.url, "phrase": match.group(), "excerpt": excerpt, "capture": source})
                            seen.add(key)
        mode = rule["mode"]
        status = "manual-review" if mode == "manual" else ("needs-review" if hits else "not-detected") if mode == "flag" else ("observed" if hits else "not-detected")
        findings.append({**{k:v for k,v in rule.items() if k != "patterns"}, "status": status, "evidence": hits[:6]})
    return findings

def report(pages, missed, framework):
    pack = PACKS[framework]
    return {"website": pages[0].url, "framework": pack["label"], "frameworkId": framework, "ruleVersion": pack["version"], "sourceReviewed": pack["reviewed"], "scannedAt": datetime.now(timezone.utc).isoformat(), "checks": assess(pages, framework), "pages": [x.url for x in pages], "unavailable": missed, "rendering": [{"url": page.url, "status": page.render_status, "blockedRequests": page.blocked_requests} for page in pages], "disclaimer": "Preliminary signal screening only. Observed does not mean compliant; not detected does not establish a violation. Manual verification of registration, scope, applicability, amendments and full context is necessary. Static HTML is assessed; where enabled, the landing page receives limited offline JavaScript rendering. Dynamic APIs, external resources, images, PDFs and private pages are not assessed."}
