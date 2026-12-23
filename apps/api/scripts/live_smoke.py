"""Opt-in network acceptance check; never bypass crawler validation."""
import argparse
import sys

from fastapi.testclient import TestClient

from et.main import app


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("urls", nargs="+")
    args = parser.parse_args()
    failed = False
    with TestClient(app) as client:
        for url in args.urls:
            response = client.post("/api/scan", json={"url": url, "type": "mfd"})
            if response.status_code != 200:
                print(f"{url}: HTTP {response.status_code}; no successful scan", flush=True)
                failed = True
                continue
            result = response.json()
            valid = bool(result["pages"] and result["checks"])
            print(f"{url}: {'PASS' if valid else 'FAIL'}; "
                  f"{len(result['pages'])} scanned, {len(result['unavailable'])} unavailable, "
                  f"{len(result['checks'])} preliminary checks", flush=True)
            failed |= not valid
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
