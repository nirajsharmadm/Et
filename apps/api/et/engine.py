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
            for pattern in rule["patterns"]:
                match = re.search(pattern, page.text, re.I)
                if match:
                    start, end = match.span()
                    hits.append({"url": page.url, "phrase": match.group(), "excerpt": page.text[max(0,start-95):end+95]})
        mode = rule["mode"]
        status = "manual-review" if mode == "manual" else ("needs-review" if hits else "not-detected") if mode == "flag" else ("observed" if hits else "not-detected")
        findings.append({**{k:v for k,v in rule.items() if k != "patterns"}, "status": status, "evidence": hits[:6]})
    return findings

def report(pages, missed, framework):
    pack = PACKS[framework]
    return {"website": pages[0].url, "framework": pack["label"], "frameworkId": framework, "ruleVersion": pack["version"], "sourceReviewed": pack["reviewed"], "scannedAt": datetime.now(timezone.utc).isoformat(), "checks": assess(pages, framework), "pages": [x.url for x in pages], "unavailable": missed, "disclaimer": "Preliminary signal screening only. Observed does not mean compliant; not detected does not establish a violation. Manual verification of registration, scope, applicability, amendments and full context is necessary. HTML only; scripts, images, PDFs and private pages are not assessed."}
