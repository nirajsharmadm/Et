# ET development audit — 2026-12-23

Baseline: main at a17c253a496740a9311cb3ceb30a48bad01899ca.

## Existing implementation
- Next.js 16.5.3 / React 19.3.1 / TypeScript / Tailwind 4 frontend and FastAPI backend.
- Seven rule packs, 29 preliminary checks. Findings expose text evidence, source, scope and guidance; browser print and JSON export are available.
- Static crawler validates domain, port and DNS answers, pins the connection to the validated IP, verifies TLS, limits redirects, bytes, attempts and pages. No arbitrary JS is executed.
- Local Docker Compose uses non-root application users, dropped capabilities, no-new-privileges and an internal API port. The web service listens on loopback on the host.

## Findings and disposition
| Priority | Finding | Status |
|---|---|---|
| P0 | Direct DNS fails in the development environment even for example.com, github.com and prajapatimf.com. Both live endpoint tests returned 502. Dependency installation via the permitted package proxy succeeds; this does not establish crawler connectivity. | Independent live CI gate added; production host not provisioned. |
| P0 | DNS and slow HTTP operations can exceed the crawler's nominal internal deadline. | Implemented 35-second subprocess deadline; worker terminated and reaped on timeout. |
| P0 | Application validation is not equivalent to network-level isolation. Public exposure requires crawler egress restrictions for private, metadata and internal destinations, authentication/abuse protection and monitored resource limits. | Deployment gate; not production-ready. |
| P1 | User-provided URL is crawled as static HTML: rendered disclosures and documents may be missed. | Keep active JS off until an isolated rendering worker has enforced egress controls. |
| P1 | Regex-based checks do not establish legal compliance. Source URLs and review dates exist, but applicability, effective dates, amendment history and legal interpretation need independent official-source verification. | Do not expand or certify rules without verification. |
| P1 | In-process quota/concurrency only; no authentication, durable records, durable jobs or corpus. | Before public access: authentication; PostgreSQL/SQLAlchemy and ownership policy; then Redis/Celery if needed and pgvector corpus with provenance. |
| P2 | PDF is browser printing, not a reproducible professional report generator. | Improve once evidence and audit record schema are stable. |
| P2 | No release or ruleset found in GitHub audit; Pages build succeeded at baseline but cannot demonstrate a running FastAPI application. | Protect main after verified CI; deploy standalone services to a suitable host. |

## Acceptance gates
1. Run typecheck, frontend unit tests, production build, backend pytest, browser E2E and container build.
2. Run the actual scan endpoint against example.com and prajapatimf.com from a trusted outbound network. The resulting checks are preliminary only. A successful CI smoke test is not a production deployment.
3. Provision an independently controlled, approved host and verify network policy using a hostile test environment before enabling website JavaScript or offering public scans.
4. Verify rule additions against original official publications, effective dates and entity-level applicability before release.
