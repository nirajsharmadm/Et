# Isolated rendering and independent deployment

## Deployment status and design

The main application remains independently hosted with the existing Docker
Compose configuration. The optional renderer overlay is an additional
service, not a public deployment. A Linux host controlled by the project owner
is required before serving internet traffic. No hosting subscription is required
to run on an already available capable host.

Data path:

1. The static worker retrieves HTML using unchanged public-IP DNS validation,
   pinned TLS connections, limits and redirect policy.
2. A second, independently time-bounded worker prepares an offline landing-page
   bundle: at most 12 same-origin, explicitly linked JavaScript/CSS assets,
   180 KB each and 1 MB aggregate. All use the same validated, pinned HTTP(S)
   transport, GET only, no asset redirects, no forwarded browser headers.
3. The renderer receives a bounded frame via Unix domain socket. No TCP port,
   no external network and no host Docker socket or secrets. The renderer is
   non-root, read-only except tmpfs and its socket directory, with dropped caps,
   no-new-privileges, resource limits and an explicitly enabled Chromium sandbox.
4. Playwright fulfills only the bundled HTML and exact script/style URL entries.
   No browser-originated request is forwarded to the broker; external assets,
   dynamic APIs, service workers, WebSockets, frames and navigation are blocked.
   Chromium is closed after each scan. A hard process deadline and worker restart
   bound stuck browser execution. Rendering failure preserves static evidence.
5. Reports distinguish static and rendered evidence, and root render status.
   This is limited offline replay, not live JavaScript browsing. Dynamic URLs,
   CDN assets, app API calls, cross-origin frames, visual layout/PDF inspection,
   and multi-page render coverage are not supported.

The tracked seccomp profile is derived from the Playwright upstream profile from
https://github.com/microsoft/playwright/blob/v1.66.1/utils/docker/seccomp_profile.json
(Playwright, Apache-2.0; see [license](../deploy/playwright-LICENSE.txt)). Do not use privileged mode, disable the sandbox,
unconfine seccomp or add SYS_ADMIN to make the browser start. If the host
disallows sandbox namespaces, use static-only mode until a suitable host exists.

## Acceptance and operation

Requires Docker Engine with Compose, public DNS/HTTPS for the static API worker,
sufficient resources (the renderer is limited to 1.5 GB RAM, 128 pids and
1.5 CPU cores), an isolated Linux host and the permitted Chromium user namespace
sandbox. Build images on a trusted host with package and browser distribution access.

Run from repository root:

```sh
docker compose -f compose.yaml -f compose.render.yaml config -q
docker compose -f compose.yaml -f compose.render.yaml up --build -d --wait
docker compose -f compose.yaml -f compose.render.yaml exec -T api python - < apps/api/scripts/renderer_smoke.py
```

Test the real API through the local frontend at http://127.0.0.1:3000.
The renderer test verifies a pinned fixture with executable bundled JavaScript
and a blocked internal-network fetch. CI checks Docker network mode and verifies
the renderer has only loopback. Test real websites separately; a successful scan
does not establish regulatory compliance. Run the same tests on the actual host.

The default compose file remains static-only. Stop the overlay and start the
default service set to return to static-only. Do not expose port 8000 or the
renderer socket externally. Keep frontend loopback-only; use an authenticated
TLS reverse proxy for controlled access. The frontend/API network is distinct
from renderer isolation. Before public exposure, enforce host-level egress
policy for the static API worker (private/internal/metadata IPv4 and IPv6,
including host and cluster networks), use per-client abuse and request quotas,
and set authentication, monitoring, secret management and a retention policy.
No production host has been provisioned or verified by this implementation.

The initial ubuntu-latest GitHub runner built the containers and passed the network-isolation check, but Chromium sandbox startup failed. The renderer CI job targets Ubuntu 22.04 LTS while retaining every sandbox and container protection; this is a compatibility check, not permission to disable protections.

On both initial runners Chromium failed in its namespace sandbox at
`sys_chroot("/proc/self/fdinfo/")`. The upstream Docker seccomp profile includes
the chroot syscall only when the outer container has CAP_SYS_CHROOT, but
Chromium uses a capability inside its newly created user namespace. ET changes
this one syscall rule to allow the kernel to perform its own namespace
capability check. ET does **not** grant CAP_SYS_CHROOT or any other capability
to the outer container. The CI gate verifies all outer capability sets are
zero, no-new-privileges and seccomp remain active, and direct outer-process
chroot fails before starting Chromium. Additional host-level sandbox
validation remains mandatory. References:
https://man7.org/linux/man-pages/man2/chroot.2.html and
https://chromium.googlesource.com/chromium/src/sandbox/+/refs/heads/main/linux/services/credentials.cc.
