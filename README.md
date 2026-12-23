# ET — Regulatory website review

A Next.js/React/TypeScript + FastAPI monorepo for preliminary evidence-led Indian website compliance screening. The earlier Node/HTML prototype is preserved in Git history.

## Run locally
Requirements: Node 24, Python 3.12 (or Docker Compose).
```sh
npm ci
python -m venv .venv
source .venv/bin/activate
pip install -r apps/api/requirements.lock
cd apps/api && uvicorn et.main:app --port 8000 --host 127.0.0.1
```
In another terminal from the repo root: `npm run dev`. Open http://localhost:3000. API requests are proxied by Next.js; set API_ORIGIN before building to use another backend.

Alternatively: `docker compose up --build`. The web port binds only to localhost; the API is not mapped to the host.

## Architecture

- `apps/web`: Next.js 16, React 19, strict TypeScript, Tailwind 4 utilities, shadcn-style Radix/CVA components, Motion and Lucide. Frontend includes filters, evidence cards, source links, JSON export and browser Print / Save as PDF.
- `apps/api`: FastAPI, Python 3.12, Pydantic, Beautiful Soup; seven versioned JSON rule packs in `rules/`. Up to seven public HTML pages, discovery of relevant internal links, bounded fetches, DNS resolution checks and IP-pinned HTTP/TLS connections.
- CI: frontend typecheck/unit/build, mocked browser flows at desktop/mobile widths, backend pytest, container build. npm and Python dependencies are locked.
- No paid APIs; no accounts or retained reports. PostgreSQL, SQLAlchemy, pgvector and Redis/Celery are intentionally deferred until authenticated historical audits, a regulatory document corpus and asynchronous jobs are needed. Playwright is used for browser tests and optionally for limited landing-page rendering in a separate network-disabled container. The default remains static-only.

## Rule coverage

The selected entity type determines applicability, not a guessed regulator. Current initial packs: AMFI/MFD, SEBI IA, SEBI RA, SEBI stock broker, RBI digital-lending regulated entity, RBI lending service provider and IRDAI insurance distribution channel. Rules record source URL, section, scope, version, source-review date, priority, detection pattern and recommended verification. They are a limited screening checklist; not a complete legal inventory. Sources were selected from official AMFI, SEBI, RBI, and government-published IRDAI materials on 2026-12-23. Check for amendments and supersession before relying on any finding.

Finding meanings:
- **Signal observed**: website text matched a pattern; not proof of compliance.
- **Not detected**: pattern did not appear in retrieved content; not proof of violation.
- **Flagged for review**: wording may require contextual review, including negation or references to other entities.
- **Manual review**: cannot reliably be verified by static content matching.

## Security and limitations

Only ordinary public HTTP(S) domain names, standard ports, public IP addresses, bounded HTML size, same-site/www redirects and no HTTPS downgrades; the validated IP is pinned for the connection while TLS verifies the original hostname. This is a defense-in-depth prototype: before internet deployment, isolate the crawler from internal services and cloud metadata using an outbound firewall, add edge authentication/rate limiting, request deadlines, abuse protections, and observability. Global in-process rate/concurrency limits apply to a single API worker, not distributed replicas. Each static scan now runs in a separate Python process with a 35-second subprocess deadline, which kills and reaps the worker if DNS or socket reads stall. This is a time limit, not a network sandbox; production egress isolation remains required. Optional limited offline JavaScript rendering does not execute arbitrary network requests; no robots.txt enforcement, PDF/image extraction, registration verification or legal certification. Coverage is incomplete and visible-content matching can have false positives and negatives. Do not use this tool as a legal opinion or regulatory certification. No regulatory endorsement.

## Tests
```sh
npm run typecheck
npm test
npm run build
(cd apps/api && ../../.venv/bin/pytest -q)
npx playwright install chromium
npm run test:e2e -w @et/web
```

## Live network acceptance and deployment gate

From an internet-connected environment, install the locked dependencies and run:
```sh
cd apps/api
python -m scripts.live_smoke https://example.com https://prajapatimf.com
```
The check runs the actual scan endpoint, not a mocked HTML fixture. GitHub Actions
also runs this acceptance check on the crawler-hardening branch and on manual
workflow dispatch. A failed check is not a regulatory finding.

GitHub Pages cannot run the FastAPI service or the Next.js standalone server.
Use a dedicated Linux host or VM that supports the existing Compose application,
ordinary DNS and outbound HTTPS. Keep the API internal and expose only the
frontend through an authenticated TLS reverse proxy. Verify egress rules block
private/internal networks, link-local ranges and metadata endpoints (IPv4 and
IPv6) for the crawler while allowing public DNS and HTTP(S); do not route crawling
through an unrestricted proxy. Apply network isolation and per-client abuse
controls before public access. Run the live network acceptance check from the
actual deployed network, not just CI. The renderer is opt-in and must pass the sandbox and network acceptance gates on the actual host before use.

## Optional isolated JavaScript rendering

```sh
docker compose -f compose.yaml -f compose.render.yaml up --build -d --wait
docker compose -f compose.yaml -f compose.render.yaml exec -T api python - < apps/api/scripts/renderer_smoke.py
```

The static scan remains the baseline. ET can additionally render the landing page
using the same IP-pinned fetcher for a small, explicit bundle of same-origin
scripts and styles. The browser has no network interface except loopback; a
Unix socket carries the bundle and bounded text result. Browser-originated
requests cannot trigger server-side fetches. Cross-origin assets, dynamic
network calls, service workers, WebSockets, frames and additional navigation
are blocked. The Chrome sandbox is explicitly enabled; startup failure or
timeout falls back to static HTML. Results mark evidence capture method and
render availability. This is deliberately limited replay, not a fully
networked headless-browser crawler. See [deployment runbook](docs/isolated-rendering.md).
