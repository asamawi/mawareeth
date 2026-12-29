# Secured Hetzner host baseline

This directory contains the secured host baseline, the private Compose runtime, blue-green release deployment, encrypted off-host database backup with restore verification, and host monitoring with alerting through SCDF's Prometheus/Alertmanager plus an external Better Stack probe. Crash recovery after an interrupted deploy is automated by `release.sh recover`, and `monitor.sh drill` records the operator's alert-path drill. It does not automate contract-migration detection, host-state restore, DNS, or cutover.

The release image also contains the Next.js static export (`web-dist/`, built from `web/` by the `Dockerfile`), which WhiteNoise serves from the site root (`/<locale>/...`) from the same Gunicorn process as the DRF API under `/api/v1/`. Deploys are unchanged: there is no Node process, no extra container, and no change to Compose, Caddy or the release scripts, so frontend and API release and roll back together.

## Private Compose runtime

Run runtime operations as root with `sudo`; Docker-group access is root-equivalent and is not the supported operator boundary. Copy the directly installable `runtime.env.example` to `/etc/mawareeth/runtime.env`, keep it `root:root` mode `0600`, and edit it with `sudoedit`. Values use a strict raw `KEY=VALUE` schema: no comments, blank lines, control characters, shell expansion, or extra keys. Compose consumes the generated app snapshot with `env_file.format: raw`, so values are passed literally rather than interpolated. PostgreSQL passwords must contain only URL-safe unreserved characters (`A-Z`, `a-z`, `0-9`, `.`, `_`, `~`, `-`) because the same value is embedded in `DATABASE_URL` without lossy transformation. Keep `DOMAIN` lowercase and within DNS label/total-length limits; `BREVO_SMTP_LOGIN` must also be a valid hostname. `SUPPORT_REPLY_DOMAIN` is required, lowercase, and a DNS hostname.

Optional keys carry the sites-framework ID, social-login credentials, the Saved-case snapshot writer version, the inbound webhook secrets and the public API settings. They are left out of `runtime.env.example` so the example stays directly installable without fake OAuth credentials. Any that are present are appended to the app snapshot under the same names, after the standard lines, in this order:

- `SITE_ID`: a positive integer without leading zeros (`^[1-9][0-9]{0,9}$`) and at most `2147483647`, because Django's `Site.id` is a PostgreSQL `integer`. `mawareeth/settings.py` falls back to `1` when it is absent.
- `FACEBOOK_KEY`: the Facebook **App ID**, 1–32 digits (`^[0-9]{1,32}$`), because settings cast it to `int`.
- `FACEBOOK_SECRET`: the Facebook **App Secret**.
- `LINKEDIN_KEY`: the LinkedIn OpenID Connect **Client ID**.
- `LINKEDIN_SECRET`: the LinkedIn OpenID Connect **Client Secret**.
- `SNAPSHOT_WRITE_VERSION`: `1` or `2`, the SavedCase snapshot schema new saves are written in. Absent, settings use `1`. Set `2` only with a `--rotate-config` deploy whose rollback slot reads schema 2; `release_check` refuses otherwise (see [Capacity evidence](#capacity-evidence)). Then run `backfill_saved_cases`.
- `SNAPSHOT_WRITE_EXTENDED`: `0` (default) or `1`. At `1` a save may carry the newer relationship codes, and (with `SNAPSHOT_WRITE_VERSION=2`) a Country pin and answers; set it only with a `--rotate-config` deploy whose rollback slot advertises that content (see the content check under [Capacity evidence](#capacity-evidence)).
- `SUPPORT_INBOUND_SECRETS`: the Brevo inbound-parsing webhook path secrets, comma-separated, at most 2 (current, then previous during rotation), each 32-128 characters from `A-Z a-z 0-9 _ -`. Absent or empty, the webhook answers 404 and visitor email replies are not received. See [Inbound email replies](#inbound-email-replies).
- `PUBLIC_API_ENABLED`: `True` (default) or `False`. At `False` the public API under `/api/public/v1/`, the MCP server at `/api/public/v1/mcp/` included, is not routed. The MCP server serves revision 2026-07-28 and, for clients that open with `initialize`, 2025-11-25, 2025-06-18 and 2025-03-26, without sessions; this needs no setting.
- `PUBLIC_API_FREE_PER_IP_PER_HOUR`: the public API's free limit of requests an hour for each client IP address, 1 to 6 digits without leading zeros. Absent, settings use `60`.

`FACEBOOK_SECRET`, `LINKEDIN_KEY` and `LINKEDIN_SECRET` must each be at most 256 characters with no whitespace (an empty value is refused for every key). `FACEBOOK_KEY` and `FACEBOOK_SECRET` must both be set or both be absent, and so must `LINKEDIN_KEY` and `LINKEDIN_SECRET`. Errors name only the key, never the value. `settings.py` reads them as `SITE_ID`, `SOCIAL_AUTH_FACEBOOK_KEY`/`SOCIAL_AUTH_FACEBOOK_SECRET` and `SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_KEY`/`SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_SECRET`, and without them falls back to placeholder credentials that break social login.

Append these lines to `/etc/mawareeth/runtime.env` with `sudoedit`. The values below are **placeholders only**: replace every one with the real value from the provider console, and drop a provider's pair entirely if it is not used:

```
SITE_ID=2
FACEBOOK_KEY=000000000000000
FACEBOOK_SECRET=REPLACE_WITH_FACEBOOK_APP_SECRET
LINKEDIN_KEY=REPLACE_WITH_LINKEDIN_CLIENT_ID
LINKEDIN_SECRET=REPLACE_WITH_LINKEDIN_CLIENT_SECRET
```

**`SITE_ID` in production.** The production database was imported from the previous host and kept its `django_site` rows, so `SITE_ID` must stay `2`, and a `django_site` row with that ID must exist, including after a restore. Otherwise `Site.objects.get_current()` raises `Site.DoesNotExist`. Omitting the key does not fail validation: the app silently uses site `1`, which is the wrong site for the restored data.

A `runtime.env` without these keys renders the same snapshot, with the same hash, as before. Adding, changing or removing any of them changes the snapshot hash. `release.sh deploy` and `recover` refuse when the runtime file does not hash to the active slot's recorded snapshot (see Blue-green deployment). Adding these keys to a host with running slots is therefore a deliberate configuration rotation, not something a deploy does for you: see [Rotating runtime configuration](#rotating-runtime-configuration).

Three more optional keys choose how Caddy terminates TLS (see [Cloudflare edge](#cloudflare-edge)). They configure Caddy only and never enter the app snapshot, so adding or changing them leaves the snapshot and its hash unchanged:

- `EDGE_MODE`: `acme` (the default when absent) or `cloudflare`. Any other value is refused.
  - `acme`: Caddy obtains a publicly trusted ACME certificate for `DOMAIN` alone.
  - `cloudflare`: Cloudflare proxies the site. Caddy serves `DOMAIN` with a Cloudflare Origin CA certificate installed out of band, and permanently redirects `REDIRECT_DOMAIN` to `https://DOMAIN` (path and query kept). It never requests an ACME certificate. The deploy verifies the edge against the repository's Origin CA roots.
- `REDIRECT_DOMAIN`: required with `EDGE_MODE=cloudflare` and refused otherwise, because ACME cannot issue a certificate for a second name before DNS reaches the host. It must be a lowercase DNS hostname that differs from `DOMAIN`.
- `ORIGIN_CLIENT_AUTH`: `off` (the default when absent) or `require`, accepted only with `EDGE_MODE=cloudflare`. `require` makes Caddy demand Cloudflare's Authenticated Origin Pulls client certificate on both names; enable it only through the ordered steps in [Authenticated Origin Pulls](#authenticated-origin-pulls). The example file leaves it out, because `runtime.env` takes no comments.

For production: `DOMAIN=www.mawareeth.com`, `EDGE_MODE=cloudflare`, `REDIRECT_DOMAIN=mawareeth.com`. Django then allows only `www.mawareeth.com` (`DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` derive from `DOMAIN`). Apex requests never reach Django, because Caddy answers them with the redirect.

For a manual deploy, download a trusted `release-manifest.json` out of band (the GitHub Actions deploy fetches and validates it on the host itself), verify its provenance, and keep it at an absolute root-owned mode-0600 path. The root-owned image lock remains mode 0644. The manifest's deployment-bundle SHA must equal the checked-out repository commit, its repository must equal `APP_IMAGE_REPOSITORY`, and its application identity must be a canonical GHCR digest. Load images on a connected trusted workstation with `docker pull REPOSITORY@sha256:DIGEST`, verify `docker image inspect --format '{{join .RepoDigests "\n"}}' REPOSITORY@sha256:DIGEST` contains the exact requested `REPOSITORY@sha256:DIGEST`, then transfer with `docker save` over an approved channel. On the offline host, use `docker load`, repeat the exact `RepoDigests` inspection, and run preflight. Never substitute a matching digest reported under a different repository. The runtime never builds or pulls and uses `pull_policy: never`.

Prepare and inspect the runtime, bootstrap the first release with `release.sh deploy` (see Blue-green deployment), and use `up` only to restart the recorded active release:

```console
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh prepare
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh config
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/release.sh deploy
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh up
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh status
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh logs --tail 200
```

Preparation validates every input, local image, and the fully resolved Compose model before durable mutation. `config` performs that inspection with a protected temporary snapshot and creates no volumes or persistent snapshot. Preparation creates fixed external volumes `mawareeth-postgres-data`, `mawareeth-caddy-data`, and `mawareeth-caddy-config` only when absent, validates labels after creation or concurrent appearance, and refuses foreign labels or inspection failures. An existing PostgreSQL volume is accepted only when `PG_VERSION` is absent (empty/new) or major version `17`; the runtime never replaces or upgrades durable state. Repeated preparation reuses volumes and the content-addressed snapshot.

The generated `deploy/runtime/<sha256>.snapshot.env` is one app-only, root-owned mode-0600 snapshot shared by both slots. Creation is atomic and existing content or permission drift aborts. Snapshots are intentionally not cleaned up automatically: retain those referenced by rollback releases, audit them by filename and metadata without printing content, and remove obsolete snapshots only during a separately approved operation. The runtime source file, snapshots, certificates, and volume data are ignored and must never be committed.

Only Caddy publishes TCP host ports 80/443; HTTP/3/UDP is not enabled. PostgreSQL remains on an internal database network, while Caddy's app network permits outbound ACME traffic. In `acme` mode, before startup, public DNS A/AAAA records must point to the host as intended, outbound TCP 443 and DNS resolution must work, and inbound TCP 80/443 must reach Caddy for ACME challenges and HTTPS. In `cloudflare` mode, Caddy needs no DNS or outbound access to serve: the Origin certificate is already on the host, so the edge can be deployed and verified before DNS points at it. Container health is visible through `runtime.sh status`; bounded JSON logs are available through `runtime.sh logs`. Audit with `deploy/runtime.sh status`, `docker volume inspect` for all three fixed names, and `docker ps --format '{{.Names}} {{.Ports}}'` to confirm no app/database binding exists.

### Routes, slot records, and runtime commands

The persisted route authority is `<state dir>/routes/active-slot.caddy` (default `deploy/runtime/routes/`), which Caddy mounts read-only. `prepare` seeds it from the tracked blue seed `deploy/caddy/active-slot.caddy` only when no route and no slot record exist, and fails with a clear message if the seed is missing; nothing but `release.sh deploy` rewrites an existing route. Caddy imports every `routes/*.caddy`, so the runtime and the deploy refuse to act when any other `*.caddy` file is present there. Every route stamps responses with `X-Mawareeth-Slot: <slot>` (`header_down`), so production verification proves which slot actually answered. The two slots run independent images (`APP_BLUE_IMAGE`, `APP_GREEN_IMAGE`) and share one snapshot. Caddy no longer waits for blue: the runtime decides the start order.

Each slot's release is recorded in root-only `<state dir>/slots/<slot>.env` (`IMAGE`, `COMMIT`, `SNAPSHOT`), written only by `release.sh deploy`. The deploy writes the candidate's record in the `switching` phase: after the candidate passed its readiness and release-identity gates, immediately before the route file is replaced, and therefore *before* the edge verification. At the same moment the record it replaces is saved as `<slot>.env.prev` (or a stale `.prev` is removed when the slot had no record). If the switch or the edge verification then fails, the deploy puts the record back first, journals `records=untouched`, and only then puts the earlier `.prev` back (removing the record if the slot had none), so a failed deploy never leaves an unverified release recorded. If that journal write fails, `.prev` keeps the pre-deploy record and the deploy prints a WARNING, because a journal that still says `records=replaced` makes `recover` restore the record from `.prev`. The journal's `records=` line says whether `.prev` already holds the pre-deploy record, so a crash anywhere in this sequence is visible as a non-idle journal that `release.sh recover` can resolve (see Crash recovery).

`up` restarts the recorded active release after `down`; it never changes releases. It refuses when the route or the active slot's record is absent (bootstrap the first release with `release.sh deploy`), when the manifest image or commit differs from the active record (use `release.sh deploy`), and when the runtime configuration differs from the recorded snapshot. It starts PostgreSQL (waiting for health), then the active slot (waiting for health), then Caddy, each bounded by `MAWAREETH_RUNTIME_WAIT_TIMEOUT` (default 300s); it never starts the idle slot and never runs migrations. `up --no-edge` is for the [restore runbook](#manual-restore-runbook): after the same checks it starts PostgreSQL and the active slot, never Caddy, and does not wait for the slot's readiness, so a restored schema can be migrated and checked before any traffic arrives. `prepare`, `up`, and `down` take the deploy lock and refuse while the deploy journal is not idle. `status` and `logs` are read-only: they create no state directory, snapshot, or record and tolerate configuration drift.

**Reboots.** Containers use `restart: unless-stopped`, so after a host reboot Docker itself restarts PostgreSQL, the slot that was running, and Caddy, without the runtime's ordering, lock, or journal checks. Expect brief `502` responses until the slot is ready again. After every reboot, as root: confirm `<state dir>/deploy.journal` is absent or `phase=idle` (otherwise preview with `deploy/release.sh recover --dry-run`, then run `deploy/release.sh recover` before anything else); run `deploy/runtime.sh status` and check that only the routed slot is running and healthy; confirm `curl -sD - --resolve DOMAIN:443:127.0.0.1 https://DOMAIN/health/ready/` (in `cloudflare` mode add `--cacert deploy/cloudflare-origin-ca.pem`, run from the checkout root; with `ORIGIN_CLIENT_AUTH=require` also add `--cert /etc/mawareeth/origin-tls/aop-client.pem --key /etc/mawareeth/origin-tls/aop-client-key.pem`, as root) shows the routed slot's `X-Mawareeth-Slot` and that the slot itself reports the recorded commit (`docker compose -p mawareeth exec -T app-<slot> python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/release/').read().decode())"`; Caddy answers `/health/release/` with `404`); if anything is off, run `deploy/runtime.sh up` with the active release's manifest.

**Caddy admin API (deliberate decision).** `admin off` would make `caddy reload` impossible, so the Caddyfile enables the admin API on `localhost:2019` inside the Caddy container only. Port 2019 is never published by Compose (the offline tests assert this), so it is reachable only from processes in that container, which `release.sh` drives with `docker compose exec caddy caddy reload`. Exposing it any further requires an explicit decision.

### Cloudflare edge

`deploy/Caddyfile` imports one snippet set per edge mode from `deploy/caddy/edge/<EDGE_MODE>/` (mounted read-only at `/etc/caddy/edge`):

- `global.caddy`, inside the global options;
- `site.caddy`, inside the `DOMAIN` site;
- `sites.caddy`, at the top level.

The `acme` files contain only comments, so the default mode adapts to the same Caddy configuration as before. The `cloudflare` files do four things:

- They load `/etc/caddy/origin-tls/{cert,key}.pem` with `tls` for both names.
- They set `auto_https disable_certs`, so Caddy never requests a certificate; HTTP-to-HTTPS redirects stay on.
- They add the `REDIRECT_DOMAIN` site, `redir https://{DOMAIN}{uri} permanent`.
- They set `trusted_proxies static` to Cloudflare's published IPv4 and IPv6 ranges, in the global `servers` options.

The `cloudflare-aop` files are the `cloudflare` ones plus client-certificate authentication; they apply only with `ORIGIN_CLIENT_AUTH=require` (see [Authenticated Origin Pulls](#authenticated-origin-pulls)). `runtime.env` still says `EDGE_MODE=cloudflare`: `runtime.sh` passes Compose `EDGE_MODE=cloudflare-aop` when the key is `require`. Their `global.caddy` imports `cloudflare/global.caddy` with one argument, `strict_sni_host on`, which lands at the `{args[:]}` line of its `servers` block, so Cloudflare's ranges stay in one file. `deploy/Caddyfile` imports it without arguments, so the `cloudflare` mode adapts to exactly the same configuration as before.

Caddy keeps `X-Forwarded-For`, `-Proto` and `-Host` only on connections from those ranges. From any other address, including IPv6 clients that docker-proxy presents as the bridge gateway, it still replaces them. No address matcher is used.

What the trust gains, precisely: the visitor's real address, taken from `X-Forwarded-For`, appears in Caddy's logs as the client IP, and Caddy forwards it to the app in `X-Forwarded-For`. Django reads `X-Forwarded-Proto` (`SECURE_PROXY_SSL_HEADER`) and ignores `X-Forwarded-Host`. It does not use `X-Forwarded-For` for `REMOTE_ADDR` or any access decision. The one reader is DRF's throttle, which takes the client as the 2nd entry from the end (`NUM_PROXIES = 2`: `client, cloudflare` behind Cloudflare, or the single address Caddy writes otherwise) for rate limiting only, and keys IPv6 clients on their /64. Any other code that reads `X-Forwarded-For` must treat it as client-controlled data relayed by Cloudflare.

What it trusts: any connection whose source is a Cloudflare address. That includes requests that other Cloudflare customers send through Cloudflare, for example from their Workers, which can set these headers freely. Nothing in this setup proves that a connection comes from Mawareeth's own zone. The opt-in range lock, `PUBLIC_WEB_SOURCES=cloudflare` (see [Locking the origin to Cloudflare](#locking-the-origin-to-cloudflare)), stops direct access to the origin from any address outside Cloudflare. It does not stop other Cloudflare customers' traffic, because that arrives from the same ranges. The opt-in `ORIGIN_CLIENT_AUTH=require` closes that gap with per-hostname Authenticated Origin Pulls (see [Authenticated Origin Pulls](#authenticated-origin-pulls)). Caddy then completes the TLS handshake for either name only when the client presents a certificate issued by the operator's own CA, and only Cloudflare presents it, for this zone's hostnames. Until it is enabled, the trust described here applies.

Compose mounts the Origin certificate directory at `/etc/caddy/origin-tls` in `cloudflare` mode. In `acme` mode it mounts the empty placeholder `<state dir>/edge-tls` instead. `prepare` creates the placeholder (root, `0700`), and the runtime refuses to act if it is not empty. Adding the edge mount and variables changes Caddy's Compose model. A Caddy container created by an earlier bundle is therefore stale, and a normal `release.sh deploy` refuses it. The re-bootstrap in [Production cutover preparation](#production-cutover-preparation) recreates it.

**Cloudflare setup** (in the Cloudflare dashboard; each change needs its own approval):

1. Put the `mawareeth.com` zone on Cloudflare.
2. Set SSL/TLS encryption mode to **Full (strict)**, so Cloudflare verifies the Origin certificate. The mode applies to the whole zone. Right after switching, check that each of those names still loads (`curl -sI https://mawareeth.com/` and `https://www.mawareeth.com/`). Switch back at once if Cloudflare answers `526`.
3. Turn on **Always Use HTTPS** (SSL/TLS → Edge Certificates). Full (strict) uses the visitor's scheme toward the origin. Without this setting, a plain-HTTP request crosses to the origin unencrypted on port 80. Caddy redirects it to HTTPS, and for the apex Caddy then redirects again to `www`. With the setting, Cloudflare's edge issues the first redirect and plain HTTP never reaches the origin. A plain-HTTP apex request still takes two redirects (to `https://mawareeth.com`, then to `https://www.mawareeth.com`); a single Cloudflare redirect rule from the apex to `www` would make it one, but none is configured here.
4. Create an Origin CA certificate under SSL/TLS → Origin Server, with hostnames `mawareeth.com` and `*.mawareeth.com`. The key type can be RSA or ECDSA, both roots are pinned. Copy the certificate and the private key; Cloudflare shows the key only once.
5. Install both on the host as root-only files. Paste each one and end with Ctrl-D:

   ```console
   sudo install -d -o root -g root -m 0700 /etc/mawareeth/origin-tls
   sudo sh -c 'umask 077; cat > /etc/mawareeth/origin-tls/cert.pem'
   sudo sh -c 'umask 077; cat > /etc/mawareeth/origin-tls/key.pem'
   sudo chmod 0644 /etc/mawareeth/origin-tls/cert.pem
   sudo openssl x509 -in /etc/mawareeth/origin-tls/cert.pem -noout -subject -issuer -enddate -ext subjectAltName
   ```

   Never commit them, copy them into the checkout, or print the key. In `cloudflare` mode, preflight refuses before any change unless all of the following hold:
   - the directory is a root-owned `0700` directory, not a symlink;
   - `cert.pem` is a non-empty, root-owned regular file with mode `0600` or `0644`;
   - `key.pem` is a non-empty, root-owned regular file with mode `0600`;
   - with `openssl` (required in `cloudflare` mode), the certificate parses as X.509, has not expired, covers both `DOMAIN` and `REDIRECT_DOMAIN` (wildcards count), and has the same public key as `key.pem`.

   Errors name the path or key, never the contents. The path can be overridden with `MAWAREETH_ORIGIN_TLS_DIR` (tests only).
6. Create DNS records for `mawareeth.com` and `www` as **proxied** (orange cloud), as **A records only**, pointing at the host's IPv4 address. Do not add AAAA records to the host. Docker IPv6 is off, so docker-proxy presents IPv6 connections as the bridge gateway, and Caddy could not recognise Cloudflare's address on them. Cloudflare still serves visitors over IPv6 at its edge.
7. Block vulnerability-scanner paths at the edge with a WAF custom rule (Security → WAF → Custom rules → Create rule, then **Edit expression**). Name it `Block scanner paths` and set the action to **Block**:

   ```text
   (starts_with(http.request.uri.path, "/wp-")) or
   (http.request.uri.path contains "/.env") or
   (http.request.uri.path contains "/.git") or
   (ends_with(http.request.uri.path, ".php")) or
   (http.request.uri.path eq "/xmlrpc.php")
   ```

   - **Why.** Scanners probe for WordPress (`/wp-admin/`, `/wp-includes/`, `xmlrpc.php`) and leaked secrets (`/.env`, `/.git/config`), including under the locale prefixes (`/ar/.env`).
   - **What blocking changes.** The origin already answers all of these with a 404, so the rule changes no response a real visitor sees. It stops the probes before they reach the origin and keeps them out of the Caddy and Django logs.
   - **What the rule may not match.** No Mawareeth route starts with `/wp-` or ends in `.php`, and none serves a `.env` or `.git` path. If a future route does, change the rule first.
   - **Why not fail2ban on the host.** Every connection to the origin arrives from a Cloudflare address, so a host firewall ban would block a Cloudflare edge and every real visitor behind it, not the scanner.
   - **Bypassing Cloudflare.** The rule applies only to proxied traffic. A scanner can still reach the origin directly unless `PUBLIC_WEB_SOURCES=cloudflare` is set (see [Locking the origin to Cloudflare](#locking-the-origin-to-cloudflare)).
   - **Checking it works.** Blocked requests appear under Security → Events. Confirm with `curl -s -o /dev/null -w '%{http_code}\n' https://www.mawareeth.com/.env`, which returns `403` once the rule is live.
   - **Plan limits.** The rule uses one of the free plan's five custom rules.

**Pinned Origin CA roots.** `deploy/cloudflare-origin-ca.pem` holds Cloudflare's public Origin CA roots from <https://developers.cloudflare.com/ssl/origin-configuration/origin-ca/>. In `cloudflare` mode, `release.sh` passes it to `curl --cacert` for every edge probe. Both roots expire on 2029-08-15.

| Root | SHA-256 fingerprint |
|------|---------------------|
| CloudFlare Origin SSL Certificate Authority (RSA) | `D3:C7:E8:5C:91:70:7F:C0:A1:2A:BC:5D:88:26:67:47:AA:4F:A8:E7:B1:62:F6:33:FF:B3:C9:D9:89:94:76:20` |
| CloudFlare Origin SSL ECC Certificate Authority | `AA:63:69:7A:22:76:4B:67:B2:13:4C:E1:4C:B5:69:0E:A3:36:94:0B:93:98:61:13:F4:95:45:91:78:32:D8:0D` |

**Refreshing the ranges and roots.** Nothing is fetched at runtime. Check both sources at least quarterly, and whenever Cloudflare announces a change.

- Ranges: `deploy/cloudflare-ips.txt` is the single source, one CIDR per line (IPv4 first, then IPv6; `#` comments allowed). Compare it with <https://www.cloudflare.com/ips-v4> and <https://www.cloudflare.com/ips-v6>. The Cloudflare IP Drift workflow compares the file with the published lists weekly and fails on a difference; `bash deploy/cloudflare-ips-check.sh` runs the same check by hand (exit 0 match, 1 drift, 2 fetch failure). Update the file and its date comment, copy the same ranges in the same order onto the `trusted_proxies static` line of `deploy/caddy/edge/cloudflare/global.caddy` (the offline tests fail while the two differ), then ship it as a normal release, so Caddy picks up the new list. If the host runs with `PUBLIC_WEB_SOURCES=cloudflare`, also rerun provisioning from the same commit (see [Locking the origin to Cloudflare](#locking-the-origin-to-cloudflare)), so the firewalls follow; until then a new Cloudflare range cannot reach the origin. A range missing from the list makes Caddy replace the forwarded headers on that range's connections, so logs show a Cloudflare address instead of the visitor's. A stale range that Cloudflare has given up stays trusted, and whoever holds it can set the forwarded headers. The offline tests and provisioning refuse any range broader than `/8` (IPv4) or `/12` (IPv6).
- Roots: download `origin_ca_rsa_root.pem` and `origin_ca_ecc_root.pem` from the page above. Check them with `openssl x509 -noout -subject -enddate -fingerprint -sha256`, update the bundle and the table, and ship it as a release before the old roots expire.

### Locking the origin to Cloudflare

By default (`PUBLIC_WEB_SOURCES` empty or `any` in `host-baseline.env`), the host accepts 80/443 from any address, so scanners can reach the origin directly and bypass Cloudflare. With `PUBLIC_WEB_SOURCES=cloudflare`, provisioning limits inbound 80/443 to the ranges in `deploy/cloudflare-ips.txt` on all three paths that web traffic takes:

- the Hetzner cloud firewall: its port 80 and 443 rules list exactly the file's ranges;
- the `DOCKER-USER` chain, which filters IPv4 traffic to Docker-published ports: `/usr/local/sbin/mawareeth-docker-firewall` accepts 80/443 only from the IPv4 ranges (in `iptables`) and the IPv6 ranges (in `ip6tables`). The ranges are written into the script, which reruns at every Docker start and each time removes any 80/443 accept rule, sourced or not, that its list does not name. Bootstrap then checks each family: exactly the listed sourced accepts in `cloudflare` mode, exactly one unsourced accept in `any` mode (it removes ranges left from an earlier `cloudflare` run). It stops before changing UFW if the check fails;
- UFW, which filters the IPv6 connections that docker-proxy accepts: one `allow proto tcp from <range> to any port 80,443` rule per range replaces `allow 80/tcp` and `allow 443/tcp`.

The SSH allow-list, the `tailscale0` rules, the established-traffic accept and the container egress `RETURN` rules do not change, and no other port is affected. Deploy probes (`release.sh`) connect over loopback and are not filtered. Better Stack and every visitor reach the site through Cloudflare. Nothing is fetched at runtime. Provisioning refuses before contacting Hetzner when the value is anything other than `any` or `cloudflare`, or when the ranges file is missing, empty, has an invalid, duplicate or catch-all range, has more than one range on a line, or lacks either IPv4 or IPv6 ranges. In `cloudflare` mode bootstrap also refuses, before any firewall change, unless `/etc/default/ufw` has `IPV6=yes`; without it UFW would not filter IPv6 at all.

Bootstrap records the effective mode and ranges in `/etc/mawareeth/public-web-sources` (root, `0644`). Provisioning always passes the mode explicitly, so the file only matters when `bootstrap-host.sh` is rerun by hand without `PUBLIC_WEB_SOURCES`: the run keeps the recorded mode instead of reopening the web. An explicit value always wins.

**Enable it only when both conditions hold:**

- the host runs `EDGE_MODE=cloudflare` (Origin CA certificate, no ACME);
- both public names, `mawareeth.com` and `www`, are proxied (orange cloud) Cloudflare records.

In `acme` mode Let's Encrypt validates from its own addresses, so certificate issuance and renewal would fail. Visitors who reach a grey-cloud (DNS-only) record connect directly and would be blocked.

80/443 also close over `tailscale0` in this mode, because UFW and `DOCKER-USER` accept them only from Cloudflare's ranges. Check the site from the host itself, over loopback, for example `curl -sI --cacert deploy/cloudflare-origin-ca.pem --resolve www.mawareeth.com:443:127.0.0.1 https://www.mawareeth.com/health/ready/` from the checkout (with `ORIGIN_CLIENT_AUTH=require`, add the client certificate as in [Authenticated Origin Pulls](#authenticated-origin-pulls)).

**Enabling** (each run changes the live firewalls and needs its own approval):

1. Set `PUBLIC_WEB_SOURCES=cloudflare` in `deploy/host-baseline.env`.
2. Rerun `bash deploy/provision-host.sh` from a checkout at the deployed release, as in [Prerequisites and inputs](#prerequisites-and-inputs). On a workstation that cannot run it natively (Windows), run it inside an `ubuntu:24.04` container with `hcloud`, `jq`, `python3` and the OpenSSH client installed, and the config and both key files copied in with mode 0600. It re-bootstraps the guest.
3. Rerun `sudo deploy/monitor.sh install` on the host, because bootstrap resets UFW and drops the `tailscale0` rules (see [Access, patching, and break-glass](#access-patching-and-break-glass)). Keep a working SSH session open until this is done.
4. Verify:
   - `hcloud firewall describe <server>-edge`: the port 80 and 443 rules list only the Cloudflare ranges, and the port 22 rules are unchanged;
   - on the host, `sudo iptables -S DOCKER-USER` shows one `-s <IPv4 range> -p tcp -m multiport --dports 80,443 -j ACCEPT` per IPv4 range and no unsourced 80/443 accept, and `sudo ip6tables -S DOCKER-USER` shows the same for the IPv6 ranges;
   - `sudo ufw status` allows 80,443/tcp only from the ranges, and still lists the SSH and `tailscale0` rules;
   - the public site loads through Cloudflare: `curl -sI https://www.mawareeth.com/health/ready/` answers 200, and `curl -sI https://mawareeth.com/` answers 301;
   - from a non-Cloudflare address (for example the workstation), each of these times out instead of connecting:
     - direct IPv4: `curl -sv --max-time 10 --resolve www.mawareeth.com:443:<origin-ip> https://www.mawareeth.com/`;
     - direct IPv6, from a host with IPv6: `curl -6 -sv --max-time 10 --resolve 'www.mawareeth.com:443:[<host IPv6>]' https://www.mawareeth.com/`, with the address from `hcloud server ip -6 <server>`;
     - direct port 80: `curl -sv --max-time 10 http://<origin-ip>/`.

**Rollback:** set `PUBLIC_WEB_SOURCES=any` (or remove it), rerun provisioning and `monitor.sh install` the same way. Each run leaves exactly that mode's rules.

**Break-glass** (reopen fast, without re-provisioning). If the lock blocks traffic it must not block (for example a Cloudflare range change that has not been shipped yet), open 80/443 to everyone on all three paths:

1. In Hetzner, add inbound TCP 80 and 443 from any IPv4 and IPv6 address to the `<server>-edge` firewall. Use the Hetzner console (Firewalls), or `hcloud firewall add-rule <server>-edge --direction in --protocol tcp --port 443 --source-ips 0.0.0.0/0 --source-ips ::/0`, then the same command for port 80.
2. On the host, run `sudo iptables -I DOCKER-USER 2 -p tcp -m multiport --dports 80,443 -j ACCEPT` and `sudo ip6tables -I DOCKER-USER 2 -p tcp -m multiport --dports 80,443 -j ACCEPT`.
3. On the host, run `sudo ufw allow 80,443/tcp`.

This is temporary. The next Docker start reruns the baked firewall script, which removes the unsourced accept again, and the next provisioning run resets the Hetzner rules. Re-provision promptly with `PUBLIC_WEB_SOURCES=any`, or with corrected ranges, followed by `monitor.sh install`.

### Authenticated Origin Pulls

The range lock admits every Cloudflare customer's traffic, because it all comes from the same ranges. Per-hostname Authenticated Origin Pulls (AOP) closes that gap. The operator creates a private CA and a client certificate it issues, and uploads the certificate and its key to Cloudflare for `www.mawareeth.com` and `mawareeth.com`. Cloudflare then presents that certificate whenever it connects to the origin for those hostnames. With `ORIGIN_CLIENT_AUTH=require` in `runtime.env`, Caddy requires and verifies a client certificate chaining to that CA on both names, and the TLS handshake fails without one. It also turns on `strict_sni_host`: a connection made under another SNI name, or none, cannot reach either site. Port 80 (which only redirects to HTTPS), the `http://127.0.0.1` health site and the `acme` mode do not change. Cloudflare's zone-level AOP, which uses one shared Cloudflare certificate for all customers, is not used. Leave it off; turning it on needs its own approval.

`ORIGIN_CLIENT_AUTH` is optional and takes `off` (the default, the same as leaving it out) or `require`. It is accepted only with `EDGE_MODE=cloudflare` and never enters the app snapshot. With `off` the Compose environment, Caddy's Compose config hash and the adapted Caddy configuration are exactly those without the key, and any AOP files are ignored. With `require`, `runtime.sh` passes Compose `EDGE_MODE=cloudflare-aop` (the snippet set above) instead of adding a Compose variable, so Caddy's Compose model changes only when the key changes. That is why every change of the key is paired with `deploy/runtime.sh up`, which recreates Caddy (a blip of a few seconds); until then `release.sh deploy` refuses the running Caddy as stale. With `require`, `release.sh` presents the client certificate on its edge probes, together with the pinned Origin CA roots.

**Files.** Three files sit next to the Origin certificate in `/etc/mawareeth/origin-tls` (root, `0700`):

| File | Contents | Owner and mode |
|------|----------|----------------|
| `aop-ca.pem` | the CA certificate Caddy trusts for client certificates | root, `0600` or `0644` |
| `aop-client.pem` | the client certificate uploaded to Cloudflare | root, `0600` or `0644` |
| `aop-client-key.pem` | its private key, for the deploy's probes | root, `0600` |

With `require`, preflight refuses before any change unless each file is a non-empty, root-owned regular file (not a symlink) with that mode, and, with `openssl` 3 or newer:

- every certificate in `aop-ca.pem` (it may hold several during a CA rotation) and in `aop-client.pem` parses as X.509 and has not expired;
- `openssl verify -CAfile aop-ca.pem -purpose sslclient aop-client.pem` succeeds against those CAs alone, never the system trust store;
- the key is unencrypted and matches the client certificate;
- the directory holds no `aop-ca-key.pem` and no `*.srl` serial file. The CA's private key and serial never go on the host.

A certificate that expires within 30 days is accepted with a `WARNING` naming the file. Errors name the file or the key, never contents. With `off`, the directory's AOP files are not looked at.

**Before you start:**

- SSL/TLS encryption mode is already **Full (strict)** (see Cloudflare setup above).
- Per-hostname AOP is independent of Cloudflare's zone-level AOP setting, which stays untouched (changing it needs its own approval).
- Only `www.mawareeth.com` and `mawareeth.com` are configured. With client auth and `strict_sni_host` on, any other proxied hostname pointed at this origin fails. So does an Origin Rule that overrides the SNI or `Host` Cloudflare sends.
- A passing `release.sh` probe proves only the origin side: it presents the certificate itself. Cloudflare's side is proven only by fetching both names through Cloudflare after enabling.

**Generating the files** (on the operator's workstation, never on the host). Use a Linux or WSL shell with `openssl` 3, `curl` and `jq` (on Git Bash, prefix the `openssl req` lines with `MSYS_NO_PATHCONV=1` so `-subj` is not rewritten as a path):

```console
umask 077; work="$(mktemp -d)"; cd "$work"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 3650 \
  -subj '/CN=Mawareeth Authenticated Origin Pulls CA' \
  -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -keyout aop-ca-key.pem -out aop-ca.pem
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
  -subj '/CN=Mawareeth Cloudflare origin pull' -keyout aop-client-key.pem -out aop-client.csr
printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'keyUsage=critical,digitalSignature' 'extendedKeyUsage=clientAuth' > client.ext
openssl x509 -req -in aop-client.csr -CA aop-ca.pem -CAkey aop-ca-key.pem -CAcreateserial -days 365 -sha256 \
  -extfile client.ext -out aop-client.pem
openssl verify -CAfile aop-ca.pem -purpose sslclient aop-client.pem
```

Store `aop-ca-key.pem` offline at once, as an attachment in the operator's password manager or an encrypted backup. Never print it in a shell on the host, and never copy it there; preflight refuses the directory while it holds the key or a `*.srl` file. Keep this scratch directory until the upload below is done.

**Installing on the host.** Copy only the three host files, through a private directory in your home on the host, then install them root-only and remove the copies:

```console
ssh <admin>@<host> 'umask 077; mkdir -p ~/aop-install'
scp aop-ca.pem aop-client.pem aop-client-key.pem <admin>@<host>:aop-install/
# on the host:
sudo install -o root -g root -m 0644 ~/aop-install/aop-ca.pem ~/aop-install/aop-client.pem /etc/mawareeth/origin-tls/
sudo install -o root -g root -m 0600 ~/aop-install/aop-client-key.pem /etc/mawareeth/origin-tls/
shred -u ~/aop-install/*.pem && rmdir ~/aop-install
```

While `ORIGIN_CLIENT_AUTH` is absent or `off`, the files have no effect. Never commit any of these files or copy them into the checkout.

**Uploading to Cloudflare** (on the workstation, in the scratch directory). Create an API token scoped to the `mawareeth.com` zone with **Zone → SSL and Certificates → Edit** and a short expiry. Supply it for this session only; never put it in the repository, in `runtime.env` or in shell history. Every response is checked for `"success":true`, and the token reaches curl through a pipe, never argv:

```console
read -rs CF_API_TOKEN; read -r CF_ZONE_ID
[[ "$CF_ZONE_ID" =~ ^[0-9a-f]{32}$ ]] || echo 'CF_ZONE_ID must be the 32-hex zone ID; stop here'
api="https://api.cloudflare.com/client/v4/zones/$CF_ZONE_ID/origin_tls_client_auth/hostnames"
cf() {
  local out
  out="$(curl -sS --config <(printf 'header = "Authorization: Bearer %s"\n' "$CF_API_TOKEN") \
    -H 'Content-Type: application/json' "$@")" || { echo 'curl failed' >&2; return 1; }
  jq -e '.success == true' >/dev/null <<<"$out" || { jq -c '.errors' <<<"$out" >&2; return 1; }
  printf '%s\n' "$out"
}
# aop_hostnames CERT_ID true|false points both names at CERT_ID, enabled or not.
aop_hostnames() {
  [[ -n "$1" && "$1" != null ]] || { echo 'empty certificate ID; stop here' >&2; return 1; }
  jq -n --arg id "$1" --argjson enabled "$2" \
    '{config: [{hostname: "www.mawareeth.com", cert_id: $id, enabled: $enabled}, {hostname: "mawareeth.com", cert_id: $id, enabled: $enabled}]}' \
    | cf -X PUT --data-binary @- "$api" >/dev/null && echo "both hostnames set to enabled=$2"
}
# aop_wait polls (at most 30 minutes) until both names report enabled and active.
aop_wait() {
  local attempt host ready
  for attempt in $(seq 1 30); do
    ready=0
    for host in www.mawareeth.com mawareeth.com; do
      cf "$api/$host" | jq -e '.result.enabled == true and .result.status == "active"' >/dev/null && ready=$((ready + 1))
    done
    [[ "$ready" == 2 ]] && { echo 'both hostnames active'; return 0; }
    sleep 60
  done
  echo 'not active after 30 minutes; do not enable origin enforcement' >&2; return 1
}
CERT_ID="$(jq -n --rawfile certificate aop-client.pem --rawfile private_key aop-client-key.pem \
  '{certificate: $certificate, private_key: $private_key}' | cf -X POST --data-binary @- "$api/certificates" | jq -r '.result.id')"
echo "certificate ID: $CERT_ID"
aop_hostnames "$CERT_ID" true && aop_wait
```

Note the certificate ID; rollback and rotation need it. The key travels only in the request body and is printed nowhere. When this is done, run `unset CF_API_TOKEN`, revoke the token, and remove the scratch directory (`shred -u aop-client-key.pem`, then `cd / && rm -rf "$work"`). Any later Cloudflare step needs a fresh short-lived token and the definitions above again.

**Enabling** (in this order; each step changes production and needs its own approval):

1. Cloudflare first: generate, install, upload and enable both hostnames, and wait until both are active, as above. Origin enforcement is still off, so nothing changes for visitors.
2. Check that the site still loads through Cloudflare: `curl -sI https://www.mawareeth.com/health/ready/` answers 200, and `curl -sI https://mawareeth.com/` answers 301.
3. Add `ORIGIN_CLIENT_AUTH=require` to `/etc/mawareeth/runtime.env`. Run `sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh config` (it validates the files without changing anything), then `sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh up` with the active release's manifest. `up` recreates Caddy with the `cloudflare-aop` snippets.
4. Verify, from the checkout on the host:
   - without the client certificate the handshake fails (curl reports a TLS alert such as `certificate required`): `curl -sv --cacert deploy/cloudflare-origin-ca.pem --resolve www.mawareeth.com:443:127.0.0.1 https://www.mawareeth.com/health/ready/`, and the same for `mawareeth.com`;
   - with it the site answers: `sudo curl -sI --cacert deploy/cloudflare-origin-ca.pem --cert /etc/mawareeth/origin-tls/aop-client.pem --key /etc/mawareeth/origin-tls/aop-client-key.pem --resolve www.mawareeth.com:443:127.0.0.1 https://www.mawareeth.com/health/ready/` answers 200;
   - through Cloudflare, from any machine: step 2's two checks still pass. This is the check that proves Cloudflare presents the certificate. If Cloudflare answers with a `52x` error instead, roll back at once.

   The next `release.sh deploy` presents the certificate on its own probes.

**Rollback** (in this order, the reverse of enabling):

1. Set `ORIGIN_CLIENT_AUTH=off` (or remove it) in `runtime.env` and run `deploy/runtime.sh up` as in step 3. Caddy goes back to the `cloudflare` snippets and to today's Compose config hash.
2. Check the site through Cloudflare as in step 2.
3. Disable the hostnames at Cloudflare with a fresh short-lived token, if the first one was revoked, and the definitions above: `aop_hostnames "$CERT_ID" false`. The literal request is `PUT $api` with body `{"config":[{"hostname":"www.mawareeth.com","cert_id":"<CERT_ID>","enabled":false},{"hostname":"mawareeth.com","cert_id":"<CERT_ID>","enabled":false}]}`.
4. Optionally remove the certificate: `cf -X DELETE "$api/certificates/$CERT_ID"`. Then run `unset CF_API_TOKEN`.

Disabling at Cloudflare first would make Cloudflare connect without a certificate while Caddy still requires one, and the site would fail with `52x` errors.

**Emergency: an AOP file expired or broke.** With `require`, preflight then refuses every deploy and runtime command, including `up`, and an expired client certificate also makes Caddy reject Cloudflare's connections. Recover in this order: set `ORIGIN_CLIENT_AUTH=off` in `runtime.env`, run `deploy/runtime.sh up` (with `off` the AOP files are not checked, so it runs), confirm the site through Cloudflare, then fix or rotate the files and enable again from step 3. Meanwhile Cloudflare keeps presenting its certificate, which is harmless while the origin does not ask for one.

**Expiry and rotation.** Check the dates with `sudo openssl x509 -in /etc/mawareeth/origin-tls/aop-client.pem -noout -enddate` (and the same for `aop-ca.pem`), and the certificate's `expires_on` at Cloudflare (`cf "$api/certificates/$CERT_ID" | jq -r '.result.expires_on'`). Preflight warns 30 days ahead, and [`MawareethOriginCertificateExpiring`](#runbook-mawareethorigincertificateexpiring) alerts for both files on the same schedule without waiting for a deploy (it does not see Cloudflare's copy). Rotate the client certificate at least a month before it expires. After turning AOP off for good, remove these files, because the alert still watches them.

*Renewing the client certificate with the existing CA* (the usual case; the CA and Caddy are unchanged):

1. On the workstation, restore the CA key from the password manager into a fresh scratch directory and sign a new client certificate:

   ```console
   umask 077; work="$(mktemp -d)"; cd "$work"
   # put aop-ca-key.pem (from the password manager) and aop-ca.pem (from the host) here
   openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
     -subj '/CN=Mawareeth Cloudflare origin pull' -keyout aop-client-key.pem -out aop-client.csr
   printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'keyUsage=critical,digitalSignature' 'extendedKeyUsage=clientAuth' > client.ext
   openssl x509 -req -in aop-client.csr -CA aop-ca.pem -CAkey aop-ca-key.pem -CAcreateserial -days 365 -sha256 \
     -extfile client.ext -out aop-client.pem
   openssl verify -CAfile aop-ca.pem -purpose sslclient aop-client.pem
   shred -u aop-ca-key.pem aop-ca.srl
   ```

2. Upload it and switch both hostnames, with a fresh token and the definitions above: run the `CERT_ID=…` upload line, then `aop_hostnames "$CERT_ID" true && aop_wait`. Keep the old ID for step 4. Caddy accepts the old and the new certificate alike, because the CA is unchanged.
3. Copy `aop-client.pem` and `aop-client-key.pem` to `~/aop-install/` on the host as above. Install them under temporary names, then swap both while holding the deploy lock, so no deploy probe ever sees a mismatched pair (run from the checkout root; the lock is `<state dir>/deploy.lock`):

   ```console
   sudo install -o root -g root -m 0644 ~/aop-install/aop-client.pem /etc/mawareeth/origin-tls/aop-client.pem.new
   sudo install -o root -g root -m 0600 ~/aop-install/aop-client-key.pem /etc/mawareeth/origin-tls/aop-client-key.pem.new
   shred -u ~/aop-install/*.pem && rmdir ~/aop-install
   sudo flock -n deploy/runtime/deploy.lock sh -c 'cd /etc/mawareeth/origin-tls && mv -f aop-client-key.pem.new aop-client-key.pem && mv -f aop-client.pem.new aop-client.pem'
   sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh config
   ```

   If `flock -n` fails, a deploy or runtime command is running; wait and retry. Caddy needs no restart.
4. Delete the old certificate at Cloudflare: `cf -X DELETE "$api/certificates/<old id>"`. Then run `unset CF_API_TOKEN` and remove the scratch directory.

*Rotating the CA* (it is about to expire, or its key is lost or exposed): generate a new CA and client certificate on the workstation as in Generating the files.

1. On the host, put the new CA certificate after the old one in `aop-ca.pem`: install the combined file as `aop-ca.pem.new` and `mv` it into place.
2. Reload Caddy so it rereads the file, while holding the deploy lock and never during a deploy: `sudo flock -n deploy/runtime/deploy.lock docker compose -p mawareeth exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile --force`. Run it with the runtime's Compose environment, as in [Application runtime contract](#application-runtime-contract). The configuration text is unchanged, so only `--force` makes Caddy reread the file.
3. Renew the client certificate as above (steps 2 to 4) with the new CA.
4. Remove the old CA from `aop-ca.pem` the same way, and reload again as in step 2.

## Blue-green deployment

Every application release, including the first, is deployed with `release.sh deploy` as root, by an operator or by the GitHub Actions wrapper (see [Deploying from GitHub Actions](#deploying-from-github-actions)), which runs the same steps and never passes `--allow-contract`. It runs from a clean checkout of the release's deployment-bundle commit with its images already loaded (see above). It never builds, pulls, deploys a tag, or changes secrets or snapshots. The checkout must be owned by root (or listed in root's `safe.directory`) so `git status` works; the deploy refuses when `git status --porcelain -- deploy` reports any change.

```console
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/runtime.sh prepare
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/release.sh deploy
# only for a deliberate contract release (see step 3):
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/release.sh deploy --allow-contract
# only to move to a changed runtime.env (see Rotating runtime configuration):
sudo MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json deploy/release.sh deploy --rotate-config
```

The deploy holds an exclusive non-blocking `flock` on `<state dir>/deploy.lock` for its whole run and journals each phase atomically (temporary file, `fsync`, rename, directory `fsync`) to root-only `<state dir>/deploy.journal` before acting: `idle → candidate-starting → migrating → candidate-ready → switching → verifying → draining → idle`. The journal has eleven lines: `phase`, `prior_slot` (empty for bootstrap), `candidate_slot`, `manifest_commit`, `prior_commit`, `result` (`in-progress`, `verified`, `success`, or `failed:<phase>`), `started_at`, `updated_at`, `deploy_log`, `migrate_log`, and `records`. `records=untouched` means the candidate's slot record has not been touched; in `switching` the deploy first publishes `<candidate>.env.prev` (the pre-deploy record, or removes it when there was none), then journals `records=replaced`, and only then writes the candidate record and the route. Journals written before `records=` existed have ten lines; the deploy and the runtime still parse them, but `recover` refuses them. A deploy refuses to start unless the journal is absent or a well-formed, root-owned mode-0600 file with `phase=idle`.

1. Preflight reuses `runtime.sh` validation of the runtime file, manifest, local images, and Compose model. The active slot is read from the persisted route; the candidate is always the other, idle slot. The deploy refuses (exit 2) when the current runtime configuration does not hash to the snapshot recorded for the active slot (rotate configuration separately), when the active slot's container does not run its recorded image, when the active slot is not ready, when the running Caddy container was created from a different Compose model (a reload cannot fix stale mounts; run `runtime.sh up` first), when the production edge does not already confirm the active slot (its `X-Mawareeth-Slot` header on `/health/ready/` over verified TLS, and its commit read directly from the slot; see step 6), or when any timer that `monitor.sh install` writes (`mawareeth-monitor-collect`, `mawareeth-github-token-check`, `mawareeth-clear-sessions`, `mawareeth-support-outbox`, `mawareeth-public-api-metrics`) is not active: run `sudo deploy/monitor.sh install` and deploy again. A bootstrap does not check the timers. Bootstrap instead refuses when any slot or Caddy is already running without slot records (a pre-0.6 runtime is live; migrate it manually).
2. The candidate slot is recreated with the manifest image, its container's image ID must equal the local manifest image, and it must answer `/health/live/`.
3. **Contract gate.** While the journal still says `candidate-starting`, `python manage.py migrate --plan --no-color` runs inside the candidate (bounded by `MAWAREETH_DEPLOY_MIGRATE_TIMEOUT`) and its stdout and stderr are appended to the migrate log only; only stdout is matched. If the plan cannot be computed, or if any plan operation (a line of four spaces followed by Django's description) starts with one of these seven phrases, the candidate is aborted (exit 5, route unchanged, `result=failed:candidate-starting`) before anything is migrated:

   | Plan phrase | Django operation |
   |-------------|------------------|
   | `Remove field ` | `RemoveField` |
   | `Delete model ` | `DeleteModel` |
   | `Rename field ` | `RenameField` |
   | `Rename model ` | `RenameModel` |
   | `Rename table for ` | `AlterModelTable` |
   | `Raw SQL operation` | `RunSQL` (its effect cannot be inferred from the plan) |
   | `Custom state/database change combination` | `SeparateDatabaseAndState` |

   Those operations can break the old slot that keeps serving during the handover. The terminal names `--allow-contract` and the migrate log path but never shows the plan. Ship removals, renames and raw schema changes as a separate contract release once no serving release uses the old schema, review the plan in the migrate log, and only then pass `release.sh deploy --allow-contract`; the deploy log and the migrate log record that contract operations were allowed. There is no environment-variable bypass. Other operations (add, create, alter, `RunPython` data migrations) pass the gate, so their backward compatibility still rests on review and on step 4's check of the active slot. The most common break the gate cannot see is an `Add field` of a NOT NULL column without a database default (`db_default`): the old slot's inserts omit it and fail. Add such columns as nullable or with `db_default` first. **Rollback warning:** after a release deployed with `--allow-contract`, rolling back (deploying the previous release again, or `recover` restoring the prior slot) puts the old code on a schema it may not support, because applied migrations are never reversed; treat such a release as forward-only and fix forward.
   Then exactly one `python manage.py migrate --noinput` runs inside the candidate. Its output is never printed (it can contain connection details) and is appended to the deploy's migrate log.
4. The candidate must answer `/health/ready/` (all of its migrations applied) and `/health/release/` must report the manifest commit; both are retried until their deadline. The active slot must still be ready after the migration, otherwise the migration may not be backward compatible and the deploy stops with the route unchanged.
5. The candidate's slot record is written (see above), the route file is replaced atomically, and Caddy is reloaded (or started if it is not running). The Caddy state is read with `docker compose ps --all`; Compose errors and `restarting` are retried a bounded number of times and `paused` is refused, so a failing `ps` is never mistaken for "Caddy is stopped".
6. Production is verified through Caddy with `curl --resolve DOMAIN:443:127.0.0.1` and full certificate validation: `/health/ready/` must succeed and carry `X-Mawareeth-Slot: <candidate>`, which proves the edge routes to the candidate. Caddy answers `/health/release*` with `404` for every client, so the commit is then read from that slot directly (its `/health/release/` probed inside its container) and must equal the manifest commit. The journal then records `result=verified`. The pre-deploy check of the active slot and the restore and `recover` checks of the prior slot use the same two steps.
7. Only then is the old slot stopped gracefully (`stop -t 35`, above gunicorn's 30s graceful timeout).

On any failure before step 5 the route never moves and the candidate is stopped. On a failure in steps 5-6 the prior route file is restored and reloaded only if it had already been replaced, the edge must then confirm the prior slot's header and commit, the candidate's records are restored, and the candidate is stopped; the old slot was never stopped. Applied migrations are never reversed or faked. Every wait is bounded and every probe attempt is capped at the remaining deadline; tune with `MAWAREETH_DEPLOY_LIVE_TIMEOUT` (default 120s), `MAWAREETH_DEPLOY_READY_TIMEOUT` (180s), `MAWAREETH_DEPLOY_MIGRATE_TIMEOUT` (900s), `MAWAREETH_DEPLOY_VERIFY_TIMEOUT` (60s), and `MAWAREETH_DEPLOY_POLL_INTERVAL` (2s).

Hangup, interrupt, and termination signals are trapped. Before the first mutation they end the deploy with nothing changed; afterwards they take the same failure path as an error in the current phase, and the restore itself ignores further signals. Terminal output failures (for example a closed SSH session) never abort the deploy.

**Diagnostic logs.** Each deploy creates its own root-owned mode-0600 pair in the root-only directory `<state dir>/logs/`: `deploy-<UTC time>-<pid>.log` (Compose, probe, and curl diagnostics plus every terminal message) and `migrate-<UTC time>-<pid>.log` (the migration output, which can contain connection details). The journal names both. Nothing rotates or deletes them: keep at least the logs of the current and previous releases and of any failed deploy until it is understood, and delete older pairs deliberately (for example after 90 days) as root. Never copy them to tickets or chat without redacting credentials.

**Bootstrap.** When no slot record exists (a fresh host), `release.sh deploy` targets blue: it starts PostgreSQL, starts and migrates blue, gates it on image, readiness, and identity, records it, seeds the route, starts Caddy, and verifies the edge. On failure before routing nothing is served; on a failure after Caddy started, Caddy and blue are stopped and blue's records are restored, so no route is ever served from an unverified slot. Before the first run, check from outside the host that the domain's public A/AAAA records resolve to this host only, that inbound TCP 80 and 443 reach it (Hetzner and host firewalls), that nothing else listens on 80/443 on the host, and that outbound DNS and TCP 443 work for ACME. Caddy obtains the certificate on its first start; each failed bootstrap retries issuance, and Let's Encrypt limits failed validations (currently 5 per account, hostname, and hour), so after one ACME-related failure fix DNS or the firewall and confirm with the deploy log before retrying. Raise `MAWAREETH_DEPLOY_VERIFY_TIMEOUT` for this first run if issuance may exceed 60s.

| Exit | Meaning | Production state |
|------|---------|------------------|
| 0 | Deployed and verified; old slot drained | Candidate serves; journal idle with `result=success` |
| 2 | Refused before mutation: invalid input, configuration drift, dirty bundle, active slot not ready or not on its recorded image, stale Caddy container, edge not confirming the active slot (wrong or missing `X-Mawareeth-Slot` on `/health/ready/`, or the slot's direct `/health/release/` reporting another commit), live legacy runtime at bootstrap, or journal write failure | Nothing changed |
| 3 | Another deploy or runtime operation holds the lock | Nothing changed |
| 4 | Journal is not idle, or is malformed or unsafe | Nothing changed; run `release.sh recover` |
| 5 | Candidate failed to start on the manifest image, become live, pass the contract gate (plan failed, or any of the seven contract operations without `--allow-contract`), migrate, become ready, or report the commit; the active slot became unready after the migration; or a signal or unexpected error arrived in these phases | Route unchanged; candidate stopped; journal idle with `result=failed:<phase>` |
| 6 | The switch, Caddy reload, or production TLS verification (edge slot header on `/health/ready/`, or the candidate's direct commit) failed, or a signal or unexpected error arrived during switching or verifying | Prior route restored (if it was changed) and confirmed at the edge (bootstrap: Caddy stopped); candidate records restored; old slot serving; journal idle with `result=failed:<phase>` |
| 7 | CRITICAL: restoring the prior state failed or could not be confirmed at the edge | Caddy may target the unverified candidate; journal `phase=restore-failed`; run `release.sh recover` now |
| 8 | Verified release serves, but the old slot could not be drained, the journal could not be advanced, or the deploy stopped unexpectedly after verification | Candidate serves; journal left non-idle with `result=verified`; run `release.sh recover` |
| 129, 130, 143 | Hangup, interrupt, or termination before the first mutation | Nothing changed |

**Migration timeout caveat.** `MAWAREETH_DEPLOY_MIGRATE_TIMEOUT` stops waiting for `docker compose exec`, but the migration process inside the container can continue until the candidate is stopped by the failure path. On PostgreSQL Django applies each migration in its own transaction, so an interrupted run normally leaves a prefix of complete migrations applied. The exceptions can be left half applied: migrations declared with `atomic = False`, `RunPython`/`RunSQL` operations that run outside a transaction (including `RunSQL` that commits on its own), and concurrent index operations (`AddIndexConcurrently`, `RemoveIndexConcurrently`, `CREATE INDEX CONCURRENTLY`), which cannot run in a transaction and can leave an `INVALID` index. Keep such operations idempotent and in their own migration, size the timeout for the slowest expected migration, and schedule long data migrations as a separate, deliberate release.

**Expand-migrate-contract.** Old and new releases run against the same schema during a deploy, and a failed deploy leaves new migrations applied while the old slot keeps serving. Every release's migrations must therefore be backward-compatible with the release currently serving: *expand* (add nullable or defaulted columns, new tables, new indexes) in one release; *migrate* data and switch code to the new shape in a following release; *contract* (drop or rename columns/tables, add `NOT NULL` without a default) only in a later release once no serving or rollback-candidate release reads the old shape. Never edit or squash migrations that production has applied. Automated detection of contract operations is deferred.

**Rollback** is a forward deploy of an earlier release: check out its deployment-bundle commit, make sure its image is loaded, and run `release.sh deploy` with its manifest. It must be compatible with the current schema, which the expand-migrate-contract rules guarantee for the immediately preceding release. Because 0.6 introduces this deployment contract, the oldest bundle you can roll back to with `release.sh` is this release.

### Rotating runtime configuration

A plain deploy refuses when `runtime.env` no longer hashes to the active slot's snapshot, and the GitHub Actions wrapper never rotates. To change a value in the app snapshot, such as `BREVO_SMTP_KEY`, an operator runs this on the host, using a release that is already installed (checkout and manifest at the same commit):

1. Keep a root-only copy of the current file: `sudo install -m 0600 /etc/mawareeth/runtime.env /root/runtime.env.before-rotation`.
2. Edit `/etc/mawareeth/runtime.env` with `sudoedit`.
3. Run `deploy/runtime.sh prepare`, which publishes the new snapshot and changes no running container.
4. Run `deploy/release.sh deploy --rotate-config`. The candidate slot starts on the new snapshot and the deploy continues as usual. The prior slot is not restarted, so it keeps its own configuration until traffic has moved.
5. Confirm the change works, then `sudo shred -u /root/runtime.env.before-rotation`.

If the deploy fails, the route has not moved and the prior slot still serves on its old configuration. Restore the copy from step 1 before running any other deploy, `runtime.sh up`, or `recover`, because they all refuse a file that does not match the recorded snapshot. Rolling back after traffic has moved works the same way: restore the file that matches the slot that must serve.

Superseded snapshots stay on disk and still hold the old values, so an exposed secret must also be revoked at its provider.

### Crash recovery

After a deploy exits 4, 7 or 8, or crashes (power loss, `SIGKILL`), the journal stays non-idle and every deploy and mutating runtime command is refused. Recover as root from the deployment checkout; no release manifest is needed:

```console
sudo deploy/release.sh recover --dry-run
sudo deploy/release.sh recover
```

`recover` holds the deploy lock for its whole run and takes images, commits, and snapshots only from the slot records and the journal. Before changing anything it refuses (exit 2) when the current runtime configuration does not hash to the snapshot recorded for the slot that must serve: restore the runtime file matching the recorded snapshot (rotate configuration separately). When a slot must serve, it first starts PostgreSQL if it is not running (bounded by `MAWAREETH_RUNTIME_WAIT_TIMEOUT`, default 300s), because `runtime.sh up` refuses while the journal is not idle. It decides which slot must serve: the candidate if the journal has `result=verified` or `phase=draining` (it was verified at the edge), otherwise the prior slot; for an unverified bootstrap (`prior_slot` empty) nothing may serve. Then:

- **Abandoned candidate** (not verified, prior slot set): with `records=replaced` the candidate's record is restored from `<candidate>.env.prev` (or removed when there is no `.prev`, because the slot had no record before the deploy); with `records=untouched` the records are left as they are. The prior slot is started on its recorded image if it is not already running it, must answer `/health/ready/` and report the journaled prior commit, the route is pointed at it (only if needed), Caddy is reloaded (or started), and the edge must confirm its `X-Mawareeth-Slot` header and commit over verified TLS. Only then is the candidate stopped, and only after that are its records restored, so if `recover` fails midway the records still describe what runs; the journal is then reset to `idle` with `result=failed:<phase>` and `records=untouched`.
- **Verified candidate**: the same route, reload, and edge confirmation for the candidate with the manifest commit; then the prior slot is stopped and the journal reset to `idle` with `result=success`.
- **Unverified bootstrap**: Caddy is stopped and must be confirmed stopped, the candidate is stopped, its record is removed or restored as above, and the journal is reset to `idle`. Because only `stop` runs, Compose is given the candidate's recorded snapshot, else its `.prev`'s, else a protected temporary rendering that is removed on exit (`prepare`, the usual remedy for a missing snapshot, refuses a non-idle journal).

`--dry-run` prints the slot that will serve and the record, route, and stop actions, and changes nothing. With an absent or idle journal, `recover` prints "nothing to recover" and exits 0, so running it twice is harmless. It never runs, reverses, or fakes migrations, never builds or pulls images, never redeploys, and never starts a slot other than the one that must serve. Every wait is bounded: readiness and release identity by `MAWAREETH_DEPLOY_READY_TIMEOUT` (default 180s), edge confirmation by `MAWAREETH_DEPLOY_VERIFY_TIMEOUT` (60s), the PostgreSQL start by `MAWAREETH_RUNTIME_WAIT_TIMEOUT` (300s), each Compose command by a fixed 60s and each stop by `stop -t 35` within a 65s limit, with retries spaced by `MAWAREETH_DEPLOY_POLL_INTERVAL` (2s). `recover` writes its own diagnostics to a root-only `<state dir>/logs/recover-<UTC time>-<pid>.log`, whose path it prints on the terminal; the reset journal keeps the deploy's own `deploy_log` and `migrate_log` paths. The deploy overwrites the candidate's older `.prev` in its `switching` step: it is replaced by the pre-deploy record on success, after a crash at or after the `.prev` write, and when `recover` rolls back (`.prev` then equals the restored record). Keep older records elsewhere if you need them.

| Exit | Meaning | Journal |
|------|---------|---------|
| 0 | Recovered; or nothing to recover; or a dry run printed its plan | Idle (unchanged for a dry run) |
| 2 | Refused before any change: invalid arguments or input; the journal is malformed, unsafe (owner or mode), in the legacy ten-line format, or non-idle with `result=success`; the slot records contradict it (for example a record commit differs from the journaled commit); the target's recorded snapshot is missing or drifted; the target's image is not loaded; or the runtime configuration differs from the target's recorded snapshot | Unchanged; fix the cause or use the manual steps below |
| 3 | Another deploy or runtime operation holds the lock. After a crash, a leftover process of the crashed deploy may still hold `deploy.lock`: check for it (for example `fuser -v <state dir>/deploy.lock`) before retrying | Unchanged |
| 7 | CRITICAL: PostgreSQL or the serving slot did not start or become ready, the slot reported the wrong commit, Caddy could not be reloaded or stopped, the edge did not confirm the slot, the other slot could not be stopped, the records or the journal could not be written, or a signal arrived after recover began changing state | Unchanged (non-idle); the message says what was and was not changed; fix the cause, then run `recover` again |
| 129, 130, 143 | Hangup, interrupt, or termination before any change | Unchanged |

`recover` does not fall back to the prior slot when a verified candidate is not ready; that is an operator decision.

**Manual recovery** is the fallback when `recover` refuses (exit 2), for example for a legacy ten-line journal. Run every step as root from the deployment checkout with `STATE=<state dir>` (default `deploy/runtime`):

1. Read `$STATE/deploy.journal`, the persisted route `$STATE/routes/active-slot.caddy`, the deploy and migrate logs the journal names, and `deploy/runtime.sh status`.
2. Decide which slot must serve: the candidate if the journal has `result=verified` or `phase=draining` (it was verified at the edge), otherwise the prior slot. For a bootstrap (`prior_slot` empty) that is not verified, Caddy must stay stopped (`docker compose -p mawareeth stop caddy`).
3. If the route file does not target that slot, rebuild it from the tracked seed and publish it atomically, with `SLOT` set to `blue` or `green`:

   ```console
   sed "s/app-blue:8000/app-$SLOT:8000/; s/X-Mawareeth-Slot blue/X-Mawareeth-Slot $SLOT/" deploy/caddy/active-slot.caddy > "$STATE/routes/.recover.caddy.tmp"
   install -o root -g root -m 0644 "$STATE/routes/.recover.caddy.tmp" "$STATE/routes/.recover.tmp" && rm "$STATE/routes/.recover.caddy.tmp"
   sync "$STATE/routes/.recover.tmp" && mv "$STATE/routes/.recover.tmp" "$STATE/routes/active-slot.caddy" && sync "$STATE/routes"
   ```

   The route stays mode 0644 because Caddy reads it; the runtime refuses any other mode and any extra `*.caddy` file in that directory.
4. Ensure that slot is running and healthy, reload Caddy with `docker compose -p mawareeth exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile`, and confirm `curl -sD - --resolve DOMAIN:443:127.0.0.1 https://DOMAIN/health/ready/` (in `cloudflare` mode add `--cacert deploy/cloudflare-origin-ca.pem`, run from the checkout root; with `ORIGIN_CLIENT_AUTH=require` also add `--cert /etc/mawareeth/origin-tls/aop-client.pem --key /etc/mawareeth/origin-tls/aop-client-key.pem`, as root) shows the expected `X-Mawareeth-Slot`, and that the slot reports the expected commit when probed directly (`docker compose -p mawareeth exec -T app-<slot> python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/release/').read().decode())"`); through Caddy `/health/release/` answers `404`.
5. Make `$STATE/slots/<slot>.env` match what each slot runs: for an abandoned candidate restore `<slot>.env.prev` to `<slot>.env` (or remove the record if the candidate had none before). Records are root-owned mode 0600; publish them with `install -o root -g root -m 0600` to a temporary file in `$STATE/slots`, `sync`, and `mv`.
6. Stop the slot that is not routed with `docker compose -p mawareeth stop -t 35 app-<slot>`.
7. Reset the journal atomically: write the same lines (ten or eleven) with `phase=idle` (keep `result` as a `failed:<phase>` or `success` value), publish it with `install -o root -g root -m 0600` to a temporary file in `$STATE`, `sync`, and `mv` it over `deploy.journal`, or remove the journal.

## Encrypted backup and restore

`deploy/backup.sh` backs PostgreSQL up off-host into a client-side encrypted [Restic](https://restic.net/) repository on a dedicated Hetzner BX11 Storage Box sub-account, proves monthly that the latest dump restores, and gates irreplaceable writes on that proof. Restic runs only from the `RESTIC_IMAGE` pinned by digest in `runtime-images.lock` (load it like the other runtime images and check its `RepoDigests`); the script never builds or pulls. It never takes the deploy lock and never writes slots, routes, the deploy journal, or runtime snapshots; it only reads the runtime file, slots, routes, the snapshots the slot records name, and the API key revocations and support deletion ledger that `monitor.sh clear-sessions` keeps, to archive them as encrypted host state. Run every command as root.

### One-time setup

1. **Storage Box.** Order a BX11 Storage Box, enable SSH support, and create a dedicated sub-account (for example `u123456-sub1`) whose home directory holds only this repository; do not share it with any other data or host. Generate a passphrase-less key on the host with `ssh-keygen -t ed25519 -N '' -f /etc/mawareeth/storagebox_ed25519`, install its public half for the sub-account (`.ssh/authorized_keys` on the Storage Box, port 23), and keep the private key `root:root` mode 0600.
2. **Host key pin.** Fetch the Storage Box host key once (`ssh-keyscan -p 23 u123456.your-storagebox.de`), compare its fingerprint with the fingerprints Hetzner publishes for Storage Boxes, and only then save it as `/etc/mawareeth/storagebox_known_hosts` (`root:root`, mode 0600 or 0644). Restic connects with `ssh -p 23 ... -o StrictHostKeyChecking=yes`, so an unknown or changed host key fails the run.
3. **Configuration.** Copy `backup.env.example` to `/etc/mawareeth/backup.env` (`root:root` 0600). It uses the same strict raw `KEY=VALUE` format as `runtime.env` and accepts exactly `STORAGE_BOX_USER`, `STORAGE_BOX_HOST`, and `RESTIC_REPOSITORY_PATH` (a path relative to the sub-account home). Restic secrets never go into `runtime.env`, CI, logs, or command lines.
4. **Repository password.** Create a long random password, e.g. `(umask 077; head -c 32 /dev/urandom | base64 > /etc/mawareeth/restic.password)` (`root:root` 0600). Without it the backups are unreadable.
5. **Escrow all four secrets before the first backup.** A lost host loses every copy on it, so store `backup.env`, `restic.password`, `storagebox_ed25519`, and `storagebox_known_hosts` off-host in an approved secret store, and keep the **password in two independent off-host places** (for example two password managers, or one password manager plus a sealed offline copy) held by different people. Record where they are, and test one password copy during each manual restore. If the SSH key is lost with the host, regain access by generating a new key on the replacement host and registering its public key for the sub-account in Hetzner Robot (Storage Box → sub-account → SSH keys, or by resetting the sub-account password and installing the key over SFTP); the repository itself only needs the escrowed password.
6. **Initialise, prove, schedule.**

   ```console
   sudo deploy/backup.sh init
   sudo deploy/backup.sh backup
   sudo deploy/backup.sh verify-restore
   sudo deploy/backup.sh install
   sudo deploy/backup.sh status
   ```

   Run the first `verify-restore` by hand right after the first successful backup so the gate opens immediately; do not wait for the monthly timer. `install` writes `mawareeth-backup.{service,timer}` (daily at 02:30 with `RandomizedDelaySec=15m`, `Persistent=true`) and `mawareeth-restore-check.{service,timer}` (monthly, on the 1st at 04:00, `Persistent=true`) to `/etc/systemd/system`, then enables both timers. Both services set `HOME=/root`, pin the current checkout, state directory, runtime file, image lock, and configuration directory, and run at low priority (`Nice=10`, `IOSchedulingClass=idle`, `CPUSchedulingPolicy=batch`; this applies to the script and Docker clients, not to work inside containers) with `TimeoutStartSec=5h` and `TimeoutStopSec=900`. The restore check retries failures hourly (`Restart=on-failure`, `RestartSec=1h`, at most 7 starts in 12h), so a check blocked by a running backup (exit 3) or failing as `stale` after one bad night does not leave the gate closed for a month; configuration refusals (exit 2) are not retried. Re-run `install` after moving the checkout. Inspect runs with `systemctl list-timers 'mawareeth-*'` and `journalctl -u mawareeth-backup.service`.

**Bumping the Restic pin.** Change the `RESTIC_IMAGE` line in `runtime-images.lock` and the matching allowlist value in `load_lock` in `runtime.sh` in the same commit (the lock is refused otherwise), load and inspect the new image on the host, then run `backup` and `verify-restore` by hand.

### What each command does

- **`backup`** takes a non-blocking lock on `<state dir>/backup.lock` (exit 3 if held), removes Restic containers left by earlier runs (and fails if one is still running), forgets snapshots left `pending` by earlier failed runs, and finds the one running Compose PostgreSQL container by its labels. In one `psql` session it opens a `REPEATABLE READ` transaction, exports its snapshot, reads `SHOW server_version_num` (it must be a six-digit number, i.e. PostgreSQL 10 or later; the major is that value divided by 10000, always two digits, 10–99) and `SHOW is_superuser` (it must be `on` or `off`), applies fixed output settings (`TimeZone=UTC`, `DateStyle=ISO, YMD`, `IntervalStyle=postgres`, `extra_float_digits=1`, `bytea_output=hex`, `lc_monetary=C`, and an empty `search_path`, which is safe because every table is named `%I.%I`-qualified and every function and type used is in `pg_catalog`, so the checksums cannot depend on the role's or database's `search_path`), and takes, for every user table except other sessions' temporary schemas, an exact `count(*)` and an order-independent content checksum, keyed by `format('%I.%I')`; the manifest must include `public.django_migrations`. The checksum is the sum of the signed 64-bit prefixes of `md5(row::text)` over every row (constant memory, no sort); it detects corruption but is not tamper-proof, which is acceptable because Restic already encrypts and authenticates the archive. `pg_dump -Fc --snapshot=<id>` then streams that same snapshot straight into Restic (`mawareeth.dump`, also tagged `pg-major:<N>`), so dump, counts, and checksums describe the same data. `psql` and `pg_dump` run under `timeout` inside the container too. The manifest is stored as `manifest.tsv`, one `key<TAB>count<TAB>checksum` line per table. A third snapshot, `globals.sql`, is `pg_dumpall --globals-only` (roles with their password hashes, role settings, tablespaces) streamed straight into Restic; a failed `pg_dumpall` or upload fails the run at stage `globals`. Only a superuser can read role password hashes, so when the backup role is not a superuser the globals are taken with `--no-role-passwords` (the roles without their passwords), the run log says why, the run is still `ok`, and `last-backup` records `globals_role_passwords=0` (`1` with the hashes). After restoring from such a `globals.sql`, the roles have no passwords: list them with `pg psql -U "$PGU" -d "$PGD" -c '\du'` (helpers from the [manual restore runbook](#manual-restore-runbook)) and set each login role's password with `ALTER ROLE <role> PASSWORD '<password>'`; the application role's password is `POSTGRES_PASSWORD` in `/etc/mawareeth/runtime.env`. It is kept for a manual recovery and never restored automatically. A fourth snapshot, `host-state.tar`, is a tar of an explicit member list, without recursion: `runtime.env`, `<state dir>/routes/` and its `active-slot.caddy`, `<state dir>/slots/` (when it exists) with each blue or green record and `.prev`, and every `*.snapshot.env` those records name (once each). It is streamed straight into Restic (`tar --numeric-owner --no-recursion`, never written to disk); stray files such as `slots/.tmp.*`, the deploy journal, and the other `/etc/mawareeth` secrets are not archived. A missing or non-regular runtime or route file, a missing routes directory, an unusable record, a record that names a missing snapshot, or a failed `tar` or upload fails the run at stage `host-state`. The verify stage also reads the stored archive back and requires the runtime file among its members, and reads `globals.sql` back (in memory) and requires its `-- PostgreSQL database cluster dump` line. The archive is taken without the deploy lock, so a capture made mid-deploy can pair a new record with the old route. All four snapshots are tagged `pending,run:<UTC stamp>-<pid>`; the whole stored dump is read back (verifying every blob) and must start with `PGDMP` before all four are re-tagged `complete`. `restic tag` rewrites snapshots under new IDs, so the new IDs are re-read and recorded. Retention is `forget --tag complete --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune`. Unencrypted dump bytes never touch the host disk. Every stage is capped against one 4-hour budget, and every Restic container has a deterministic name and is force-removed if its client fails or times out. Any failed stage before retention forgets every snapshot of the run.
- **`verify-restore`** runs `restic check` (metadata, not `--read-data`), picks the newest `complete` dump that has exactly one manifest of the same run, refuses a dump older than 24 hours or dated more than 5 minutes in the future (RPO, clock skew), requires free space on Docker's data root of at least 3× the dump size, starts a throwaway PostgreSQL from the pinned image with `--network none`, a labelled temporary volume, and a random password, refuses (`version-mismatch`) a dump whose `pg-major:` tag is duplicated or malformed (anything but a two-digit major, 10–99), or missing from a run with a checksum manifest (both before any throwaway exists), or differs from the throwaway server's major (before `pg_restore`); a legacy run with a counts-only manifest and no tag is restored as before, restores it with `pg_restore --exit-on-error --no-owner --no-acl`, applies the same output settings, and compares every table count (including `django_migrations`) with the manifest first (`count-mismatch`) and then every content checksum (`checksum-mismatch`); the differing lines go to the run log. A manifest from an older script, whose lines are all `key<TAB>count`, is verified on counts alone with the original counts-only query (`content_checksums=0`); a manifest that mixes both line formats is refused (`manifest`). Because every user table is checksummed, `django_migrations` content is covered exactly. It requires the whole run to finish within 4 hours (RTO; every stage is capped against that budget and an exhausted budget is `slow`); the RTO includes the count and checksum pass after `pg_restore`, and the evidence's `restore_seconds` (start to the end of `pg_restore`) shows how much of `duration_seconds` the restore itself took. The throwaway container and volume are removed on every exit path; a removal failure is reported as `CRITICAL`. It never touches the production database or volume.
- **`gate`** exits 0 only when the restore evidence says `pass` and is at most 35 days old **and** the last backup is `ok` and at most 26 hours old; otherwise it exits 1 and names each unmet condition. Malformed timestamps fail closed.
- **`status`** prints the last backup status, the restore evidence, and the gate verdict.

| Exit | Meaning |
|------|---------|
| 0 | Success (gate: recovery is proven) |
| 1 | Gate not satisfied |
| 2 | Refused before any change: invalid configuration, unsafe file ownership or mode, unpinned or wrongly pinned image |
| 3 | Another backup operation holds the backup lock |
| 5 | Backup failed; `last-backup` has `result=failed:<stage>`: `setup` (cache volume or a still-running leftover Restic container), `repository` (unreachable, host key rejected, or stale-pending cleanup failed), `postgres` (zero or several PostgreSQL containers), `dump` (snapshot transaction, a `server_version_num` that is not a six-digit number (PostgreSQL 10+), an `is_superuser` that is neither `on` nor `off`, counting and checksumming, `pg_dump`, or storing the dump), `manifest` (no tables, no `public.django_migrations`, or storing the manifest), `globals` (`pg_dumpall --globals-only` or storing its output failed), `host-state` (the runtime file, routes directory, or route file is missing or not regular, a slot record is unusable or names a missing snapshot, or archiving or storing the host state failed), `verify` (snapshot IDs, `PGDMP` read-back, a host-state archive that does not read back with the runtime file, or a `globals.sql` that does not read back with its `-- PostgreSQL database cluster dump` line), `tag`, or `retention` (the run's complete snapshots are kept). The terminal never shows Restic or SSH output; `init` failures also exit 5 |
| 6 | Restore verification failed; `restore-verified` has `result=fail:<reason>`: `no-backup` (no complete dump), `manifest` (no dump with exactly one manifest, or an empty, malformed, mixed counts-only and checksum, or `django_migrations`-less manifest), `repository` (unreachable, `restic check` failed, unparseable listing, or a read failed), `stale` (older than 24h or future-dated), `setup` (disk space, volume inspection or creation, container start, readiness, an unreadable throwaway server version, or a refusal mid-run), `version-mismatch` (the dump's `pg-major:` tag differs from the throwaway server's major, is duplicated or malformed, or is missing from a run with a checksum manifest; `pg_restore` never ran), `restore` (`pg_restore` failed), `count` (counting failed), `count-mismatch`, `checksum-mismatch` (counts match but a table's content checksum differs), `cleanup`, `slow` (RTO exceeded), or `interrupted` (signal) |
| 129, 130, 143 | Hangup, interrupt, or termination before the operation started (afterwards a signal maps to 5 or 6) |

**Evidence.** The root-only (0700) directory `<state dir>/backup/` holds `last-backup` and `restore-verified`, each a mode-0600 `key=value` file published atomically. `last-backup` records the result, run, finish time, the dump, manifest, host-state, and globals snapshot IDs (`host_state_snapshot`, `globals_snapshot`), the server major (`pg_major`), and whether the globals hold role password hashes (`globals_role_passwords=1`, `0` for a role that is not a superuser, empty for any run that is not `ok`). `restore-verified` records the result, verification time, backup run, snapshot IDs, dump time and age, duration (`duration_seconds`, the whole run), the time to the end of `pg_restore` (`restore_seconds`, empty when the run stopped earlier), table count, whether content checksums were compared (`content_checksums=1`, `0` for a counts-only manifest, or empty when the manifest was refused or the run stopped before reading it), the dump's and the throwaway server's majors (`dump_pg_major`, empty for a dump without a `pg-major:` tag, and `restore_pg_major`), RPO/RTO, and its log. Per-run diagnostic logs (Restic, SSH, and PostgreSQL output) are kept in `<state dir>/backup/logs/` (0600). Like the deploy logs they are never rotated automatically: prune old ones deliberately as root and redact them before sharing.

**Real RPO.** A nightly run starts between 02:30 and 02:45 and the dump takes its own time, so successive recovery points are about 24 hours apart plus that jitter and the dump time; the gate tolerates 26 hours. One failed night means 48 hours or more without a new recovery point; `MawareethBackupUnhealthy` emails the operator when the last backup is not `ok` or its last success is older than 26 hours (see [Monitoring and alerting](#monitoring-and-alerting)).

**Backup gate.** `sudo deploy/backup.sh gate` must exit 0 before a new or rebuilt production host accepts irreplaceable writes.

### Manual restore runbook

For a real recovery (a rebuilt host, or a deliberate data rollback), run as root from the deployment checkout on a host with the runtime images loaded and the four secrets under `/etc/mawareeth` restored from escrow. Set `STATE` to the absolute state directory (default `<checkout>/deploy/runtime`; for any other one also `export MAWAREETH_RUNTIME_DIR="$STATE"`).

Two more things no backup holds, and `runtime.sh` and `release.sh` refuse without them:

- The release manifest, at `/root/release-manifest.json` (`root:root`, mode 0600), with the checkout at its commit and its image loaded. On an existing host it is the one of the routed slot (`COMMIT=` in `$STATE/slots/<slot>.env`), normally a copy of `/etc/mawareeth/release-manifest.json`. On a rebuilt host step 4 says which one.
- With `EDGE_MODE=cloudflare`, the files of `/etc/mawareeth/origin-tls` (see [Cloudflare edge](#cloudflare-edge) and, with `ORIGIN_CLIENT_AUTH=require`, [Authenticated Origin Pulls](#authenticated-origin-pulls)). A rebuilt host needs them before step 4.

0. **Data rollback while the app still runs:** stop new traffic and the writers first, so no deletion can be confirmed after the export, then refresh the deletion ledger from the still-running app container (routed slot, here `blue`), and only then stop the app:

   ```console
   docker compose -p mawareeth stop caddy
   systemctl stop mawareeth-support-outbox.timer mawareeth-support-outbox.service mawareeth-clear-sessions.timer mawareeth-clear-sessions.service
   systemctl stop mawareeth-public-api-metrics.timer mawareeth-public-api-metrics.service
   docker compose -p mawareeth exec -T app-blue python manage.py export_support_deletions > "$STATE/support-deletions.tsv.new" && chmod 0600 "$STATE/support-deletions.tsv.new" && mv -f "$STATE/support-deletions.tsv.new" "$STATE/support-deletions.tsv"
   merge_revocations() { touch "$STATE/api-key-revocations.tsv" && awk -F'\t' '!($1 in line) { order[++n] = $1 } !($1 in line) || NF > cols[$1] { line[$1] = $0; cols[$1] = NF } END { for (i = 1; i <= n; i++) print line[order[i]] }' "$STATE/api-key-revocations.tsv" "$STATE/api-key-revocations.tsv.new" > "$STATE/api-key-revocations.tsv.all" && chmod 0600 "$STATE/api-key-revocations.tsv.all" && mv -f "$STATE/api-key-revocations.tsv.all" "$STATE/api-key-revocations.tsv" && rm -f "$STATE/api-key-revocations.tsv.new"; }
   docker compose -p mawareeth exec -T app-blue python manage.py export_api_key_revocations > "$STATE/api-key-revocations.tsv.new" && merge_revocations
   ```

   `merge_revocations` only adds to the revocations file: a revocation and an erasure are final, so for each key the line the file already holds is kept, unless the export's line adds an erasure (a third column) to it. Nothing is dropped, even when the export comes from a database that is already restored. The deletion ledger export has no such protection. **When you start this runbook again after a restore that stopped in step 6 or later,** the running database is the restored one: do not repeat the `export_support_deletions` line, and in step 5 keep the volume copy and the final backup of the first pass instead of overwriting them with restored data.

   A failed export must stop the rollback until the cause is fixed; the previous file stays in place. On a rebuilt host there is nothing to refresh; see the residual risk in step 9.

1. Stop the remaining timers and the writers (a rebuilt host has no unit or container yet: skip this step). They stay stopped until step 10, and Caddy until the end of it:

   ```console
   systemctl stop mawareeth-backup.timer mawareeth-restore-check.timer mawareeth-backup.service mawareeth-restore-check.service
   systemctl stop mawareeth-support-outbox.timer mawareeth-clear-sessions.timer mawareeth-public-api-metrics.timer
   systemctl stop mawareeth-support-outbox.service mawareeth-clear-sessions.service mawareeth-public-api-metrics.service
   docker compose -p mawareeth stop app-blue app-green caddy
   ```

2. Define the helpers. Restic runs exactly like the script (secrets stay in mounted files, same SSH options) and holds `backup.lock` for each call. On a rebuilt host `runtime.env` is missing until step 4, which sets `PGU` and `PGD` again:

   ```console
   set -o pipefail
   STATE="${STATE:-$(realpath deploy/runtime)}"; LOCK="$STATE/backup.lock"; install -d -o root -g root -m 0700 "$STATE"
   U="$(sed -n 's/^STORAGE_BOX_USER=//p' /etc/mawareeth/backup.env)"; H="$(sed -n 's/^STORAGE_BOX_HOST=//p' /etc/mawareeth/backup.env)"
   P="$(sed -n 's/^RESTIC_REPOSITORY_PATH=//p' /etc/mawareeth/backup.env)"; IMAGE="$(sed -n 's/^RESTIC_IMAGE=//p' deploy/runtime-images.lock)"
   PGU="$(sed -n 's/^POSTGRES_USER=//p' /etc/mawareeth/runtime.env)"; PGD="$(sed -n 's/^POSTGRES_DB=//p' /etc/mawareeth/runtime.env)"
   restic() { RESTIC_REPOSITORY="sftp:$U@$H:$P" flock -n "$LOCK" docker run --rm -i -e RESTIC_REPOSITORY -e RESTIC_PASSWORD_FILE=/run/mawareeth/restic.password \
     -v /etc/mawareeth/restic.password:/run/mawareeth/restic.password:ro -v /etc/mawareeth/storagebox_ed25519:/run/mawareeth/storagebox_ed25519:ro \
     -v /etc/mawareeth/storagebox_known_hosts:/run/mawareeth/known_hosts:ro "$IMAGE" \
     -o "sftp.command=ssh -p 23 -i /run/mawareeth/storagebox_ed25519 -o UserKnownHostsFile=/run/mawareeth/known_hosts -o StrictHostKeyChecking=yes -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=30 -o ServerAliveInterval=30 -o ServerAliveCountMax=4 $U@$H -s sftp" "$@"; }
   pg() { docker exec -i "$(docker ps -q --filter label=com.docker.compose.project=mawareeth --filter label=com.docker.compose.service=postgres)" "$@"; }
   restic snapshots --tag complete
   ```

3. Choose the dump snapshot `ID` and the manifest snapshot `MANIFEST_ID` that share its `run:` tag, and the `host-state.tar` snapshot `HOST_ID` and `globals.sql` snapshot `GLOBALS_ID` of the same run (runs from before host-state archiving have no `HOST_ID`; recreate `runtime.env`, slot records, and routes by hand for those; runs from before globals archiving have no `GLOBALS_ID`). Note the dump's `pg-major:<N>` tag: restore only into a PostgreSQL of that major (`pg psql -X -A -t -U "$PGU" -d "$PGD" -c 'SHOW server_version_num'` divided by 10000, once PostgreSQL runs in step 6). For a major upgrade, restore into the old major first and upgrade afterwards. A dump without the tag predates it; check the image it was taken with by hand.
4. **Rebuilt host only:** restore the host state before `prepare`. It brings back `runtime.env`, the route, the slot records (with `.prev`), and the snapshots they name at their original absolute paths, owned by numeric IDs, so restore into the same paths as the old host. List the members first and confirm they are exactly this host's runtime file (default `etc/mawareeth/runtime.env`) and entries under `${STATE#/}`; if not, stop and align `MAWAREETH_RUNTIME_FILE` and the state directory with the old host. **The extract overwrites an existing `runtime.env`** (and any route or record already there), so keep a copy of any file you wrote by hand:

   ```console
   install -d -o root -g root -m 0700 /etc/mawareeth
   restic dump HOST_ID /host-state.tar | tar -t
   restic dump HOST_ID /host-state.tar | tar -x --numeric-owner -C /
   PGU="$(sed -n 's/^POSTGRES_USER=//p' /etc/mawareeth/runtime.env)"; PGD="$(sed -n 's/^POSTGRES_DB=//p' /etc/mawareeth/runtime.env)"
   grep ^COMMIT= "$STATE"/slots/*.env
   MAWAREETH_RELEASE_MANIFEST=/root/release-manifest.json deploy/runtime.sh status
   ```

   Then take the API key revocations and the support deletion ledger from the **newest** complete run, `NEWEST_HOST_ID`, whichever run you restore: both files only matter for what happened after the chosen dump. Skip this only when the chosen run is the newest.

   ```console
   restic dump NEWEST_HOST_ID /host-state.tar | tar -x --numeric-owner -C / "${STATE#/}/api-key-revocations.tsv" "${STATE#/}/support-deletions.tsv"
   ```

   `tar` says `Not found in archive` for a file the run does not have (runs from before these files were archived have neither). Take each file from the newest run that has it; see the residual risk in step 9 when none does.

   The release manifest for the `status` check, which you need before that command, is the `release-manifest.json` of the commit in the restored slot record of the routed slot (`COMMIT=` in `$STATE/slots/<slot>.env`): download the workflow's `release-manifest-<commit>` artifact, or your archived copy of it, as described in [Immutable release artifacts](#immutable-release-artifacts), and keep it root-only (mode 0600). The deploy journal is not archived: an absent journal means idle. The archive is a point-in-time copy taken without the deploy lock, so a backup that ran during a deploy can pair a new slot record with the old route. Check that `runtime.sh status` and the restored route and records agree (the routed slot's record names the release you mean to serve); if they disagree, fix them with the [Crash recovery](#crash-recovery) steps (`release.sh recover`, or its manual recovery fallback) before deploying. On a data rollback of an existing host, skip this step: its host state is current.
5. **Data rollback on an existing host: never destroy the current data.** (On a rebuilt host the volume is already new and empty: skip this step.) In this order:

   Check that the runtime can start again, because step 6 refuses otherwise and the volume is gone by then: `MAWAREETH_RELEASE_MANIFEST=/root/release-manifest.json deploy/runtime.sh status` succeeds, the manifest's commit is the routed slot's `COMMIT=`, and `$STATE/deploy.journal` says `phase=idle` or does not exist.

   If the app was not running in step 0 but PostgreSQL still is, read the revocations and the support deletions from the current database now (first paste the line that defines `merge_revocations` in step 0). As in step 0, do not do this for the deletions when the running database is already a restored one:

   ```console
   pg psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$PGU" -d "$PGD" > "$STATE/api-key-revocations.tsv.new" <<'SQL' && merge_revocations
   SELECT concat_ws(chr(9), key_hash, to_char(revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'), to_char((to_jsonb(k)->>'erased_at')::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')) FROM public_api_apikey AS k WHERE revoked_at IS NOT NULL ORDER BY id;
   SQL
   pg psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$PGU" -d "$PGD" > "$STATE/support-deletions.tsv.new" <<'SQL' && chmod 0600 "$STATE/support-deletions.tsv.new" && mv -f "$STATE/support-deletions.tsv.new" "$STATE/support-deletions.tsv"
   COPY (SELECT token_hash, number, reason, to_char(deleted_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') FROM support_ticketdeletion ORDER BY id) TO STDOUT;
   SQL
   ```

   The first statement also works on a database that has no `erased_at` column yet: its lines then have two columns.

   **Hold the chosen run before the final backup.** A backup ends with the retention, which keeps only the newest run of each day: the final backup would delete the run of last night that you are about to restore. Take `RUN` from the chosen dump's `run:<RUN>` tag. Tagging gives the snapshots new IDs, so take `ID`, `MANIFEST_ID` and `GLOBALS_ID` again from the list, which must show all the snapshots of the run (`--tag complete` no longer shows them):

   ```console
   restic tag --host mawareeth --tag "run:RUN" --add restore-source --remove complete
   restic snapshots --tag restore-source
   ```

   Take a final backup (`deploy/backup.sh backup`, with the timers still stopped) and require exit 0. Then stop PostgreSQL and remove its container, which would otherwise hold the volume (`docker compose -p mawareeth stop postgres && docker compose -p mawareeth rm -f postgres`), and keep the current volume: copy it into a retained volume such as `mawareeth-postgres-data-before-<date>`, under a name that `docker volume ls` does not show yet (`docker volume create mawareeth-postgres-data-before-<date>` then `docker run --rm --network none -v mawareeth-postgres-data:/from:ro -v mawareeth-postgres-data-before-<date>:/to IMAGE_POSTGRES sh -c 'cp -a /from/. /to/'`). Only after the copy is verified, remove `mawareeth-postgres-data` so `runtime.sh prepare` creates a fresh empty one.
6. Start only PostgreSQL on the empty volume. Export `MAWAREETH_RELEASE_MANIFEST` first, as in step 8, then run `deploy/runtime.sh prepare`, then `deploy/runtime.sh up --no-edge` with the release manifest (PostgreSQL and the routed slot, never Caddy), and stop the slot again (`docker compose -p mawareeth stop app-blue app-green`). A host with no slot record has no `up`: run `release.sh deploy --allow-contract` there (a bootstrap deploy, which checks no timers; on an empty database the plan holds every migration ever made, so the contract gate refuses without the option, and no older slot is serving that it could break). It opens the edge on the empty database for a moment, and must reach it over verified TLS. With `EDGE_MODE=cloudflare` that works with the host's DNS record or cloud firewall closed: keep visitors out until step 10. With `acme` Caddy first needs its certificate, so the DNS record and ports 80 and 443 must be open for this deploy; close them to visitors as soon as it ends, before the dump, until step 10. Then stop the edge and the slots again at once (`docker compose -p mawareeth stop caddy app-blue app-green`), and empty the database it migrated (`pg dropdb -U "$PGU" "$PGD" && pg createdb -U "$PGU" "$PGD"`, after step 2 defines `pg`). Then stream the dump in without writing it to disk:

   ```console
   restic dump ID /mawareeth.dump | pg pg_restore --exit-on-error --no-owner --no-acl -U "$PGU" -d "$PGD" && echo restored
   ```

   It must print `restored`.

7. Compare the counts, then the content checksums, with the manifest. The output settings must come first, exactly as in `backup.sh`, or the checksums of date, time, interval, float, `money`, and `bytea` columns differ:

   ```console
   restic dump MANIFEST_ID /manifest.tsv > /dev/shm/manifest.tsv
   pg psql -X -q -A -t -F "$(printf '\t')" -v ON_ERROR_STOP=1 -U "$PGU" -d "$PGD" > /dev/shm/restored.tsv <<'SQL'
   SET TimeZone = 'UTC';
   SET DateStyle = 'ISO, YMD';
   SET IntervalStyle = 'postgres';
   SET extra_float_digits = 1;
   SET bytea_output = 'hex';
   SET lc_monetary = 'C';
   SET search_path = '';
   SELECT format('SELECT %L, count(*), coalesce(sum((''x'' || left(md5(t.*::text), 16))::bit(64)::bigint::numeric), 0) FROM %I.%I AS t', CASE WHEN k ~ '[[:cntrl:]]' THEN 'hex:' || encode(convert_to(k, 'UTF8'), 'hex') ELSE k END, schemaname, tablename) FROM (SELECT schemaname, tablename, format('%I.%I', schemaname, tablename) AS k FROM pg_catalog.pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema') AND schemaname !~ '^pg_(toast_)?temp_') AS t ORDER BY schemaname, tablename \gexec
   SQL
   test -s /dev/shm/manifest.tsv && diff <(cut -f1,2 /dev/shm/manifest.tsv) <(cut -f1,2 /dev/shm/restored.tsv) && echo counts match
   test -s /dev/shm/manifest.tsv && diff /dev/shm/manifest.tsv /dev/shm/restored.tsv && echo checksums match
   rm -f /dev/shm/manifest.tsv /dev/shm/restored.tsv
   ```

   Both must match. A manifest with only two columns per line (`key<TAB>count`) was taken before content checksums: for it only the counts `diff` applies.

   **Roles and globals.** `globals.sql` is never restored automatically. The restore above uses `--no-owner --no-acl`, so the application needs only the `POSTGRES_USER` role that the PostgreSQL image creates. If the old cluster had extra roles, role settings, or tablespaces, read the file without writing it to disk (it holds role password hashes) and recreate only what is missing, by hand, after review: `restic dump GLOBALS_ID /globals.sql | less`. Do not pipe it into `psql` wholesale: it also re-creates the existing superuser and would fail or overwrite its password.

8. Start the matching release without the edge. Caddy and the timers stay stopped, so nothing reaches the restored data. `migrate` changes nothing for a backup of the same release; the last command must succeed (repeat it for a few seconds while the slot starts). Replace `blue` with the routed slot, here and below:

   ```console
   export MAWAREETH_RELEASE_MANIFEST=/root/release-manifest.json
   deploy/runtime.sh up --no-edge
   docker compose -p mawareeth exec -T app-blue python manage.py migrate --noinput
   docker compose -p mawareeth exec -T app-blue python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready/', timeout=3)"
   ```

   Moving to another release is a normal deploy after step 10.

9. Before reopening writes, delete the expired prefill links the backup brought back:

   ```console
   docker compose -p mawareeth exec -T app-blue python manage.py purge_prefill_tokens
   ```

   Replay the support deletions, so Tickets deleted after the chosen backup are deleted again (and their pending outbox emails cannot be sent):

   ```console
   [ -f "$STATE/support-deletions.tsv" ] && docker compose -p mawareeth exec -T app-blue python manage.py replay_support_deletions < "$STATE/support-deletions.tsv"
   ```

   If the file exists, run the replay and require exit 0 and a `support_replay entries=N deleted=N` line. If it does not exist (a rebuilt host whose backups do not hold it), skip the replay and record the residual risk below. Any malformed line aborts with an error and changes nothing; fix the file and run it again (it is safe to repeat). **Residual risk:** on a rebuilt host the ledger file is the copy in the newest off-site backup (step 4), so deletions made after that copy cannot be replayed; the 400-day ledger inside older backups still covers deletions made before them.

   Then reapply the API key revocations and erasures, so a key revoked after the chosen backup does not work again and details erased since do not stay back:

   ```console
   docker compose -p mawareeth exec -T app-blue python manage.py replay_api_key_revocations < "$STATE/api-key-revocations.tsv"
   ```

   Require exit 0 and an `api_key_replay entries=N revoked=N created=N erased=N` line, then run the same command again and require `revoked=0 created=0 erased=0`. An erased key has its name, contact reference and admin log entries erased again, at the original times. A revoked key is answered 401 by the API and the MCP server, never given the free limit. A key issued and revoked after the backup is stored as revoked under the name `Restored revocation`, or `Erased` if its details were erased. Any malformed line aborts and changes nothing. `No such file or directory` means that nothing was replayed: check `STATE` and step 4, and go on without the file only when no backup holds it. A key issued after the backup and not revoked is gone: it is answered with the free limit, so issue its owner a new one. **Residual risk:** on an existing host nothing is lost when step 0 or step 5 read the current database; when neither could, revocations made since the last daily copy cannot be replayed. On a rebuilt host, revocations made after the newest backup cannot be replayed, and when you restore an older dump than the newest, also not those made between the last daily copy (between 00:00 and 01:00) and that backup. With both timers healthy this is a window of up to about 27 hours before the loss; it is longer if backups or the daily run were failing. A key revoked in the window works again (or, if it was issued after the backup, gets the free limit) until you revoke it: check `/admin/` against your own records. Copying a revocation off-site at once closes the window for it (see [API keys](#api-keys)). Usage counted after the backup is lost, and so are changes to a quota, name or contact and a Ticket's link to its key. An erasure is at risk in the same windows: the name and contact of a key erased then come back with an older dump, so erase it again on its page.

   **With a release older than erasure** the replay refuses a file that holds one (`malformed line N`) and changes nothing. Give it the first two columns, then erase the details in the database itself, so that they are gone before step 10 takes a backup and opens the edge:

   ```console
   cut -f1,2 "$STATE/api-key-revocations.tsv" | docker compose -p mawareeth exec -T app-blue python manage.py replay_api_key_revocations
   { printf 'BEGIN;\nCREATE TEMP TABLE erased (key_hash text);\nCOPY erased FROM STDIN;\n'; awk -F'\t' 'NF == 3 { print $1 }' "$STATE/api-key-revocations.tsv"; printf '\\.\n'; cat <<'SQL'; } | pg psql -X -v ON_ERROR_STOP=1 -U "$PGU" -d "$PGD"
   UPDATE django_admin_log AS l SET object_repr = 'Erased (#' || l.object_id || ')' FROM django_content_type AS c, public_api_apikey AS k, erased AS e WHERE c.id = l.content_type_id AND c.app_label = 'public_api' AND c.model = 'apikey' AND l.object_id = k.id::text AND k.key_hash = e.key_hash;
   UPDATE public_api_apikey SET name = 'Erased', contact_reference = '' WHERE key_hash IN (SELECT key_hash FROM erased);
   COMMIT;
   SQL
   ```

   It must end with `COMMIT`, and the second `UPDATE` must count the lines of the file with three columns. The replay and `restore_check` of such a release print no `erased=`. Keep the file, and run the full replay once a release with erasure is deployed. Until then do not edit an erased key in the admin. The export of the older release has no third column, so the daily run of this checkout refuses it and leaves the file as it is. The `monitor.sh` of a checkout that old does not: it would replace the file and lose the erasures, so copy the file aside before using one.

   Only after both replays, run the application restore check and require exit 0:

   ```console
   docker compose -p mawareeth exec -T app-blue python manage.py restore_check
   ```

   It is read-only: it checks migrations, snapshot decoding, names, revisions, owners, references and the image's locale catalogs, and counts the new tables. Compare snapshot-version and share/invite state counts with the source database when you still have it. Failed Saved cases are identified only by primary key.
   - `prefill tokens=N expired=N` counts the prefill links; `expired` above 0 is a failure: run `purge_prefill_tokens` again.
   - `api_keys active=N revoked=N erased=N usage_rows=N` shows what the database holds of the API keys and their usage.
   - `support tickets=N pending=N failed=N ledger=N unreplayed=0 sequence_ok=1`: `unreplayed` counts restored Tickets whose reply-token hash is in the deletion ledger (a deletion the replay did not apply); `sequence_ok=0` means the Ticket number sequence is behind the ledger, so a new Ticket could reuse a deleted number. Either one fails the check: run the replay again. The pending emails of deleted Tickets must be gone before the outbox can send again.
   - `unresolved_preset=id@version` is a Saved case or prefill link pinned to a Country preset version this image does not have: restore with the release that has it. `presets live=N` must be above 0.

   Last, confirm that the preset, checklist, `i18n` and catalog files of the running slot are those of the manifest's image. The two lines must be identical (`restore_check` prints the same one):

   ```console
   docker compose -p mawareeth exec -T app-blue python -m mawareeth.release_files
   docker run --rm --network none "$(sed -n 's/^IMAGE=//p' "$STATE/slots/blue.env")" python -m mawareeth.release_files
   ```

10. Only after step 9 passed, take and verify a new backup, start the timers, and last open the edge. Each command needs the one before it, so a failure keeps the edge closed:

    ```console
    deploy/backup.sh backup && deploy/backup.sh verify-restore && deploy/backup.sh gate \
      && systemctl start mawareeth-backup.timer mawareeth-restore-check.timer mawareeth-support-outbox.timer mawareeth-clear-sessions.timer mawareeth-public-api-metrics.timer \
      && deploy/runtime.sh up
    ```

    A rebuilt host has no units yet: put `deploy/backup.sh install && deploy/monitor.sh install` in the place of the `systemctl start`. `runtime.sh up` starts Caddy; verify the edge as after a reboot (see [Reboots](#routes-slot-records-and-runtime-commands)). Keep the retained volume until the restored data has been accepted, then remove it in a separately approved step, and give the held run back to the normal retention: `restic tag --host mawareeth --tag restore-source --add complete --remove restore-source`.

### Support data retention and deletion

Support Tickets hold what a visitor typed (topic, message, email, Locale, optional Case link). They are kept only as long as needed, and all deletion goes through one code path (`support/deletion.py`): it locks the Ticket, writes an opaque ledger row (`support.TicketDeletion`: SHA-256 of the reply token, the Ticket number, the reason and times; no email, body, topic, locale or Case link) and deletes the Ticket with its messages, outbox rows and reply token.

| What | Period | Setting in `mawareeth/settings.py` |
|------|--------|------------------------------------|
| Closed Tickets | deleted 12 months after closing (calendar months, UTC; reopening clears the closing time) | `SUPPORT_CLOSED_TICKET_RETENTION_MONTHS` |
| Body of sent outbox emails | cleared 30 days after sending (the `message_id` stays for threading; pending, sending and failed rows are never cleared) | `SUPPORT_SENT_PAYLOAD_DAYS` |
| Prefill links (`public_api.PrefillToken`: a token hash and a family without names; the family is deleted when the link is redeemed) | the link is valid 7 days; the row is deleted by the first daily run after that | `LIFETIME` in `public_api/prefill.py` |
| API usage counts (`public_api.UsageCounter`: the key, the UTC month and a count, nothing else) | deleted once the month ended 24 months ago, by the daily run | `PUBLIC_API_USAGE_RETENTION_MONTHS` |
| API keys (`public_api.ApiKey`: name, contact reference, SHA-256 of the key, quota and times) | never deleted; the name and contact reference are erased on request (see *Deletion on request*) | not a setting |
| Contact and public API admission windows (an HMAC of the client address, or of a key's hash, and a count) | deleted once older than 2 hours, by the daily run | `SUPPORT_CONTACT_WINDOW_HOURS` |
| Deletion ledger rows | pruned after 400 days (longer than the oldest kept backup: Restic keeps 6 monthly) | `SUPPORT_DELETION_LEDGER_DAYS` |
| Deletion confirmation link | valid 7 days | `SUPPORT_DELETION_LINK_DAYS` |
| Support signal counters (`support.SupportSignal`, per-minute outcome counts, no content) | deleted after 2 days (`SIGNAL_DAYS` in `support/deletion.py`); the alerts read the last hour | not a setting |

**Commands** (all run in the active slot's container):

- `python manage.py purge_support_data [--limit 500] [--max-seconds 240]` runs daily from `mawareeth-clear-sessions.timer`. It purges due Tickets (one transaction each, re-checked under the row lock), clears sent payloads, deletes old Contact and public API admission windows, prunes the ledger, deletes support signal rows older than 2 days and turns expired `link_sent` requests into `unverified`. It prints `support_purge tickets=N payloads=N windows=N ledger=N links=N signals=N`; a database failure exits non-zero with `database unreachable: <class>`. Running it twice is a no-op.
- `python manage.py purge_prefill_tokens` runs daily from the same timer. It deletes the prefill links at or past their expiry and prints `prefill_purge tokens=N`; a database failure exits non-zero with `database unreachable: <class>`. Running it twice is a no-op. `monitor.sh clear-sessions` then writes `mawareeth-prefill-cleanup.prom` with `mawareeth_prefill_cleanup_last_success_timestamp_seconds` and `mawareeth_prefill_cleanup_tokens_deleted`; a failed run leaves the old time, so `MawareethPrefillCleanupStale` fires once it is 36 hours old.
- The clear-sessions unit's deadline (`TimeoutStartSec`) is longer than its 7 commands together, each of which may use its whole `MAWAREETH_CLEAR_SESSIONS_TIMEOUT` (300s by default, so 2525s), and its start limit (3 starts in 10875s) holds three such runs with their 900s restart delays, so a failure that repeats still ends `failed`.
- `python manage.py export_api_key_revocations` prints the revoked keys, one line each: `<key_hash> <revoked_at as YYYY-MM-DDTHH:MM:SSZ>`, tab separated, with a third column `<erased_at>` in the same format for a key whose details were erased. It holds no personal detail. `monitor.sh clear-sessions` validates every line and writes `$STATE/api-key-revocations.tsv` atomically with mode 0600; on any failure the old file is left untouched and the unit fails. The nightly backup archives the file off-site with the host state. `clear-sessions` also refuses, leaving the file untouched, an export (an empty one too) that lacks a key or an erasure the file holds, as from a restored database: run the replay first.
- `python manage.py replay_api_key_revocations < file` reads that format, validates every line first and revokes every listed key that is active, at its listed time, and stores as revoked every one the database does not hold; a key listed with an erasure time has its details erased again. It prints `api_key_replay entries=N revoked=N created=N erased=N`; running it twice changes nothing. The runbook step 9 above uses it.
- `python manage.py purge_api_usage` runs daily from the same timer. It deletes the usage counts past their retention and prints `api_usage_purge rows=N`.
- `python manage.py export_support_deletions` prints the ledger, one tab-separated line per row: `<token_hash> <number> <reason> <deleted_at as YYYY-MM-DDTHH:MM:SSZ>`. `monitor.sh clear-sessions` validates every line and writes `$STATE/support-deletions.tsv` atomically with mode 0600; on any failure the old file is left untouched and the unit fails.
- `python manage.py replay_support_deletions < file` reads that format from stdin, validates every line first (a malformed line aborts and changes nothing), reinserts missing ledger rows and deletes every Ticket whose reply-token hash is listed. It prints `support_replay entries=N deleted=N`, and then moves the Ticket number sequence past the highest Ticket and ledger number (PostgreSQL `setval`), so a restore never reissues a number that was deleted after the backup. The runbook step 9 above uses it. Tickets are matched by the token hash, never by number: a restore rewinds the Ticket number sequence, so a number can be reissued to a new visitor.

**Deletion on request (owner, `/admin/` Tickets).** A request is honoured only if it came from the Ticket's own email address or the address confirmed a link. On the Ticket page, choose one of:

- *Record a request that is not verified*: sets the Ticket to `unverified`; nothing is deleted.
- *Email a confirmation link*: sends the Ticket address a link `/<locale>/support/delete/#<token>` in the Ticket's Locale, valid 7 days. Only the token's SHA-256 is stored on the Ticket, and the stored message shows `[link]`; the raw token exists only in the outbox email body, cleared 30 days after delivery. The visitor opens the page and presses one button (opening the page never deletes, so link scanners cannot confirm); the page calls `POST /api/v1/support/deletion/confirm/` (CSRF-protected, throttled 20 per hour per client).
- *Delete now*: use only when the request came from the Ticket's own email address (for example, the visitor replied to the Ticket email). Deletes immediately with reason `request`.

A reply and a deletion action cannot be sent together. Do the deletion within 30 days of the request. The ledger is visible, read-only and owner-only, under *Ticket deletions*.

**Deletion on request for an API key (owner, `/admin/` API keys).** A request is honoured only if it came from the key's contact or from the address of its Ticket; do it within 30 days.

1. Look for a key **before** the Ticket is deleted, because the link goes with the Ticket (and before emailing a confirmation link, which lets the visitor delete it). The Ticket page shows the key it points to; also look through the *Contact reference* column of the key list, for keys that were replaced or issued without a Ticket.
2. On each key's page follow *Erase the holder's details* and confirm. The key is revoked, its name becomes `Erased`, its contact reference is emptied and its admin log entries no longer hold the name. It cannot be undone. The number, hash, quota, times, monthly usage and Ticket links stay, so billing totals do not change.
3. Copy the erasure off-site at once, without waiting for the Ticket: `sudo deploy/monitor.sh clear-sessions && sudo deploy/backup.sh backup`.
4. Delete the Ticket as above. *Delete now* only if the request came from the Ticket's own address; otherwise email the confirmation link.

**What erasure of a key cannot retract:** backups taken before it (for about 6 months at most while the nightly backups run: the Restic retention runs only after a successful backup), a run held with `restore-source` and a retained PostgreSQL volume until they are removed, CSV files exported before it, and invoices.

**What deletion cannot retract:** mail already handed to SMTP, copies in the visitor's mailbox, WhatsApp chats (they stay in WhatsApp), and Brevo's own copies of delivered mail. Brevo's retention is a recorded open question for the owner.

**Privacy facts for the legal page owner (Epic 12):** closed Tickets are kept 12 months after closing; deletion on request is done within 30 days; requests go through Contact or by replying to the Ticket email; a request is honoured only from the Ticket's own email or after confirming a link sent to it; email goes through Brevo; WhatsApp chats stay in WhatsApp. The published privacy text is not edited by this story (see `deferred-work.md`, Story 13.5).

For API keys: the name and contact reference are kept until the holder asks for their erasure; a request is honoured only from the key's contact or its Ticket's address, within 30 days; the key is then revoked, and its number, hash, quota, times and Ticket links are kept, with monthly usage counts for 24 months; backups keep the erased details for about 6 months at most, while the nightly backups run; exported usage files and invoices are not changed.

### API keys

The public API and the MCP server are free within a limit per address. A higher quota needs an API key, which only the owner handles, in `/admin/` under *API keys*.

- **Issue.** On the "API access" Ticket, follow *Issue an API key* (or use *Add* under API keys), and give a name, a contact reference and the quota in requests an hour. The next page shows the key **once**. Only its SHA-256 is stored, so a lost key cannot be recovered. Do not reload that page: it would issue a second key.
- **Hand over** the key over a channel you trust with a secret. Never by Ticket, reply or support email (a reply that holds a key is refused), and never paste it into a name, a contact reference or a note.
- **Change** the quota, name or contact on the key's page. It applies to the next request, but every call made earlier in the same hour counts, those refused as over the quota too, so a raised quota may only help from the next full hour.
- **Revoke** with the *Revoke this key* box. The next request is answered 401, not moved to the free limit. A revocation is final and a key is never deleted. Then copy the revocation off-site, so that it survives the loss of the host; otherwise that waits for the daily run and the nightly backup:

  ```console
  sudo deploy/monitor.sh clear-sessions && sudo deploy/backup.sh backup
  ```

- **Erase the holder's details** when they ask for it: see *Deletion on request for an API key* above.
- **Replace** a lost or leaked key: revoke it and issue a new one from the same Ticket, which then points to the new key. If a visitor pastes a key into a Ticket, revoke it and issue a new one.
- **Invoice** by hand. The key's page shows the billable requests by UTC month (a calculation answered with a result or a refusal; lists, errors, 401, 429 and 503 are not counted). *Export as CSV* gives one key, and *Export all usage (CSV)* on the list gives every key that has usage. The product holds no price, payment or invoice.

### Known limits (deferred)

- The host holds the repository password and an SSH key with write access, so a compromised host can delete or prune the backups; the repository is not append-only (append-only or object-locked storage is deferred).
- Only the application database is restored and verified. Roles and other cluster globals are archived as `globals.sql` but are never restored automatically (restores use `--no-owner --no-acl`; see the runbook), and host state is archived only partly: `host-state.tar` holds `runtime.env`, slot records, routes, the snapshots the records name, the API key revocations and the support deletion ledger, but not the deploy journal or the other `/etc/mawareeth` secrets (keep those in escrow). Restoring host state is a manual runbook step (no automated command), and so is a full host rebuild.
- The host-state archive is taken without the deploy lock. A deploy that overlaps the nightly backup can change a record, route, or snapshot while it is read and fail that night's run (`failed:host-state`); rerun `backup.sh backup` after the deploy.
- The checksum reads and detoasts every row of every table, so it lengthens both the nightly snapshot transaction (and with it how long old row versions are held) and the restore check, roughly in proportion to the database size. Columns whose text differs between clusters for identical data, such as `oid` or `reg*` columns or large-object references, would report `checksum-mismatch` after a correct restore; Django's schema has none, so a new table with such a column needs this revisited.
- Content checksums detect corruption, not tampering (a sum of 64-bit hash prefixes); the archive's integrity rests on Restic's authenticated encryption. Runs from before content checksums are verified on counts alone. No application-level check (such as `manage.py migrate --check`) runs against the restored database: it would need networking and runtime secrets in the throwaway, and the checksums already cover `django_migrations` content exactly.
- There is no WAL archiving or point-in-time recovery (see Real RPO).
- Alerting on failed or stale backups and restore checks is in [Monitoring and alerting](#monitoring-and-alerting). Logs under `<state dir>/backup/logs/` are pruned manually.

## Monitoring and alerting

Mawareeth reuses SCDF's monitoring stack instead of running its own. This host runs only Ubuntu's `prometheus-node-exporter`, bound to its Tailscale IPv4 on port 9100. SCDF's Prometheus and Alertmanager on `p1` scrape it over Tailscale and email SCDF's existing `SMTP_TO` address through a `project=mawareeth` route. Better Stack probes the public readiness endpoint from outside, and a Better Stack heartbeat watches `p1` itself: the always-firing `MawareethWatchdog` pings it, and Better Stack alerts when the pings stop. Prometheus and Alertmanager never run on this host, and port 9100 is never public: the Hetzner cloud firewall is unchanged, and UFW admits 9100/tcp only `in on tailscale0` from `100.64.0.0/10`. Run every command as root. `monitor.sh` never takes the deploy or backup locks and never touches slots, routes, or the database.

### Host setup

1. **Install.** `sudo deploy/monitor.sh install` first requires `ufw status` to report `Status: active` (otherwise it exits 1 before changing anything; run the host baseline first). It then does the following:
   - Adds Tailscale's official signed noble repository (`/etc/apt/keyrings/tailscale-archive-keyring.gpg`, `/etc/apt/sources.list.d/tailscale.list`). It downloads the signing key to a temporary file first and installs it only if it holds exactly one primary key with the pinned fingerprint `2596A99EAAB33821893C0A79458CA832957F5868` (Tailscale Inc. package repository signing key); otherwise it exits 1 naming the pin and installs nothing new: a fresh host gets no keyring, apt source, or temporary file, and an existing keyring and source stay unchanged. `bootstrap-host.sh` does the same for Docker's key, pinned to `9DC858229FC7DD38854AE2D88D81803C0EBFCD88` (Docker Release (CE deb)) and refusing before `docker.list` is written. To rotate a pin, check the new key's fingerprint against the vendor's published one, then update the constant (`tailscale_key_fingerprint` in `monitor.sh`, `docker_key_fingerprint` in `bootstrap-host.sh`), the matching key in `deploy/tests/fixtures/`, and the fingerprint literals in `deploy/tests/test_host_baseline.sh` and `deploy/tests/test_monitor.sh`.
   - Installs `tailscale` and `prometheus-node-exporter` (the exporter comes from the Ubuntu archive).
   - Writes `/usr/local/sbin/mawareeth-node-exporter` and the drop-in `/etc/systemd/system/prometheus-node-exporter.service.d/10-mawareeth.conf` (`After=tailscaled.service`, `Restart=always`, `RestartSec=15`). The wrapper reads `tailscale ip -4` and starts the exporter with `--web.listen-address=<that IP>:9100 --collector.textfile.directory=/var/lib/prometheus/node-exporter --collector.systemd`. The systemd collector (off by default in node_exporter) publishes `node_systemd_unit_state` for `MawareethSystemdUnitFailed`; its default exclude list already drops automount, device, mount, scope, and slice units. It adds about 5 series per unit (one per state), a few hundred on this host. Without a Tailscale IPv4 in `100.64.0.0/10` it exits 1 and systemd retries every 15 seconds. It never falls back to `0.0.0.0` or another address. The drop-in replaces the packaged `ExecStart`, so `ARGS` in `/etc/default/prometheus-node-exporter` is ignored.
   - Adds the UFW rule `allow in on tailscale0 from 100.64.0.0/10 to any port 9100 proto tcp`.
   - Adds the UFW rule `allow in on tailscale0 from 100.64.0.0/10 to any port 22 proto tcp`, so administrators can SSH over the tailnet from any public address (see [Access, patching, and break-glass](#access-patching-and-break-glass)).
   - Writes `/etc/systemd/journald.conf.d/50-mawareeth.conf` (`SystemMaxUse=500M`, `SystemKeepFree=1G`, `MaxRetentionSec=30day`) and restarts journald.
   - Writes and enables `mawareeth-monitor-collect.{service,timer}` (`OnCalendar=*:0/5`, `Persistent=true`).
   - Writes and enables `mawareeth-github-token-check.{service,timer}` (`OnCalendar=daily`, `RandomizedDelaySec=1h`, `Persistent=true`), runs one [token check](#github-read-token-check), and publishes the first metrics, so `mawareeth.prom` already holds the certificate and token series. A host without `/etc/mawareeth/github-read.token` yet records `result=missing` and `MawareethGithubTokenUnhealthy` fires until the token is installed.
   - Writes and enables `mawareeth-clear-sessions.{service,timer}` (`OnCalendar=daily`, `RandomizedDelaySec=1h`, `Persistent=true`). The service runs `monitor.sh clear-sessions`, which finds the active slot from the persisted route and runs `python manage.py clearsessions` and then `python manage.py purge_metric_markers` (deletes once-per-Case metric dedup markers older than 30 days) and then `python manage.py purge_support_data` in that slot's container, and finally copies the support deletion ledger (`export_support_deletions`) to `$STATE/support-deletions.tsv` (see [Support data retention and deletion](#support-data-retention-and-deletion)), then copies the revoked API keys (`export_api_key_revocations`) to `$STATE/api-key-revocations.tsv`, and last runs `python manage.py purge_prefill_tokens` (deletes expired prefill links, then publishes when and how many) and `python manage.py purge_api_usage` (deletes old API usage counts). Without it, expired anonymous interview cases (24 hours idle) and logged-in sessions stay in the database forever. A failed run leaves the unit failed, so `MawareethSystemdUnitFailed` fires; fix the cause (usually no running `app-<slot>` container during a deploy) and run `sudo deploy/monitor.sh clear-sessions` again. After the ledger copy succeeds it writes `mawareeth-support-cleanup.prom` with `mawareeth_support_cleanup_last_success_timestamp_seconds` (the service needs `MAWAREETH_TEXTFILE_DIR`, which `install` sets); a failed run leaves the old value, so `MawareethSupportCleanupStale` fires once it is 36 hours old. Exit codes: 0 cleaned, 1 could not clean, 2 refused.
   - Writes and enables `mawareeth-public-api-metrics.{service,timer}` (`OnCalendar=*:0/5`, `Persistent=true`). The service runs `monitor.sh public-api-metrics`, which publishes the [public API metrics](#public-api-metrics).
   - Writes and enables `mawareeth-support-outbox.{service,timer}` (`OnCalendar=*:0/5`, `Persistent=true`). The service runs `monitor.sh support-outbox`, which finds the active slot from the persisted route, runs `python manage.py send_support_outbox` in that slot's container (it sends due support emails, retries failed ones with backoff, and marks rows older than 24 hours failed), and then runs `python manage.py support_metrics` in the same container and atomically writes `mawareeth-support.prom` in the textfile directory with `mawareeth_support_outbox_failed`, `mawareeth_support_outbox_last_success_timestamp_seconds` and the series listed under [Support metrics](#support-metrics). Every `support_metrics` line is checked against a strict pattern (known metric names, label values `[a-z_]{1,16}`, numeric values); a malformed line, or a missing backlog gauge, fails the run with exit 1 and leaves the file unchanged. A failed run publishes nothing new, so the timestamp goes stale. Exit codes: 0 ran, 1 could not run, 2 refused. Delivery is at-least-once: if SMTP accepts a message and the process dies before the row is marked sent, the row is sent again with the same Message-ID. Each new Ticket and each stored visitor reply also queues a content-free email to `SUPPORT_STAFF_EMAIL` (default `support@mawareeth.com`) through the same outbox, sent by this timer and never inside the Contact or webhook request: the event, Ticket number, topic code and admin link only, with `Reply-To` set to the no-reply address.

   Re-run `install` after moving the checkout, and on an existing host whenever a release adds a timer. `release.sh deploy` refuses (exit 2) while any of these timers is inactive, so a release that adds one fails before changing anything until `install` has been run from that release's checkout (`git -C /srv/mawareeth checkout <sha>`, then `sudo deploy/monitor.sh install`, then deploy again); the new service may fail until the release is live, which clears on its next run. Re-running it also upgrades a host whose wrapper predates a flag (such as `--collector.systemd`): it rewrites the wrapper and restarts the exporter.
2. **Join the tailnet interactively.** Run `sudo tailscale up --hostname=mawareeth-prod` and open the printed login URL as an SCDF tailnet admin. Never pass an auth key on the command line, and never put one in this repository, CI, or a log. In the Tailscale admin console, disable key expiry for this node, and restrict the tailnet ACL so that only `p1` may reach `mawareeth-prod:9100` and only administrators' devices may reach `mawareeth-prod:22`. Then run `sudo systemctl restart prometheus-node-exporter` (otherwise it starts within 15 seconds anyway).
3. **Check the host.** All of these must hold:
   - `tailscale ip -4` prints a `100.x` address.
   - `sudo ss -ltnp 'sport = :9100'` shows only that address, never `0.0.0.0` or `*`.
   - `sudo ufw status numbered` shows 9100/tcp only on `tailscale0` from `100.64.0.0/10`, and 22/tcp on `tailscale0` from `100.64.0.0/10` besides the public SSH allow-list.
   - From an administrator's tailnet device, `ssh mawareeth-admin@mawareeth-prod` (or the `100.x` address) connects.
   - `curl -s http://$(tailscale ip -4):9100/metrics | grep '^mawareeth_'` lists the eleven metrics, plus one `mawareeth_origin_certificate_expiry_timestamp_seconds` series per origin certificate file on the host.
   - `curl -s http://$(tailscale ip -4):9100/metrics | grep -c '^node_systemd_unit_state'` prints a number above 0 (the systemd collector is on).
   - `curl -s http://$(tailscale ip -4):9100/metrics | grep -oE '^node_(vmstat_oom_kill|timex_sync_status|filesystem_files|filesystem_readonly)' | sort -u` prints all four names (the host-health rules need them).
   - `systemctl list-timers mawareeth-monitor-collect.timer mawareeth-github-token-check.timer mawareeth-clear-sessions.timer mawareeth-support-outbox.timer mawareeth-public-api-metrics.timer` shows all five timers.

**Collector.** `monitor.sh collect` runs every 5 minutes. It reads `<state dir>/backup/last-backup` and `restore-verified` with the same strict reader as `backup.sh gate`: root-owned, mode 0600, `key=value` lines. It then atomically writes `/var/lib/prometheus/node-exporter/mawareeth.prom` (0644). That file holds these gauges:
- `mawareeth_backup_last_result_ok` and `mawareeth_backup_last_ok_timestamp_seconds` (the finish time when the result is `ok`).
- `mawareeth_backup_last_archives_complete`: 1 only when the backup record is usable, `ok`, and its `host_state_snapshot` and `globals_snapshot` are both 64-hex Restic IDs; otherwise 0.
- `mawareeth_restore_last_result_pass` and `mawareeth_restore_last_pass_timestamp_seconds` (the verification time when the result is `pass`).
- `mawareeth_drill_active_code` (the code of the active alert-path drill, otherwise 0) and `mawareeth_drill_last_pass_timestamp_seconds` (the last passed drill), read from `<state dir>/monitor/drill` (see [Alert-path drill](#alert-path-drill)).
- `mawareeth_origin_certificate_expiry_timestamp_seconds{file="..."}`: for each of `cert.pem`, `aop-ca.pem` and `aop-client.pem` that exists in `/etc/mawareeth/origin-tls`, the earliest `notAfter` across the file's certificates. It is 0 when the file cannot be read: unparsable, not a root-owned `0600` or `0644` regular file, a symlink, or `openssl` is missing. A file that does not exist (`acme` mode, or AOP never set up) has no series. AOP files left behind with `ORIGIN_CLIENT_AUTH=off` are still monitored, so remove them.
- `mawareeth_github_token_usable`, `mawareeth_github_token_last_ok_timestamp_seconds` and `mawareeth_github_token_expiry_timestamp_seconds`, read from `<state dir>/monitor/github-token` (see [GitHub read token check](#github-read-token-check)).
- `mawareeth_monitor_collect_timestamp_seconds`.

A missing, mis-owned, or malformed record, or one with a non-decimal epoch, publishes 0, so the matching alert fires. The collector still exits 0 in that case, and it never uses the network. Ages and expiries are judged by the rules on `p1` (`time() - metric`). `monitor.sh status` prints what a collect would publish, the current file, the drill state, and the token check record. Exit codes: 0 success, 1 an install, drill, or token check write step failed, 2 refused (bad input or environment), 3 another monitor operation holds `<state dir>/monitor.lock`.

**Upgrading an existing host.** Re-run `sudo deploy/monitor.sh install` on the host first, then copy `mawareeth-alerts.yml` to `p1` and reload the rules. A new rule using `absent()`, such as `MawareethGithubTokenUnhealthy`, fires if the rules arrive before the host publishes the metric.

**Upgrade note: `SUPPORT_REPLY_DOMAIN`.** This key is new and required. On an existing host, add `SUPPORT_REPLY_DOMAIN=<lowercase hostname for Ticket reply addresses>` to `/etc/mawareeth/runtime.env` before the next deploy. Adding it changes the runtime snapshot hash, so deploy with `--rotate-config` (see [Rotating runtime configuration](#rotating-runtime-configuration)); a plain deploy refuses.

<a id="inbound-email-replies"></a>
**Inbound email replies (Story 13.4).** Every support email carries Reply-To `t-<token>@<SUPPORT_REPLY_DOMAIN>`. To receive the visitor's answer:

1. Point the MX records of `SUPPORT_REPLY_DOMAIN` at Brevo inbound parsing and add that domain in Brevo (Inbound parsing).
2. Generate a secret of 32-128 characters from `A-Z a-z 0-9 _ -` (for example `openssl rand -hex 32`) and set `SUPPORT_INBOUND_SECRETS=<secret>` in `/etc/mawareeth/runtime.env`. Adding the key changes the runtime snapshot hash, so deploy with `--rotate-config`.
3. Set the Brevo inbound webhook URL to `https://<DOMAIN>/api/v1/support/inbound/<secret>/`.

With no secret configured, or a wrong one, the endpoint answers 404 for every method. The Ticket is chosen only from the reply token in the recipient address; replies are stored once per `MessageId`, a closed Ticket reopens, attachments are dropped and the visitor is told so in the thread.

*Rotating the secret.* (1) Add the new secret as a second entry (`SUPPORT_INBOUND_SECRETS=<current>,<new>`) and deploy with `--rotate-config`; both are accepted. (2) Switch the Brevo webhook URL to the new secret. (3) Remove the old entry and deploy with `--rotate-config` again.

*Log redaction.* The secret is part of the URL path, so it is redacted everywhere: the Django console log, the gunicorn access log (`mawareeth.gunicorn_logging.RedactingLogger`) and the Caddy access log (a `log default` filter in `deploy/Caddyfile`) show `/support/inbound/[redacted]`. Application logs for the webhook carry only fixed outcome codes, never bodies, addresses, tokens or MessageIds.

<a id="github-read-token-check"></a>
**GitHub read token check.** `monitor.sh token-check` runs once a day from its own timer, and on demand. It reads `/etc/mawareeth/github-read.token` and calls `https://api.github.com/rate_limit`, which spends no API quota, with up to two retries. The call runs without the monitor lock, so it never blocks `collect` or a drill. GitHub reports a fine-grained token's expiry only in the `github-authentication-token-expiration` response header. The token reaches curl through a config on a pipe; it is never printed or logged, and never appears on a command line, in the environment, or in the record. The check writes `<state dir>/monitor/github-token` (root, `0600`) and the next collect publishes it:

| Outcome | `result` | Record | Published |
|---------|----------|--------|-----------|
| HTTP 200 with the header | `ok` | `last_ok_epoch` is now, `expires_epoch` the expiry | usable 1, last ok, expiry |
| HTTP 200 without the header | `ok` | `last_ok_epoch` is now, `expires_epoch=never` | usable 1, last ok, expiry 0 |
| HTTP 401 or 403 | `rejected` | previous values kept | usable 0 |
| Token file missing, not `root:root` `0600`, or not one token; curl is not called | `missing` | previous values kept | usable 0 |
| Network error, another status, or an unparsable header | `error` | previous values kept | usable 1, previous last ok and expiry |
| Record absent, mis-owned, or malformed | | | usable 0, last ok 0, expiry 0 |

A transient failure therefore alerts only once the last ok check is more than 2 days old. The command exits 0 for every outcome above, 1 if it cannot write the record, and 3 if another monitor operation keeps the lock for the whole 120-second wait for the write; the unit then shows as failed. It never rotates the token.

### Wiring `p1`

Ask before changing anything on `p1`. Merge the three snippets under `deploy/monitoring/` into SCDF's configuration there, using SCDF's usual procedure for its own rule and route changes.

**Edit `alertmanager-custom.yml`, not `alertmanager.yml`.** `p1` runs the Press agent, which replaces all of `/home/frappe/alertmanager/alertmanager.yml` and `prometheus/rules/agent.yml` when Press posts to its `monitor/rules` endpoint. That removed SCDF's SMTP settings and email receivers on 2026-10-06. So Alertmanager reads `/home/frappe/alertmanager/alertmanager-custom.yml`, set by the drop-in `/etc/systemd/system/alertmanager.service.d/10-mawareeth-custom-config.conf`. The custom file holds everything in use, including the Press webhook.

- The agent's rewrite no longer affects live routing. It also means a route changed in Press does nothing until you copy it into the custom file: compare `alertmanager.yml` with it after changing Press alert rules. Press's alert rules themselves still load, because `rules/agent.yml` is still read.
- Re-provisioning `p1` from Press could remove the drop-in. Check with `ps -eo args | grep '[a]lertmanager --config.file'`.
- To undo: remove the drop-in, run `sudo systemctl daemon-reload && sudo systemctl restart alertmanager`, and put the config you want into `alertmanager.yml`.
- The custom file holds the SMTP password: keep it `frappe:frappe` mode 0640, and never copy it into this repository.

The steps:

1. Add the `mawareeth-node` job from `prometheus-scrape.yml` to `scrape_configs`, with `<tailscale-ip>` replaced by the host's `tailscale ip -4`. The job carries the labels `alias=mawareeth-prod` and `project=mawareeth`.
2. Copy `mawareeth-alerts.yml` next to SCDF's rule files and list it under `rule_files`.
3. From `alertmanager-route.yml`:
   - Add both routes, in the snippet's order, as the **first** children of `route.routes`, so no catch-all takes them: the `alertname="MawareethWatchdog"` route first, then the `project="mawareeth"` route. The Watchdog route must come first, because the project route would otherwise email it.
   - Add the `mawareeth-email` receiver, with `${SMTP_TO}` set to the same address SCDF's receiver uses. SMTP host and credentials come from `p1`'s `global.smtp_*` settings and never from this repository. If the config has no `global.smtp_*` settings, add them, and check the login first.
   - Add the `mawareeth-heartbeat` receiver, with `${MAWAREETH_HEARTBEAT_URL}` set to the heartbeat URL from [Better Stack heartbeat](#better-stack-heartbeat), substituted the same way as `${SMTP_TO}`. Until that URL exists, keep the route and give the receiver no `webhook_configs`, so the Watchdog goes nowhere instead of emailing every minute; nothing then alerts if `p1` itself stops. The URL works as a secret: keep it only in `p1`'s generated config and the operator's password manager, never in this repository, CI, or a log.
   - Add both `inhibit_rules`. The `MawareethHostDown` inhibit excludes `MawareethWatchdog`, because the heartbeat tests `p1`, not this host.

   Emails arrive with the subject `[MAWAREETH <severity>] <alertname>`. The Watchdog is never emailed: its route POSTs to the heartbeat about every 1-2 minutes (`group_wait: 0s`, `group_interval: 1m`, `repeat_interval: 1m`, `send_resolved: false`).
4. Copy `mawareeth-dashboard.json` to `/home/frappe/grafana/provisioning/dashboards/scdf/mawareeth-prod.json` on `p1` (owner `frappe`, mode 0644). Grafana loads it within 30 seconds, as "Mawareeth Production" in the SCDF folder. Its panels use the `PBFA97CFB590B2093` Prometheus datasource.
5. Validate before reloading. Alertmanager does not expand environment variables, so `grep -n '\${' alertmanager-custom.yml` must print nothing: no literal `${SMTP_TO}`, `${MAWAREETH_HEARTBEAT_URL}`, or other `${...}` may remain. Then run `promtool check config prometheus.yml`, `promtool check rules mawareeth-alerts.yml`, `amtool check-config alertmanager.yml`, `amtool config routes test --config.file=alertmanager.yml --verify.receivers=mawareeth-email project=mawareeth`, and `amtool config routes test --config.file=alertmanager.yml --verify.receivers=mawareeth-heartbeat alertname=MawareethWatchdog project=mawareeth`. Then reload both services. Under Prometheus → Targets, `mawareeth-node` must be `UP`, and within a few minutes the Better Stack heartbeat must show as up.
6. **If the Tailscale IPv4 changes.** It stays fixed while the node keeps its registration. If the node re-registers with Tailscale (for example after a logout, key expiry, or rebuild) and `tailscale ip -4` changes, update the `<tailscale-ip>` target in p1's scrape job and reload Prometheus, then run `sudo systemctl restart prometheus-node-exporter` on this host. A running exporter does not rebind on its own.

| Alert | Fires when | Severity |
|-------|-----------|----------|
| `MawareethHostDown` | `up == 0`, or no `up` series at all (the scrape job is missing or renamed), for 2 minutes; inhibits every other Mawareeth alert except `MawareethWatchdog` | critical |
| `MawareethBackupUnhealthy` | Last backup not `ok`, record unusable, last success older than 26 hours, or more than 5 minutes in the future (clock skew, which also closes `backup.sh gate`) | critical |
| `MawareethBackupIncomplete` | The last backup is `ok` but its record does not name both a `host-state.tar` and a `globals.sql` snapshot (`mawareeth_backup_last_archives_complete == 0 and mawareeth_backup_last_result_ok == 1`), or the archives metric is absent while the last result is `ok`; a failed or unusable record is `MawareethBackupUnhealthy` instead | warning |
| `MawareethRestoreUnhealthy` | Last restore check not `pass`, record unusable, last pass older than 35 days, or more than 5 minutes in the future | critical |
| `MawareethDiskWarning` | An ext4/xfs/btrfs filesystem more than 75% used for 5 minutes | warning |
| `MawareethDiskCritical` | More than 85% used for 5 minutes (inhibits the warning on the same mountpoint) | critical |
| `MawareethCollectorStale` | `mawareeth.prom` older than 20 minutes or unparseable (`node_textfile_scrape_error == 1`); collector timestamp metric absent for 5 minutes | warning |
| `MawareethAlertDrill` | An alert-path drill is active (`mawareeth_drill_active_code > 0`); fires at once and carries the code in its summary | info |
| `MawareethDrillOverdue` | The last passed drill is older than 92 days, none has passed (or the drill record is unusable), it is more than 5 minutes in the future, or the metric is absent for 5 minutes | warning |
| `MawareethSupportMailUndelivered` | `mawareeth_support_outbox_failed > 0` for 5 minutes: a support email was given up on after 24 hours (the Ticket is saved) | warning |
| `MawareethPublicApiUnavailable` | 5 or more public API or MCP requests answered 5xx in the last 15 minutes, for 5 minutes | warning |
| `MawareethPublicApiOverLimit` | 100 or more requests over a limit (429) in the last 15 minutes, for 30 minutes | warning |
| `MawareethPublicApiMetricsStale` | The public API log lines were last counted over 30 minutes ago, or the metric has never appeared for 30 minutes | warning |
| `MawareethPrefillCleanupStale` | Expired prefill links were last deleted over 36 hours ago | warning |
| `MawareethSupportOutboxStale` | The last successful `send_support_outbox` run is older than 30 minutes, or the metric has never appeared for 30 minutes (the timer is not installed) | warning |
| `MawareethSupportOutboxBacklog` | The oldest unsent support email is older than 2 hours, or more than 50 are pending or sending, for 10 minutes | warning |
| `MawareethSupportWebhookRejections` | At least 20 inbound webhook calls rejected (`not_found`, `invalid`, `too_large` or `unavailable`) in the last hour, for 5 minutes | warning |
| `MawareethSupportUnavailable` | Any `contact`, `deletion` or `inbound` `unavailable` outcome in the last hour, for 5 minutes | warning |
| `MawareethSupportCleanupStale` | The last successful support cleanup is older than 36 hours (fires only while the series exists) | warning |
| `MawareethInodesLow` | An ext4/xfs/btrfs filesystem with more than 85% of its inodes used for 5 minutes; a filesystem reporting no inode count (`node_filesystem_files == 0`, as btrfs does) never fires | critical |
| `MawareethFilesystemReadOnly` | An ext4/xfs/btrfs filesystem read-only (`node_filesystem_readonly == 1`) for 2 minutes | critical |
| `MawareethMemoryPressure` | `MemAvailable` below 10% of `MemTotal`, or more than 50% of swap used (only when `SwapTotal > 0`), for 10 minutes | warning |
| `MawareethOOMKill` | The kernel OOM killer ran within the last 10 minutes (`increase(node_vmstat_oom_kill[10m]) > 0`); fires at once and resolves 10 minutes after the last kill | warning |
| `MawareethSystemdUnitFailed` | A systemd unit in the `failed` state for 5 minutes (labelled with the unit `name`), or no `node_systemd_unit_state` series at all for 5 minutes (the exporter runs without `--collector.systemd`; the alert then has no `name`) | warning |
| `MawareethClockUnsynced` | `node_timex_sync_status == 0`, or `abs(node_timex_offset_seconds) > 0.5`, for 10 minutes | warning |
| `MawareethHostMetricsMissing` | a `filesystem`, `meminfo`, `vmstat`, or `timex` collector reports `node_scrape_collector_success == 0`, a monitored filesystem reports `node_filesystem_device_error == 1`, or a series the host-health alerts read is absent, for 5 minutes | warning |
| `MawareethWatchdog` | Always (`vector(1)`). Routed only to the `mawareeth-heartbeat` webhook, never emailed, never inhibited; see [Better Stack heartbeat](#better-stack-heartbeat) | heartbeat |

`deploy/tests/test_monitor.sh` unit-tests these rules with `promtool test rules` and checks the route snippet with `amtool check-config` and `amtool config routes test`. Those checks run only when `promtool` and `amtool` are installed (otherwise only static checks run); with `CI` set, a missing tool fails the suite. The end-to-end path is proven by the operator's [alert-path drill](#alert-path-drill), which must pass on a new host and then every quarter.

The `deploy-shell` job in the `Django CI` workflow (`.github/workflows/django.yml`) installs pinned, checksum-verified ShellCheck, `promtool`, and `amtool`, runs ShellCheck over `deploy/*.sh` and `deploy/tests/*.sh`, and runs every `deploy/tests/*.sh` suite twice: unprivileged and as root. Three runners share the suites (`release`, `monitor`, and every other one). A failure there fails `Django CI`, so `Publish Release Image` does not publish.

Two more `Django CI` jobs check deploy artifacts before merge. `image-build` builds the full release image from the `Dockerfile` with Buildx (`push: false`, no load, no registry login), so the builder stage's `collectstatic` and `check --deploy --fail-level WARNING` gates fail the pull request rather than the post-merge publish. `caddy-config` reads the digest-pinned `CADDY_IMAGE` from `deploy/runtime-images.lock` (a missing or non-digest line fails the job before any pull), pulls it, and runs `caddy adapt --validate` offline (`--network none`, `DOMAIN=ci.example.com`) on `deploy/Caddyfile` with the route directory mounted at the `deploy/compose.yaml` paths, once with the blue route from `deploy/caddy/active-slot.caddy` and once with the green route. The adapted config must contain that slot's `app-<slot>:8000` upstream, because an import glob that matches no file is not a Caddy error. It then validates a copy of the Caddyfile with an unknown directive and fails if that copy is accepted, so the check cannot silently pass everything. A failure in either job also blocks `Publish Release Image`.

### Secret scanning

The `secrets` job in `Django CI` scans the full git history with pinned, checksum-verified gitleaks and redacted output. A finding blocks image publication.
Enable the optional local pre-commit hook with `uv tool install pre-commit && pre-commit install`.
For a real secret, rotate it first, then rewrite the history or ignore the exact finding fingerprint in `.gitleaksignore`; never just allowlist a real secret.

### Better Stack uptime probe

Create one Better Stack Uptime monitor:
- Type "URL returns a status code", URL `https://DOMAIN/health/ready/`, expected status 200.
- Check frequency 3 minutes, confirmation period 3 minutes (so two failed checks in a row alert), request timeout 15 seconds.
- Email notification to the same `SMTP_TO` address, with the monitor name prefixed `MAWAREETH`.
- Under the monitor's advanced settings, enable SSL certificate expiration and domain expiration notifications (Better Stack's default lead times are fine). These catch a certificate Caddy failed to renew and a lapsing domain registration before the readiness check does.

`/health/ready/` returns 200 only when PostgreSQL answers and the schema is current. Otherwise it returns 503 with no diagnostics, so a down edge, a dead slot, or a broken database all alert. Keep the Better Stack account credentials in the operator's password manager. Better Stack needs no host change: it reaches the public HTTPS edge.

### Better Stack heartbeat

The heartbeat is the dead-man's switch for `p1`. `MawareethWatchdog` always fires, and Alertmanager POSTs it to the heartbeat URL about every 1-2 minutes. If `p1`'s Prometheus stops evaluating rules, its Alertmanager stops sending, or `p1` loses its outbound path, the pings stop and Better Stack alerts on its own. Create it by hand in the Better Stack dashboard (nothing here calls Better Stack's API):
- A heartbeat monitor named with the prefix `MAWAREETH` (for example `MAWAREETH p1 alert path`).
- Expected period 5 minutes, grace period 5 minutes. A ping every 1-2 minutes stays well inside that window, so only a real stop alerts.
- Email notification to the same `SMTP_TO` address.

Copy the heartbeat URL Better Stack shows into the operator's password manager and substitute it for `${MAWAREETH_HEARTBEAT_URL}` on `p1` (see [Wiring `p1`](#wiring-p1)). Never commit it: anyone holding it can send pings and hide an outage. `deploy/tests/test_monitor.sh` fails if a Better Stack heartbeat URL appears anywhere in the repository.

**One-time launch check (prove it pages).** After wiring `p1`:
1. On `p1`, add an Alertmanager silence matching `alertname="MawareethWatchdog"` (or pause the pings another way) for longer than period plus grace, say 15 minutes.
2. Confirm Better Stack marks the heartbeat down and emails `SMTP_TO`.
3. Expire the silence and confirm the heartbeat recovers within a few minutes.

**Silences and planned downtime.** An Alertmanager silence that matches `project="mawareeth"` also silences `MawareethWatchdog`, so Better Stack pages. Maintenance silences must add `alertname!="MawareethWatchdog"`. A planned `p1` restart or outage longer than the grace period also trips the heartbeat: pause the heartbeat in Better Stack first and resume it afterwards.

What the heartbeat covers: `p1`'s Prometheus (rule evaluation), its Alertmanager (routing and sending), and `p1`'s reachability from the internet. What it does not cover: the SMTP relay. A broken relay leaves the heartbeat green while alert emails stop. That gap stays covered only by the quarterly [alert-path drill](#alert-path-drill); there is deliberately no alert on `alertmanager_notifications_failed_total`. The heartbeat also does not watch this host: a dead Mawareeth host is `MawareethHostDown`, and Better Stack's uptime probe covers the public edge.

### Support metrics

`monitor.sh support-outbox` publishes these in `mawareeth-support.prom`, from `python manage.py support_metrics` (every series is a gauge; "last hour" means the last 60 one-minute counter rows). They come from `support.SupportSignal`, a per-minute PostgreSQL counter written by the application with a fixed vocabulary of `source` and `outcome` codes. They hold no email, Ticket content, Ticket number, Case data, reply token, MessageId, IP or secret path, and they are operational signals, not product events (the `metrics` app's FR-44 tables are not used).

| Metric | Labels | Meaning |
|--------|--------|---------|
| `mawareeth_support_outbox_pending` | none | Outbox rows pending or sending |
| `mawareeth_support_outbox_oldest_pending_age_seconds` | none | Age of the oldest such row (0 when none) |
| `mawareeth_support_events_last_hour` | `source`, `outcome` | Outcomes counted in the last hour. `contact`: `created`, `replayed`, `invalid`, `rejected`, `rate_limited`, `unavailable`, `too_large`. `inbound`: `accepted`, `not_found` (wrong or absent secret), `invalid`, `too_large`, `unavailable`. `inbound_item`: `stored`, `duplicate`, `dropped`. `outbox`: `sent`, `retry`, `failed`, `skipped`. `admin_reply`: `queued`. `deletion`: `deleted`, `invalid`, `unavailable` |
| `mawareeth_support_duration_seconds_last_hour_sum`, `_count`, `_max` | `source` (`contact`, `outbox`) | Contact request time and SMTP send time |
| `mawareeth_support_cleanup_last_success_timestamp_seconds` | none | Written by `clear-sessions` into `mawareeth-support-cleanup.prom` |

With no signals in the last hour and an empty outbox, the command prints the HELP and TYPE lines, `pending 0` and `oldest_pending_age_seconds 0`, and no event series. A database failure exits non-zero with `database unreachable: <class>`.

A signal write is a separate savepoint with `SET LOCAL lock_timeout = '200ms'`; any error is swallowed and logged as `support signal outcome=unrecorded error=<class>`, so a signal never changes a request's answer. A wrong inbound secret still answers 404 as before and costs exactly one upsert on this table (no Ticket, message or session query), because a rotated or mistyped Brevo secret is the rejection spike most worth an alert.

**Thresholds are configuration choices, not user-facing response times or SLAs.** They are edited in `deploy/monitoring/mawareeth-alerts.yml` and in the tests that pin them:
- The outbox timer runs every 5 minutes with backoff 1m, 5m, 15m, 1h and then 3h. `MawareethSupportOutboxBacklog` fires when the oldest pending row is older than 2 hours (past the first hour-long backoff) or more than 50 rows are pending, for 10 minutes.
- `MawareethSupportWebhookRejections`: at least 20 rejected inbound calls in an hour, for 5 minutes.
- `MawareethSupportUnavailable`: any `unavailable` from Contact, a deletion confirmation or the inbound webhook in the last hour (the store failed closed), for 5 minutes.
- `MawareethSupportCleanupStale`: the daily timer has up to 1 hour of random delay and 3 starts in 10875s, so 36 hours means a day was missed.

### Public API metrics

`monitor.sh public-api-metrics` runs every 5 minutes. It pipes `docker logs --since 15m` of each running slot (one outside a deploy) into `python manage.py public_api_metrics` in the active slot, which needs no database, checks every line it prints and writes `mawareeth-public-api.prom`. No request writes a row for a metric, and a request the database failed is still counted, from its log line.

| Metric | Labels | Meaning |
|--------|--------|---------|
| `mawareeth_public_api_requests_last_15m` | `endpoint` (`calculate`, `relationships`, `bases`, `openapi`, `mcp`), `outcome` | Requests of the last 15 minutes. `outcome` is `ok`, `refused` (a calculation refused), `invalid` (the request was not accepted; an older MCP client can be refused at status 200), `limited` (429), `revoked` (401) or `unavailable` (any 5xx) |
| `mawareeth_public_api_latency_last_15m` | `endpoint`, `bucket` (`le_100`, `le_250`, `le_500`, `le_1000`, `gt_1000`) | The same requests by latency in ms; each is in one bucket |
| `mawareeth_public_api_metrics_last_success_timestamp_seconds` | none | When the lines were last counted |

Only a whole line in the logger's own format counts, so an access-log line that quotes one, and lines of a release before the `endpoint` field, are left out. Each MCP request of a batch counts once; notifications count only as one, when the body holds nothing else. The labels are fixed codes; no key, address or family data is read into them. A slot stopped by a deploy takes its last minutes out of the counts. A failed run, or an unknown line, leaves the file unchanged and `MawareethPublicApiMetricsStale` fires after 30 minutes.

**Store timeout.** Each store call of a public request (key lookup, admission, event count, prefill token, usage) waits at most 500 ms (`PUBLIC_API_STORE_TIMEOUT_MS`) for a lock or a statement. A stalled key lookup, admission or usage write answers 503; a stalled event count or token write keeps the answer (the count is missing, or `case_link` is null). A canceled statement's text is kept out of the PostgreSQL log when the database role is a superuser, as `POSTGRES_USER` is. The limit does not cover a PostgreSQL server that is frozen as a whole, which cannot cancel its own statement: the readiness probe takes the slot out and gunicorn's 60 s limit ends the request. It does not cover connecting either (`DATABASE_CONNECT_TIMEOUT` does).

### Support drill

`sudo deploy/monitor.sh support-drill start backlog|rejections|unavailable|cleanup|apierrors|apilimit|prefillcleanup` writes `mawareeth-support-drill.prom` with one series carrying a `drill="<condition>"` label, so the matching alert fires through the real operator route (Prometheus, Alertmanager, the `mawareeth-email` receiver) without touching a container or the database. `sudo deploy/monitor.sh support-drill stop` removes the file. Each start and stop appends a line (`at=`, `event=`, `condition=`, `by=`) to `<state dir>/monitor/support-drill-history` (mode 0600). A bad condition, a start while a drill is active, or a stop with none active exits 2 and changes nothing; a held monitor lock exits 3.

| Condition | Series written | Alert that fires |
|-----------|----------------|------------------|
| `backlog` | `mawareeth_support_outbox_pending{drill="backlog"} 51` | `MawareethSupportOutboxBacklog` (about 10 minutes) |
| `rejections` | `mawareeth_support_events_last_hour{source="inbound",outcome="not_found",drill="rejections"} 20` | `MawareethSupportWebhookRejections` (about 5 minutes) |
| `unavailable` | `mawareeth_support_events_last_hour{source="contact",outcome="unavailable",drill="unavailable"} 1` | `MawareethSupportUnavailable` (about 5 minutes) |
| `cleanup` | `mawareeth_support_cleanup_last_success_timestamp_seconds{drill="cleanup"} 1` | `MawareethSupportCleanupStale` (at once) |
| `apierrors` | `mawareeth_public_api_requests_last_15m{endpoint="calculate",outcome="unavailable",drill="apierrors"} 5` | `MawareethPublicApiUnavailable` (about 5 minutes) |
| `apilimit` | `mawareeth_public_api_requests_last_15m{endpoint="calculate",outcome="limited",drill="apilimit"} 100` | `MawareethPublicApiOverLimit` (about 30 minutes) |
| `prefillcleanup` | `mawareeth_prefill_cleanup_last_success_timestamp_seconds{drill="prefillcleanup"} 1` | `MawareethPrefillCleanupStale` (at once) |

Run one condition at a time, wait for the firing email, then `stop` and wait for the resolved email (about 15 minutes) before the next. Keep the emails with the release evidence (`_bmad-output/implementation-artifacts/epic-13-support-release-evidence.md`).

### Support release verification

Support (Epic 13) is not complete until the host rows of the release evidence record are verified. On the host, in this order:
1. Deploy, then run `python manage.py capacity_check` (see [Capacity evidence](#capacity-evidence)) while both slots run Contact and the timers (`mawareeth-support-outbox`, `mawareeth-clear-sessions`); keep the preview and lock budgets recorded there.
2. Run the four support `support-drill` conditions and keep each firing and resolved email.
3. Confirm Brevo inbound routing: the MX records of `SUPPORT_REPLY_DOMAIN`, then reply to a real acknowledgement and see the message on its Ticket in `/admin/`.
4. Rehearse a restore with the replay and `restore_check` (see [Manual restore runbook](#manual-restore-runbook)) and require `unreplayed=0 sequence_ok=1`.
5. With SMTP deliberately failing then recovered (wrong key, then right key), confirm pending mail resumes through the outbox with the same Message-ID.

`GET /health/ready/` now also reports `"support": "ok"` after cheap existence probes on the Ticket, Outbox and SupportSignal tables. SMTP is deliberately not a readiness dependency: an outside SMTP outage must not take a slot out of rotation, and the outbox retries.

### Alert-path drill

The drill proves that a host alert reaches the operator's inbox through `p1` and that Better Stack can notify the same inbox. It uses the existing `project=mawareeth` route and `mawareeth-email` receiver unchanged. Run it once on a new host (the launch drill) and then at least every quarter: `MawareethDrillOverdue` warns once the last pass is older than 92 days, and it warns on a fresh host until the launch drill passes.

1. Run `sudo deploy/monitor.sh drill start`. It prints a random six-digit code and republishes `mawareeth.prom` at once with `mawareeth_drill_active_code` set to that code.
2. Within about 10 minutes (scrape, rule evaluation, and Alertmanager `group_wait`), an email with the subject `[MAWAREETH info] MawareethAlertDrill (firing)` arrives at `SMTP_TO`. Its summary reads `Mawareeth alert-path drill code <code>`. Until the drill is confirmed or aborted it re-sends every 4 hours (`repeat_interval`).
3. In Better Stack, open the `MAWAREETH` monitor and use **Send test notification**. Check that the test alert reaches the same inbox. This step is manual; nothing here calls Better Stack's API.
4. Run `sudo deploy/monitor.sh drill confirm <code from the email> --better-stack-received`. It records a pass only when the code matches the active drill and the flag asserts that the Better Stack test alert arrived. A resolved email follows.

   The code is also visible on the host: `drill start` prints it, and it appears in `mawareeth.prom` and `monitor.sh status`. So `confirm` is an operator-discipline check, not cryptographic proof. Type the code from the email you received, never from the terminal. If no email arrived, the drill has failed.
5. If either notification does not arrive, run `sudo deploy/monitor.sh drill abort`, fix the path (see the runbooks below), and start again. An abort keeps the previous pass.
6. After a `confirm` or `abort`, wait about 15 minutes, until the resolved email arrives, before you start another drill. Alertmanager would otherwise treat the new drill as the same still-firing alert and send no new email.

Refusals exit 2 and change nothing: `start` while a drill is active, `confirm` with a wrong or malformed code, without `--better-stack-received`, or with no active drill, and `abort` with no active drill. Exit 3 means another monitor operation holds the lock. A drill command never takes the deploy or backup locks.

**Evidence.** Both files are `root:root` mode 0600 in `<state dir>/monitor/` (mode 0700):
- `drill` is the current record (`state`, `code`, `started_epoch`, `last_result`, `last_pass_epoch`, `last_pass_at`), read by the collector with the same strict reader as the backup records. A missing or unusable record publishes 0 for both drill metrics, so `MawareethDrillOverdue` fires. `drill start`, `confirm`, and `abort` refuse an unusable record; inspect it and move it aside.
- `drill-history` gets one line per `start`, `pass`, and `aborted` event, with the UTC time, the code, and the operator (`by=`, from `SUDO_USER`, otherwise `root`).

A refusal (exit 2) writes nothing; `confirm` and `abort` never create the directory. If the history line cannot be appended, the previous record is restored and the command exits 1. If the record and history were written but `mawareeth.prom` could not be, the command exits 1 and says the drill state was changed; the next collect publishes it.

Keep the two emails (drill firing and resolved) and the Better Stack test notification with the launch evidence. `sudo deploy/monitor.sh status` shows the drill state.

### Log bounds

- Each of the four containers (`postgres`, `app-blue`, `app-green`, `caddy`) uses Docker's `json-file` driver capped at `max-size: 10m` × `max-file: 5` in `compose.yaml`. That is at most 50 MB each and 200 MB in total.
- journald is capped at 500 MB, stops growing once less than 1 GB of the filesystem would remain free (`SystemKeepFree` limits journald's own use; it does not guarantee free space), and keeps at most 30 days.
- Deploy and backup diagnostic logs under `<state dir>` are pruned manually (see above).
- Rotating logs are not durable evidence.

### Runbooks

<a id="runbook-mawareethhostdown"></a>
**MawareethHostDown.**
1. Check from `p1` with `tailscale ping mawareeth-prod`.
2. If Tailscale answers, SSH in and check `systemctl status prometheus-node-exporter tailscaled`, then `journalctl -u prometheus-node-exporter -n 50`. "no Tailscale IPv4 address" means Tailscale is logged out: run `sudo tailscale up` interactively. If the address changed, update p1's scrape target (see [Wiring `p1`](#wiring-p1)).
3. If nothing answers, check the server in the Hetzner console (power, CPU, rescue) and whether Better Stack is also alerting.
4. While this fires, the other Mawareeth alerts (except `MawareethWatchdog`) are suppressed. Re-check them after recovery.

<a id="runbook-mawareethbackupunhealthy"></a>
**MawareethBackupUnhealthy.**
1. Run `sudo deploy/backup.sh status`, then `journalctl -u mawareeth-backup.service`.
2. The `result=failed:<stage>` value and the run log named in `last-backup` identify the failing stage (see the exit-code table above).
3. If the record is absent or unusable, check `ls -l <state dir>/backup/`: the record must be `root:root` 0600.
4. Fix the cause, then run `sudo deploy/backup.sh backup` by hand. The resolution arrives after the next collect, scrape, rule evaluation, and Alertmanager group interval, typically within about 15 minutes.

<a id="runbook-mawareethbackupincomplete"></a>
**MawareethBackupIncomplete.**
This alert is expected right after the change that added `globals.sql` ships, until the first nightly run of the new `backup.sh` records a `globals_snapshot`. It also fires when a snapshot ID is malformed (not 64 lowercase hex characters) or when `mawareeth_backup_last_archives_complete` is absent while the last result is `ok` (for example, the rules on `p1` were updated before `monitor.sh` on the host; run `sudo deploy/monitor.sh status` to see whether the metric is published).
1. Run `sudo deploy/backup.sh status` and read `host_state_snapshot` and `globals_snapshot` in `last-backup`. An empty, missing, or malformed value means that run did not record that archive, so a host rebuild (host state) or role recovery (globals) from it would be incomplete; the database dump itself is still usable.
2. The usual cause is a run made by an older `backup.sh` (for example, a checkout that predates host-state or globals archiving, pinned by `install` in the systemd unit). Check `ExecStart` in `systemctl cat mawareeth-backup.service` and that checkout's version; update the checkout and re-run `sudo deploy/backup.sh install` if it is stale.
3. Run `sudo deploy/backup.sh backup` by hand and confirm both IDs are now set. If a current script still leaves one empty, treat it as a regression and keep the run log named in `last-backup`.

<a id="runbook-mawareethrestoreunhealthy"></a>
**MawareethRestoreUnhealthy.**
1. Run `sudo deploy/backup.sh status`, then `journalctl -u mawareeth-restore-check.service`. The `fail:<reason>` value maps to the exit-6 table above.
2. Fix the cause, then run `sudo deploy/backup.sh verify-restore`.
3. While this fires, `backup.sh gate` is closed, so do not accept irreplaceable writes.

<a id="runbook-mawareethdisk"></a>
**MawareethDiskWarning / MawareethDiskCritical.**
1. Run `df -h` and `sudo du -xh --max-depth=2 / | sort -h | tail`, then `docker system df`.
2. Usual causes are old images, prunable deploy or backup logs under `<state dir>`, and PostgreSQL growth.
3. Remove unused images with `docker image prune` (never volumes), and prune old logs deliberately.
4. A restore check needs 3× the dump size free. If growth is structural, plan a resize in the maintenance window.

<a id="runbook-mawareethcollectorstale"></a>
**MawareethCollectorStale.**
A missing metric fires only after 5 minutes, so a single failed scrape does not trigger this alert.
1. Run `systemctl list-timers mawareeth-monitor-collect.timer`, then `journalctl -u mawareeth-monitor-collect.service -n 50`, then `sudo deploy/monitor.sh status`.
2. Exit 2 means a refusal (for example, the state or textfile directory is missing). Exit 3 means another monitor run holds the lock.
3. Re-run `sudo deploy/monitor.sh install` if the units are missing or the checkout moved.

<a id="runbook-mawareethalertdrill"></a>
**MawareethAlertDrill.**
1. This is expected during an [alert-path drill](#alert-path-drill). Note the code in the summary.
2. Send the Better Stack test notification, then run `sudo deploy/monitor.sh drill confirm <code> --better-stack-received`.
3. If nobody started a drill, or it cannot be finished, run `sudo deploy/monitor.sh drill abort`. Check `<state dir>/monitor/drill-history` for who started it and when.

<a id="runbook-mawareethdrilloverdue"></a>
**MawareethDrillOverdue.**
A missing metric fires only after 5 minutes, so a single failed scrape does not trigger this alert.
1. Run `sudo deploy/monitor.sh status` and read the drill section.
2. `(absent: no drill has run)` or `last_result=aborted` with no `last_pass_at` means the launch drill has not passed yet. Run the [alert-path drill](#alert-path-drill).
3. `(unusable ...)` means the record is not `root:root` 0600 or is malformed. Inspect it with `sudo ls -l <state dir>/monitor/` and `sudo cat <state dir>/monitor/drill`, move it aside, and run the drill again.
4. A `last_pass_at` more than 92 days old means the quarterly drill is due. A pass dated in the future means the host clock is wrong: fix time sync first.

<a id="runbook-mawareethorigincertificateexpiring"></a>
**MawareethOriginCertificateExpiring.** Warning under 30 days, critical under 7 days or when the file cannot be read. An expired certificate makes Cloudflare fail every visitor (52x/526) while Caddy keeps running. The `file` label names the file in `/etc/mawareeth/origin-tls/`.
1. Run `sudo deploy/monitor.sh status` and read the `mawareeth_origin_certificate_expiry_timestamp_seconds` line for that file. Turn the value into a date with `date -u -d @<value>`.
2. A value of 0 means the file cannot be read, not that it has expired. Check it with `sudo ls -l /etc/mawareeth/origin-tls/` (it must be a `root:root` `0600` or `0644` regular file, not a symlink), `command -v openssl`, and `sudo openssl x509 -in /etc/mawareeth/origin-tls/<file> -noout -enddate`. Every certificate block in the file must parse, which that command does not prove for a bundle: `openssl` reads only the first block. Fix the owner, mode, or content.
3. `cert.pem`: create a new Origin CA certificate and install it with its key as in [Cloudflare edge](#cloudflare-edge), setup steps 4 and 5. Then reload Caddy with the `flock` command from [Authenticated Origin Pulls](#authenticated-origin-pulls), "Rotating the CA", step 2.
4. `aop-client.pem` or `aop-ca.pem`, with `ORIGIN_CLIENT_AUTH=require`: follow "Expiry and rotation" in [Authenticated Origin Pulls](#authenticated-origin-pulls). Its "Emergency" paragraph covers a certificate that has already expired.
5. `aop-client.pem` or `aop-ca.pem`, with AOP off: these are leftovers that nothing uses, but they are still monitored. Remove them (`sudo rm /etc/mawareeth/origin-tls/aop-ca.pem /etc/mawareeth/origin-tls/aop-client.pem /etc/mawareeth/origin-tls/aop-client-key.pem`).
6. `cert.pem` left behind on an `acme` host (`EDGE_MODE` is absent or `acme` in `runtime.env`): nothing uses it, so do not issue a new certificate. Remove the leftovers (`sudo rm /etc/mawareeth/origin-tls/cert.pem /etc/mawareeth/origin-tls/key.pem`), then go to the last step.
7. After replacing `cert.pem`, check the certificate actually being served, because the alert reads the file on disk and Caddy may not have reloaded it: `openssl s_client -connect 127.0.0.1:443 -servername www.mawareeth.com </dev/null 2>/dev/null | openssl x509 -noout -enddate` must print the new date. If it prints the old one, reload Caddy as in step 3.
8. Run `sudo deploy/monitor.sh collect`. The alert resolves on the next scrape. This alert does not look at Cloudflare's copy of the client certificate; check its `expires_on` as "Expiry and rotation" describes.

<a id="runbook-mawareethgithubtokenunhealthy"></a>
**MawareethGithubTokenUnhealthy.** Production deploys depend on this token (see [GitHub token](#github-actions-one-time-setup)). The running site does not, so nothing is down yet. The check fires after 5 minutes. It uses `/rate_limit`, which proves the token is alive, not that it still has Actions read on this repository: a token that lost that permission shows up only at deploy, with this alert silent.
1. Run `sudo deploy/monitor.sh status` and read the `github-token` section. The token itself is never shown. Turn an epoch into a date with `date -u -d @<epoch>`.
2. `result=rejected` (GitHub answered 401 or 403): a 401 means the token is expired or revoked, but a 403 can also come from GitHub throttling or blocking. Re-run `sudo deploy/monitor.sh token-check` before replacing the token, and if it stays rejected, or `result=ok` with `expires_epoch` under 30 days away: create a new token as in [One-time setup](#github-actions-one-time-setup), step 2, and install it with `sudoedit /etc/mawareeth/github-read.token`. Go to step 6.
3. `result=missing`: the token file is absent, is not `root:root` `0600`, or does not hold exactly one token. Check it with `sudo ls -l /etc/mawareeth/github-read.token`, and fix it without printing it. Go to step 6.
4. A `last_ok_epoch` in the future means the host clock is wrong: fix time sync first. `result=error`, or `last_ok_epoch` more than 2 days old: the check cannot reach GitHub. Read `journalctl -u mawareeth-github-token-check -n 50`, check outbound HTTPS and DNS from the host, and check [GitHub's status page](https://www.githubstatus.com/). An empty `last_ok_epoch` means no check has ever succeeded. One failed day plus the timer's random delay can fire this briefly; it resolves after the next good check.
5. `(unusable ...)` or `(absent ...)`: inspect the record with `sudo ls -l <state dir>/monitor/` and move a bad one aside; the check below writes a new one. If the metric is missing from `mawareeth.prom` altogether, or the timer is not listed by `systemctl list-timers mawareeth-github-token-check.timer`, the host's `monitor.sh` predates the rule: update the checkout and re-run `sudo deploy/monitor.sh install`.
6. Run `sudo deploy/monitor.sh token-check`, then `sudo deploy/monitor.sh collect`, and confirm `result=ok` in `status`. The alert resolves on the next scrape.

<a id="runbook-mawareethsupportmailundelivered"></a>
**MawareethSupportMailUndelivered.** A visitor's Ticket number or reply email could not be delivered for 24 hours, or the staff notice to `SUPPORT_STAFF_EMAIL` could not be delivered (then staff were not told about a Ticket). The Ticket is saved in the database, so nothing is lost.
1. List the failed rows in the Django shell on the active slot: `Outbox.objects.filter(status='failed').values('id', 'attempts', 'last_error', 'created_at', 'ticket_message__kind')`. A failed row may be a visitor email or a staff email: `ticket_message__kind='staff_notice'` means the notice to `SUPPORT_STAFF_EMAIL`. `last_error` is only an exception class name. Do not print the recipient or body into a shared channel.
2. `SMTPAuthenticationError` or `SMTPSenderRefused`: check the Brevo credentials and sender in `runtime.env`. `SMTPRecipientsRefused`: on a visitor row the visitor's address is bad and there is nothing to fix; on a `staff_notice` row the staff mailbox refused mail, so fix `SUPPORT_STAFF_EMAIL` or the Google Workspace group. `TimeoutError` or `OSError`: the relay or network was down; check Brevo status.
3. To send a row again once the cause is fixed, set `status='pending'`, `attempts=0`, `next_attempt_at` and `created_at` to now on that row, then run `sudo deploy/monitor.sh support-outbox`. `created_at` must be reset too: the 24-hour retry window is measured from `created_at`, so a row left with its old `created_at` is marked failed again at the next run. For a `staff_notice` row, if `SUPPORT_STAFF_EMAIL` was changed, also set the row's `to` to the new address before requeueing: the recipient is copied into the row when it is queued. A row still failed keeps the alert firing. Sent rows keep their metadata but their `body` is cleared after 30 days (see [Support data retention and deletion](#support-data-retention-and-deletion)); pending, sending and failed rows are never cleared. For a `staff_notice` row, if `SUPPORT_STAFF_EMAIL` was changed, also set the row's `to` to the new address before requeueing, because the recipient is copied into the row when it is queued.

<a id="runbook-mawareethsupportoutboxstale"></a>
**MawareethSupportOutboxStale.** `mawareeth-support-outbox.timer` has not completed a run for 30 minutes (it runs every 5), or has never published its metric (usually `monitor.sh install` was not re-run after the release that added the timer). Queued support emails, including staff notices, are not being sent or retried.
1. Run `systemctl status mawareeth-support-outbox.service` and `journalctl -u mawareeth-support-outbox.service -n 50`. A run during a deploy can fail because no single `app-<slot>` container was running; the next run recovers.
2. Run `sudo deploy/monitor.sh support-outbox` by hand and read its error. `systemctl list-timers mawareeth-support-outbox.timer` shows whether the timer is enabled; re-run `sudo deploy/monitor.sh install` if it is not.
3. The alert resolves on the next successful run.

<a id="runbook-mawareethsupportoutboxbacklog"></a>
**MawareethSupportOutboxBacklog.** The oldest unsent support email is older than 2 hours, or more than 50 are waiting, for 10 minutes. Visitors are not receiving Ticket numbers or replies.
1. Read the backlog on the host: `grep mawareeth_support_outbox /var/lib/prometheus/node-exporter/mawareeth-support.prom` (use your `MAWAREETH_TEXTFILE_DIR`). A support drill writes its own file, `mawareeth-support-drill.prom` in the same directory: if it exists a drill is active (`sudo deploy/monitor.sh support-drill stop`).
2. If `MawareethSupportOutboxStale` is also firing, follow its runbook first: the timer is not running.
3. Otherwise SMTP is likely failing. Run `sudo deploy/monitor.sh support-outbox` and, in Django admin, open a Ticket whose acknowledgement is pending to read its last error class (`SMTPException`, `TimeoutError`, `SMTPAuthenticationError`). Check the Brevo SMTP key and status page. The outbox retries by itself (1m, 5m, 15m, 1h, then every 3h) and gives up after 24 hours (`MawareethSupportMailUndelivered`).
4. The thresholds are configuration choices (see Monitoring), not a response promise to visitors.

<a id="runbook-mawareethsupportwebhookrejections"></a>
**MawareethSupportWebhookRejections.** At least 20 calls to the inbound email webhook were rejected in the last hour (wrong secret, invalid body, too large, or the store unavailable), for 5 minutes. Visitor replies by email are being dropped.
1. A wrong secret (`not_found`) after a rotation is the usual cause: compare the secret in the Brevo inbound webhook URL with `SUPPORT_INBOUND_SECRETS` (both secrets are accepted during a rotation). Never paste the secret into a ticket or chat.
2. Read the split: `grep 'mawareeth_support_events_last_hour{source="inbound"' <textfile dir>/mawareeth-support.prom`. `invalid` or `too_large` points at the Brevo payload, `unavailable` at the database (see `MawareethSupportUnavailable`).
3. Brevo retries rejected deliveries for a while. After fixing the cause, check that new replies appear on their Tickets; replies Brevo gave up on must be requested again from the visitor.

<a id="runbook-mawareethsupportunavailable"></a>
**MawareethSupportUnavailable.** Contact, a deletion confirmation or the inbound webhook answered "unavailable" at least once in the last hour, for 5 minutes. It failed closed: Contact created nothing and the visitor was offered WhatsApp. An inbound batch can store its earlier items and then answer 503 on a later one; Brevo retries the whole batch and the MessageId dedupe stores each item once.
1. Check that PostgreSQL answers: `curl -fsS https://<site>/health/ready/` and `journalctl -u docker -n 50`. The application log lines `support submission outcome=unavailable`, `support deletion outcome=unavailable` or `support inbound outcome=unavailable` name the exception class only.
2. A single event is visible for a full hour (the series is a last-hour count). If the database is healthy now, the alert clears when the hour passes.
3. Inbound `unavailable` is retried by Brevo; Contact and deletion are retried by the visitor.

<a id="runbook-mawareethsupportcleanupstale"></a>
**MawareethSupportCleanupStale.** The support cleanup (`purge_support_data` and the deletion ledger copy) has not completed for 36 hours; the daily timer missed a day. Closed Tickets and expired deletion links are not being removed on schedule.
1. Run `systemctl status mawareeth-clear-sessions.service` and `journalctl -u mawareeth-clear-sessions.service -n 50`.
2. Run `sudo deploy/monitor.sh clear-sessions` by hand and read its error. The series updates only after the ledger copy succeeds. `systemctl list-timers mawareeth-clear-sessions.timer` shows whether the timer is enabled; re-run `sudo deploy/monitor.sh install` if not.
3. The alert only fires while the series exists, and resolves on the next successful run.

<a id="runbook-mawareethpublicapiunavailable"></a>
**MawareethPublicApiUnavailable.** The public API or the MCP server answered 5xx at least 5 times in 15 minutes.
1. Read the routed slot's lines: `docker compose -p mawareeth logs --since 30m app-<slot> | grep -E 'public_api|admission store failed|metrics write failed'`. `outcome=admission_unavailable` with `admission store failed` is the counter or key store; `public_api failure type=...` is an exception, with its frames.
2. For a store failure, check PostgreSQL (`docker compose -p mawareeth logs --since 30m postgres`, disk, memory) and look for a transaction holding a lock: `SELECT pid, state, wait_event_type, now() - xact_start FROM pg_stat_activity WHERE datname = current_database() AND xact_start IS NOT NULL ORDER BY 4 DESC;`.
3. It resolves 15 minutes after the last failure.

<a id="runbook-mawareethpublicapioverlimit"></a>
**MawareethPublicApiOverLimit.** At least 100 requests in 15 minutes were over the free limit or a key's quota, for 30 minutes. Refusals are cheap and counted; nothing is broken.
1. Check that latency is normal (`mawareeth_public_api_latency_last_15m`) and the host is not short of memory or CPU.
2. A client with a key is over its quota: raise it in `/admin/` if the owner agrees. Many calls without a key: the client should ask for a key through an "API access" Ticket. Abuse from one network is blocked at the edge (Cloudflare), not in the app.

<a id="runbook-mawareethpublicapimetricsstale"></a>
**MawareethPublicApiMetricsStale.** The public API alerts read old counts, or none.
1. Run `systemctl status mawareeth-public-api-metrics.service` and `journalctl -u mawareeth-public-api-metrics.service -n 50`. A run during a deploy can fail because the active slot's container was being replaced; the next run recovers.
2. Run `sudo deploy/monitor.sh public-api-metrics` by hand and read its error. `systemctl list-timers mawareeth-public-api-metrics.timer` shows whether the timer is enabled; re-run `sudo deploy/monitor.sh install` if not.

<a id="runbook-mawareethprefillcleanupstale"></a>
**MawareethPrefillCleanupStale.** Expired prefill links (family data without names) have not been deleted for 36 hours.
1. Run `systemctl status mawareeth-clear-sessions.service` and `journalctl -u mawareeth-clear-sessions.service -n 50`. The prefill purge runs after the support cleanup and the two exports, so an earlier failure stops it too.
2. Run `sudo deploy/monitor.sh clear-sessions` by hand and read its error.
3. The alert only fires while the series exists, and resolves on the next successful run.

<a id="runbook-mawareethinodeslow"></a>
**MawareethInodesLow.**
1. Run `df -i` to confirm the filesystem, then find the directory with the most files: `sudo du -x --inodes --max-depth=3 <mountpoint> | sort -n | tail`.
2. Usual causes are many small files: leftover deploy or backup logs under `<state dir>`, Docker build cache or image layers (`docker system df`), and stale temporary files.
3. Prune deliberately (`docker builder prune`, old logs; never volumes). Once inodes run out, file creation fails even with free bytes, so backups and deploys fail too.

<a id="runbook-mawareethfilesystemreadonly"></a>
**MawareethFilesystemReadOnly.**
1. Run `findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS <mountpoint>` and `sudo dmesg -T | grep -iE 'ext4|xfs|btrfs|I/O error|remount' | tail -n 30`. A kernel remount after an I/O or filesystem error is the usual cause.
2. Stop accepting writes: `backup.sh` and deploys will fail. Do not try `mount -o remount,rw` before you know the cause.
3. Check the volume in the Hetzner console. Plan a maintenance window to run `fsck` from rescue mode (or replace the volume), then verify with `sudo deploy/backup.sh backup` and `sudo deploy/backup.sh verify-restore`.

<a id="runbook-mawareethmemorypressure"></a>
**MawareethMemoryPressure.**
1. Run `free -m`, `docker stats --no-stream`, and `ps -eo pid,comm,rss --sort=-rss | head`.
2. Usual causes are both app slots running after an interrupted deploy (check `deploy/runtime.sh status` as in [Private Compose runtime](#private-compose-runtime)), a PostgreSQL query or a restore check, or a leak in the app.
3. If pressure is structural, plan a resize in the maintenance window. Watch for `MawareethOOMKill`.

<a id="runbook-mawareethoomkill"></a>
**MawareethOOMKill.**
1. Run `sudo journalctl -k --since -30min | grep -i -A5 'out of memory'` to see which process was killed, then `docker ps -a` for containers that exited or restarted.
2. Check that the app slot and PostgreSQL are healthy (`deploy/runtime.sh status`, `curl -s https://DOMAIN/health/ready/`). A killed PostgreSQL backend can leave the app erroring until it recovers.
3. Then follow the [memory runbook](#runbook-mawareethmemorypressure). The alert resolves 10 minutes after the last kill.

<a id="runbook-mawareethsystemdunitfailed"></a>
**MawareethSystemdUnitFailed.**
1. With a `name` label: run `systemctl status <name>` and `journalctl -u <name> -n 100`. Fix the cause, then `sudo systemctl reset-failed <name>` (and restart it if it should be running). The Mawareeth units (`mawareeth-backup`, `mawareeth-restore-check`, `mawareeth-monitor-collect`) have their own runbooks above. If the unit is `cloud-init-hotplugd.service` and its log shows `Failed to detect False in updated metadata` for a `veth` device, Docker's interface triggered cloud-init's network hotplug hook: check that `/etc/cloud/cloud.cfg.d/99-mawareeth-no-network-hotplug.cfg` exists (`deploy/bootstrap-host.sh` writes it) and that `cloud-init devel hotplug-hook -s net query` prints `disabled`, then reset the unit. A network interface attached while the host runs is not configured automatically until that file is removed.
2. Without a `name` label: no `node_systemd_unit_state` series reaches `p1`, so the exporter runs without the systemd collector (a wrapper from before `--collector.systemd`). Run `sudo deploy/monitor.sh install` again, then check `curl -s http://$(tailscale ip -4):9100/metrics | grep -c '^node_systemd_unit_state'`. If it is still 0, check `journalctl -u prometheus-node-exporter -n 50` for D-Bus errors.
3. `systemctl --failed` lists every failed unit on the host.

<a id="runbook-mawareethclockunsynced"></a>
**MawareethClockUnsynced.**
1. Run `timedatectl status` and `timedatectl timesync-status` (or `chronyc tracking` if chrony is installed).
2. Make sure exactly one time daemon is active and can reach its NTP servers (UDP 123 outbound), then restart the one in use: `sudo systemctl restart systemd-timesyncd` for systemd-timesyncd, or `sudo systemctl restart chrony` for chrony.
3. A wrong clock also skews the backup, restore, and drill age rules (and may close `backup.sh gate` as future-dated). Re-check those alerts once the clock is synchronised.

<a id="runbook-mawareethhostmetricsmissing"></a>
**MawareethHostMetricsMissing.**
The scrape works, but a node_exporter `filesystem`, `meminfo`, `vmstat`, or `timex` collector is failing, a monitored filesystem reports a device error, or a series the host-health alerts read is absent. Until it is fixed the disk, inode, read-only, memory, OOM, and clock alerts can stay silent. (If the whole scrape is down, `MawareethHostDown` fires instead and suppresses this alert.)
1. Check which collector fails: `curl -s http://$(tailscale ip -4):9100/metrics | grep node_scrape_collector_success`. A `0` names the failing collector (the alert's `collector` label); a missing line means the exporter is not running that collector.
2. Read the exporter log: `sudo journalctl -u prometheus-node-exporter -n 100`. Then restart it with `sudo systemctl restart prometheus-node-exporter`, or re-run `sudo deploy/monitor.sh install` if the flags or wrapper are out of date.
3. With a `mountpoint` label (a device error): run `sudo dmesg -T | tail -50` and `findmnt <mountpoint>` for I/O errors, and check the disk (`smartctl -a`, the provider console). Treat it like the [read-only runbook](#runbook-mawareethfilesystemreadonly).
4. With neither label, one host-health series is absent: `curl -s http://$(tailscale ip -4):9100/metrics | grep -E '^node_(filesystem_(avail_bytes|size_bytes|files_free|files|readonly)|memory_(MemAvailable|MemTotal|SwapFree|SwapTotal)_bytes|vmstat_oom_kill|timex_(sync_status|offset_seconds))' | grep -E 'fstype="(ext4|xfs|btrfs)"|^node_(memory|vmstat|timex)'` shows which one is missing. A host without swap must still report `node_memory_SwapTotal_bytes 0`.

<a id="runbook-mawareethwatchdog"></a>
**MawareethWatchdog.**
This alert always fires by design and is never emailed. If an email for it arrives, the `mawareeth-heartbeat` route is missing or below the project route on `p1`: fix the order (see [Wiring `p1`](#wiring-p1)). If Better Stack reports the heartbeat down:
1. On `p1`, check that Prometheus and Alertmanager are running and that Prometheus → Alerts shows `MawareethWatchdog` firing.
2. Check Alertmanager's log for webhook errors to the heartbeat URL, and that `p1` can reach Better Stack over HTTPS.
3. Check that the substituted URL in `p1`'s `alertmanager-custom.yml` matches the heartbeat in Better Stack, and that Alertmanager still reads that file (see [Wiring `p1`](#wiring-p1)).
4. While the heartbeat is down, no Mawareeth host alert is trustworthy. Check the host by hand (`sudo deploy/backup.sh status`, `sudo deploy/monitor.sh status`, `df -h`).

## Immutable release artifacts

`Django CI` remains the application validation authority. After a successful push run on `master` (a merge; pull request runs never publish), `.github/workflows/deploy.yml` checks out that run's exact commit, builds the application image once, starts that local image, and verifies both liveness and the baked release identity before pushing the same tag to GHCR. A failed build, smoke probe, identity assertion, registry push, or manifest validation prevents publication of a deployable manifest.

The workflow uploads `release-manifest-<commit>` containing `release-manifest.json`. Its `application.image` is the only production-consumable image identity and has the canonical form `ghcr.io/<owner>/<repository>@sha256:<digest>`; branch names and tags are not deployment inputs. The manifest also binds the same 40-character commit as the human release identity and deployment-bundle revision, plus configuration schema `1`, migration contract `expand-migrate-contract-v1`, and the successful `Django CI` workflow run. The deployment-bundle commit identifies all tracked Compose, Caddy, and deploy files added by later stories.

`deploy/release_manifest.py validate --input release-manifest.json --expected-repository ghcr.io/<owner>/<repository>` fails closed on missing, extra, duplicate, malformed, or inconsistent fields, on an image from any other repository, and on configuration schemas or migration contracts outside the supported sets in `release_manifest.py`. Consumers must always pass `--expected-repository`. The manifest compatibility version, configuration schema, and migration contract are release interfaces: change them only through an explicit compatibility decision, by updating both the workflow `env` and the supported sets.

The workflow validates the manifest inputs before pushing, so an unsupported contract never reaches GHCR. A registry push that succeeds before a later step fails can still leave a `:<commit>` tag without a manifest; never deploy by tag. Re-running the workflow rebuilds and re-pushes that tag with a new digest. Earlier manifests still name their own digests, so keep GHCR cleanup from deleting untagged versions that a retained manifest references. Manifest artifacts are kept for 90 days; archive any manifest you may need to roll back to after that.

`deploy.yml` runs from the default branch (a `workflow_run` rule), but it checks out and executes `deploy/release_manifest.py` from the released commit. Keep the script's CLI backward compatible with the default branch's workflow, or merge workflow and CLI changes together. The manifest contains identities and contract versions only. Runtime credentials, environment values, secret material, host deployment logic, and mutable source references must never be added. Stories 0.5 and 0.6 consume and verify this contract. `deploy.yml` itself never contacts or deploys to the production host. Deploys from GitHub Actions run only through the separate `deploy-production.yml`, which starts after a successful master publish (or by hand) and sends the host nothing but a commit SHA (see [Deploying from GitHub Actions](#deploying-from-github-actions)).

### Release version numbers

The repository-root `VERSION` file holds a hand-edited `major.minor`. The publish workflow adds the patch with `deploy/version.sh`: the number of first-parent commits since the first-parent commit that last changed `VERSION`. A merge that brings a new `VERSION` to `master` is therefore `<major>.<minor>.0` however many commits its branch carries, and each later commit or merge on `master` adds one. Rebuilding a commit gives the same number.

The number is baked into the image as `APP_VERSION`, shown in page titles, and reported as `version` by `/health/release/`. `release` and `commit` stay the commit SHA, because the smoke test and deploys compare them to the commit. Without `APP_VERSION` (local and test runs) the application reports `<VERSION>.<patch>-dev`, where `<patch>` is one more than the highest `v<VERSION>.N` tag in the checkout's history, so work after `v3.0.15` reports `3.0.16-dev`. Without git or such a tag (as in an image built without `APP_VERSION`) it is `<VERSION>.0-dev`.

`Derive release version` runs before the build and fails the run on a malformed `VERSION`, a shallow history, or a number already tagged on another commit, so nothing is pushed. After every publish step succeeds, the separate `tag-release` job, the only one with `contents: write`, pushes the tag `v<version>` to the published commit. A rerun for the same commit keeps the same number and creates no second tag. Tags record what was published; deploys still use only the manifest's digest.

To change `major.minor`, edit `VERSION` and merge it to `master` with a merge commit. Merge `development` the same way: a fast-forward puts the branch's own commits on the first-parent history, so the patch would not start at 0. Any change to the file restarts the count, so returning to an earlier `major.minor` or making a whitespace-only edit reuses numbers already tagged, and the publish fails until `VERSION` moves on. Reverting a merge that changed `VERSION` counts as such a change, so when reverting one, move `VERSION` on in the same fix (for example from `3.0` to `3.1`) or publishing stays blocked.

Published numbers can have gaps, and that is expected. Every commit on `master` adds one, including commits that never published, so `v3.0.6` may exist without `v3.0.5`.

If `tag-release` fails, the image and manifest are already published and the release can be deployed. Rerun the failed job; it needs tag pushes allowed for `GITHUB_TOKEN`, so check any tag ruleset first. Until the tag exists its number is not reserved against a later collision.

Numbering starts at the commit that adds `VERSION` and `deploy/version.sh`. The publish workflow runs from the default branch but uses the released commit's script, so an older commit can no longer be republished.

## Deploying from GitHub Actions

`.github/workflows/deploy-production.yml` deploys one published release to production. This deliberately reverses the earlier rule that CI never contacts the production host, within tight limits:

- The workflow starts on its own when a `master` run of `Publish Release Image` succeeds (`workflow_run`). It can also be dispatched by hand (`workflow_dispatch`) from `master` with one input, the full 40-character lowercase commit SHA, to roll back or retry. A first job resolves the SHA before anything else runs. For an automatic run, it takes the SHA from the triggering publish run's own `release-manifest-<SHA>` artifact, because a `workflow_run` event reports the default branch head at trigger time, which can already be a later merge. It refuses a run that does not have exactly one such artifact. A dispatched run uses its input. Either way the SHA must be 40 lowercase hex characters. A dispatched run is named `Deploy <SHA>`, and an automatic one `Deploy after Publish Release Image run <id>`. The job summary records the SHA, the exit code and the wrapper's result line.
- The deploy job uses the `production` environment, which holds the deploy secrets and variables and limits deployments to `master`. It has no required reviewers, so every successful master publish deploys without a manual step. The deploy job has no GitHub token (`permissions: {}`). The resolving job has only `actions: read`, to list the publish run's artifacts.
- `concurrency` never cancels a running deploy. GitHub keeps at most one *pending* run per group, though: a newer run replaces a queued one, which is cancelled. When merges land close together, the newest release is deployed and the skipped one never is.
- The runner joins the tailnet as an ephemeral `tag:ci-deploy` node and connects over SSH to `mawareeth-deploy@DEPLOY_HOST`, with the host key pinned (`StrictHostKeyChecking=yes` against `DEPLOY_KNOWN_HOSTS`). It never uses public SSH.
- The SHA is the only thing it sends. The account's single key is `from="100.64.0.0/10",restrict,command=…`: it works only from a tailnet address, whatever the tailnet ACL says, and the host ignores every other part of the request. The forced command reads `SSH_ORIGINAL_COMMAND`, accepts exactly one lowercase 40-hex SHA, and runs `sudo -n /usr/local/sbin/mawareeth-deploy-release SHA`. Sudoers lets that user run only that path, with one 40-hex argument.

**Master is trusted code.** Each deploy runs code from the deployed commit as root: its `release_manifest.py`, `runtime.sh` and `release.sh`. Anyone who can merge to `master` can therefore run code as root on the next deploy, which now follows the merge automatically. Protect `master` (required reviews, no direct pushes) accordingly, and review deploy-script changes as production-access changes. The entry and wrapper themselves are fixed, installed copies. Their logic changes only when an administrator re-runs `install`, never through a deploy.

The root wrapper (`deploy/ci-deploy.sh`, installed as a fixed copy) proves the release on the host before it deploys anything. It runs these steps in order, as root:

1. It revalidates the SHA.
2. It takes the lock `/run/mawareeth-ci-deploy.lock`.
3. It opens a root-only log, `deploy/runtime/logs/ci-deploy-<UTC time>-<pid>.log`, prints its path first, and copies all further output there.
4. It refuses if the checkout `/srv/mawareeth` has local changes: `git status --porcelain -- deploy` must be empty (untracked files included, as `release.sh` requires), and no tracked file may be modified elsewhere.
5. It fetches `origin master` and requires the SHA to be on it.
6. It looks up the `release-manifest-<SHA>` artifacts through the GitHub API, with the token in `/etc/mawareeth/github-read.token`. It accepts only an unexpired artifact whose workflow run:
   - belongs to this repository (not a fork) and ran on `master`;
   - and, checked through the runs API, is a successful `workflow_run` run of `.github/workflows/deploy.yml` (Publish Release Image).

   That run's own `head_sha` is not compared with the SHA: a `workflow_run`-triggered run reports the default branch head at trigger time, which can already be a later merge. It downloads the newest such artifact and says how many others it ignored.
7. Before changing anything, it proves the release:
   - It validates the manifest with the release commit's own `release_manifest.py` (read with `git show <SHA>:deploy/release_manifest.py`): `validate --expected-repository <APP_IMAGE_REPOSITORY>` (read from `runtime.env`).
   - It requires `deployment_bundle.git_sha` to equal the SHA.
   - It reads the manifest's `ci.workflow_run_id` and fetches that run. It must be a successful `push` run of `.github/workflows/django.yml` (Django CI) on `master` in this repository, for exactly the SHA (`head_sha`). This proves the commit, so a missing, malformed or mismatched run is refused (64) with nothing changed.
8. It checks out the SHA. If that commit's `deploy/ci-deploy.sh` differs from the installed wrapper (its settings block aside), it logs a WARNING that `install` must be re-run; the deploy continues.
9. It pulls `application.image` by digest, within 30 minutes, and requires its `RepoDigests` to contain exactly that reference.
10. It installs the manifest at `/etc/mawareeth/release-manifest.json` (root, mode 0600).
11. It runs `runtime.sh prepare`, within 15 minutes.
12. It points `master` at the SHA (`git switch -C master <SHA>`), as the manual procedure leaves it.
13. It runs `release.sh deploy`, never with `--allow-contract`, never `recover`. `release.sh` keeps its own time limits.

If anything fails, or a hangup, interrupt or termination arrives, before `release.sh deploy` starts, the wrapper restores the previous checkout (branch and commit) and manifest. From then on `release.sh` owns rollback (see [Blue-green deployment](#blue-green-deployment)). The wrapper then ignores those signals and waits for `release.sh` to finish. Child processes never inherit the lock.

The token is never printed and never appears on a command line: curl reads it from a config on a pipe and does not send it to the artifact download's redirect host. An HTTP 401 or 403 is reported as "the GitHub read token is invalid or expired".

**A cancelled or timed-out job may still deploy.** The wrapper ignores SIGPIPE, and its output goes through `tee` into the host log, so a closed SSH channel never stops it. The job may end (cancelled, timed out, or the runner lost) while the deploy carries on. Before acting on such a job, check on the host:
- the log (`sudo ls -t /srv/mawareeth/deploy/runtime/logs/ci-deploy-*.log | head -n 1`; its last line is `ci-deploy: result=<stage>:<code>`);
- `sudo deploy/release.sh recover --dry-run`;
- `deploy/runtime.sh status`.

The job's result is the wrapper's exit code, and the last line of the output is `ci-deploy: result=<stage>:<code>`. The stage is one of `input`, `lock`, `preflight`, `fetch`, `artifact`, `checkout`, `validate`, `image`, `manifest`, `prepare` or `deploy`. The wrapper's own outcomes use codes 64–67 only. Every other code comes from the command that failed:

| Exit | From | Meaning | Host state |
|------|------|---------|------------|
| 0 | wrapper | Deployed and verified | New release serving; checkout on `master` at the SHA; its manifest installed |
| 64 | wrapper | Refused: bad SHA, not on `origin/master`, local changes, no valid artifact, API error or invalid/expired token, manifest rejected or for another commit, its Django CI run missing or not a successful master push run for the SHA, digest mismatch | Previous checkout and manifest (restored if already changed) |
| 65 | wrapper | Another CI deploy holds the wrapper lock | Nothing changed |
| 66 | wrapper | CRITICAL: restoring the previous checkout or manifest failed | Restore both by hand (the log names the previous commit) before deploying again |
| 67 | wrapper | A hangup, interrupt or termination arrived before `release.sh deploy` started | Restored |
| other, stage `image` | `docker pull` | The pull failed (124: it exceeded its time limit) | Restored |
| other, stage `prepare` | `runtime.sh prepare` | Prepare refused (2) or failed (124: time limit) | Restored |
| any nonzero, stage `deploy` | `release.sh deploy` | As in the [`release.sh` table](#blue-green-deployment). 4, 7 and 8 mean running `release.sh recover` by hand | Not restored; `release.sh` owns rollback |

Commands that are not deploys still run by hand on the host: contract releases (`--allow-contract`), `recover` and configuration rotation. The workflow cannot run them. The CI lock serializes CI deploys only. Manual `runtime.sh` and `release.sh` work takes `release.sh`'s own deploy lock, but nothing stops an operator from changing the checkout or manifest under a running CI deploy. Do no manual deploy work while a CI deploy runs.

**A stuck wrapper.**
- Find it with `pgrep -af mawareeth-deploy-release`, and its log as above.
- Before `release.sh deploy` starts (stage `fetch` to `prepare`), `sudo kill -TERM <pid>` stops it. It ends its child, restores and exits 67.
- During `release.sh deploy`, signal `release.sh` itself (`pgrep -af 'release.sh deploy'`), which takes its documented failure path. The wrapper ignores signals there and exits with `release.sh`'s code.
- The lock is a `flock` held only by the wrapper process, so it is released when the wrapper exits. The file `/run/mawareeth-ci-deploy.lock` itself can stay. `sudo fuser -v /run/mawareeth-ci-deploy.lock` shows any holder. Never delete the file while a wrapper runs.

<a id="github-actions-one-time-setup"></a>

### One-time setup

Each step changes production access, so each needs its own approval.

1. **Tailscale.**
   - In the tailnet policy, declare `tag:ci-deploy`, owned by the administrators.
   - Add an ACL grant that lets `tag:ci-deploy` reach only `mawareeth-prod:22`, and nothing else reach from that tag. For example: `{"action": "accept", "src": ["tag:ci-deploy"], "dst": ["mawareeth-prod:22"]}`, where `mawareeth-prod` is a host alias or tag for the server.
   - Create an OAuth client with the `auth_keys` write scope, limited to `tag:ci-deploy`. The action uses it to create ephemeral, pre-authorized nodes that are removed after the job.
   - The host already accepts SSH on `tailscale0` (see [Access, patching, and break-glass](#access-patching-and-break-glass)). The key's `from="100.64.0.0/10"` option is a second, host-side check that it is used only from the tailnet.
2. **GitHub token.** Create a fine-grained personal access token for this repository only, with **Actions: read** and nothing else, and an expiry you will track. On the host, install it so it never touches a command line or shell history, for example: `sudo install -o root -g root -m 0600 /dev/null /etc/mawareeth/github-read.token && sudoedit /etc/mawareeth/github-read.token`. The file holds the token alone on one line. Artifact downloads need an authenticated call even for a public repository. Once the token expires, deploys refuse with "the GitHub read token is invalid or expired". `monitor.sh install` sets up a daily [check](#github-read-token-check), and [`MawareethGithubTokenUnhealthy`](#runbook-mawareethgithubtokenunhealthy) warns 30 days before the expiry GitHub reports, so re-run `sudo deploy/monitor.sh token-check` after installing or replacing the token.
3. **Deploy key.** On an administrator workstation, run `ssh-keygen -t ed25519 -N '' -C mawareeth-ci-deploy -f ./mawareeth-ci-deploy`. Copy `mawareeth-ci-deploy.pub` to the host. The private key goes only into the GitHub secret below; delete the local copy afterwards.
4. **Host install.** As root from the checkout, on a clean `deploy/` tree at a release that contains `deploy/ci-deploy.sh`:

   ```console
   cd /srv/mawareeth && sudo deploy/ci-deploy.sh install /path/to/mawareeth-ci-deploy.pub
   ```

   It refuses before changing anything unless all of these hold:
   - the `deploy/` tree is clean;
   - sudo is 1.9.10 or later (the sudoers argument regex needs it; Ubuntu 24.04 ships 1.9.15);
   - `sshd -T` for the deploy user shows the default `AuthorizedKeysFile` and no `AuthorizedKeysCommand`;
   - the `origin` remote is a `github.com` `owner/repo` URL, which it bakes in as the API repository;
   - the token file is root:root mode 0600;
   - an existing `mawareeth-deploy` user is in no group but its own.

   It then:
   - creates the system user `mawareeth-deploy`, or repairs an existing one: home `/var/lib/mawareeth-deploy` (root-owned), shell `/bin/sh`, password `*`;
   - removes any `authorized_keys2`;
   - installs the entry `/usr/local/lib/mawareeth/mawareeth-deploy-entry` and the wrapper `/usr/local/sbin/mawareeth-deploy-release`, both root 0755;
   - writes `/etc/sudoers.d/91-mawareeth-deploy` (`mawareeth-deploy ALL=(root) NOPASSWD: /usr/local/sbin/mawareeth-deploy-release ^[0-9a-f]{40}$`), checked with `visudo -cf` first;
   - writes the single root-owned `authorized_keys` line `from="100.64.0.0/10",restrict,command="/usr/local/lib/mawareeth/mawareeth-deploy-entry" <key>`.

   The installed files are fixed copies: a deploy that checks out another commit never changes what runs as root. Re-run `install` (same key file) after any release that changes `deploy/ci-deploy.sh`; the deploy log warns when it is due.
5. **Pinned host key.** Over the tailnet, from an administrator workstation, print the host key with `ssh-keyscan -t ed25519 mawareeth-prod`. Compare its fingerprint (`ssh-keygen -lf`) with `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` read on the host over an existing session. Use the line only if the two match.
6. **GitHub `production` environment** (Settings → Environments):
   - No required reviewers: deploys follow each successful master publish. Limit deployment branches to `master`.
   - Secrets: `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`, and `DEPLOY_SSH_KEY` (the private key).
   - Variables: `DEPLOY_HOST`, the host's tailnet name (`mawareeth-prod`), and `DEPLOY_KNOWN_HOSTS`, the verified line from step 5. Its host name must match `DEPLOY_HOST`.
   - Keep these secrets out of repository-level settings.
7. **Images.** The host pulls `ghcr.io/...@sha256:...` itself. That works anonymously while the GHCR package is public. If it becomes private, log the host's root Docker in to GHCR with a read-only package token first.

### Running a deploy

1. Merge to `master`. `Django CI` runs, then `Publish Release Image` builds the image and uploads `release-manifest-<SHA>` (kept 90 days), then **Deploy Production** starts on its own.
2. To deploy a SHA by hand instead (a rollback or a retry), go to Actions → **Deploy Production** → Run workflow, on `master`, and enter the full SHA.
3. Follow the job log. It shows the log path, the wrapper's and `release.sh`'s messages, and the result line. The `release.sh` diagnostic logs stay on the host under `deploy/runtime/logs/`.

A red job shows which stage failed. Act on the exit code as the table above and the `release.sh` table describe. Rolling back is a dispatch of the earlier release's SHA, within the expand-migrate-contract rules and while its artifact still exists.

### Revoking access

Use any of these, fastest first:

- Remove the tag grant from the tailnet policy, or revoke the OAuth client. Then delete any leftover `tag:ci-deploy` machines in the Tailscale admin console; ephemeral nodes normally disappear on their own after the job.
- On the host, empty the key: `sudo truncate -s 0 /var/lib/mawareeth-deploy/.ssh/authorized_keys`.
- Delete the `DEPLOY_SSH_KEY` secret, or the `production` environment.
- Revoke the GitHub token and remove `/etc/mawareeth/github-read.token`. `MawareethGithubTokenUnhealthy` then fires at the next daily check, until a new token is installed.

None of these stops a deploy that is already running on the host: it completes, or it takes its failure path. To stop it, see "A stuck wrapper" above.

To remove the mechanism entirely, run `sudo rm -f /etc/sudoers.d/91-mawareeth-deploy /usr/local/sbin/mawareeth-deploy-release /usr/local/lib/mawareeth/mawareeth-deploy-entry`, then `sudo userdel mawareeth-deploy` and `sudo rm -rf /var/lib/mawareeth-deploy`. Rotate the deploy key by re-running `install` with a new public key and updating `DEPLOY_SSH_KEY`.

## Prerequisites and inputs

Run provisioning only from an administrator workstation, never from CI (CI's only production access is the SHA-only deploy in [Deploying from GitHub Actions](#deploying-from-github-actions)), with `bash`, `python3`, `jq`, OpenSSH, and the Hetzner `hcloud` CLI installed. Use a minimally scoped Hetzner token that can manage the one SSH key, firewall, and server. Agree the server name, key identity, SSH source CIDRs, and a weekly maintenance window before running.

Copy `host-baseline.env.example` to `host-baseline.env`; it is ignored by Git. Fill the token, server and key identity, paths to the matching public/private SSH keys, and comma-separated administrator CIDRs. `PUBLIC_WEB_SOURCES` is optional; leave it empty (`any`) unless you are [locking the origin to Cloudflare](#locking-the-origin-to-cloudflare). Keep the config mode 0600. The private key must be a regular file with mode 600 or stricter (no access for group or others) and must have no passphrase, because provisioning cannot answer a prompt; the public key must be a regular file that is not writable by group or others. The script refuses missing or malformed input, and key files that break these rules, before contacting Hetzner.

Run `bash deploy/provision-host.sh`. The first run creates Ubuntu 24.04 CX33 in `nbg1`, an edge firewall, delete and rebuild protection (the API sets them together), then bootstraps the guest. Re-runs reconcile the firewall, protection, and guest baseline without creating another matching server. An existing server with a different size, location, image, or baseline ownership label aborts for an explicit operator decision. Before any change the script looks up the server, SSH key, and firewall by exact name; a failed lookup (an invalid token, no connectivity, a rate limit) stops the run before anything is created or changed, and a name that matches more than one resource aborts for an operator decision. A firewall attached to any other server, or through a label selector (even one that matches only this host today), also needs an operator decision; detach it yourself first.

## Access, patching, and break-glass

Only listed CIDRs may SSH, and SSH requires an authorized key; password and root login are disabled after bootstrap. The listed CIDRs are enforced twice, by the Hetzner cloud firewall and by UFW on the host, so a changed workstation address needs both updated, and UFW can only be changed from a working session or the Hetzner console. After `monitor.sh install` and joining the tailnet, administrators can also SSH over Tailscale (`tailscale0`, `100.64.0.0/10`, still key-only); the tailnet ACL decides which devices may reach port 22. Prefer that path, and keep the public allow-list as the fallback. Re-running `bootstrap-host.sh` resets UFW, which drops both `tailscale0` rules, so re-run `monitor.sh install` afterwards. With `PUBLIC_WEB_SOURCES=cloudflare`, 80/443 are likewise limited in both firewalls (and in `DOCKER-USER`), so a change to `deploy/cloudflare-ips.txt` needs a provisioning rerun, followed by `monitor.sh install`. Ensure a second tested administrator key and Hetzner console access exist before changing access ranges. Do not remove the only permitted CIDR during maintenance. The `mawareeth-deploy` account (see [Deploying from GitHub Actions](#deploying-from-github-actions)) is not an administrator. Its one key works only from a tailnet address and can only start the SHA-only deploy wrapper, and the tailnet ACL lets only `tag:ci-deploy` nodes reach it. Ubuntu security updates are enabled automatically; review `/var/log/unattended-upgrades/` in the agreed weekly maintenance window and schedule any reboot deliberately.

## Runtime secrets

The baseline creates `/etc/mawareeth/runtime.env`, owned by root with mode 0600. Populate it directly on the server through an approved out-of-band administrative session, e.g. `sudoedit /etc/mawareeth/runtime.env`; never copy it into this repository, CI variables, command lines, or logs. Later runtime work decides the file format and consumers.

## Application runtime contract

With `DJANGO_ENV=production` the application refuses to start unless these are set: `DJANGO_KEY`, `DJANGO_ALLOWED_HOSTS` (explicit hostnames, no wildcards), `DJANGO_CSRF_TRUSTED_ORIGINS` (explicit `https://` origins), `DATABASE_URL`, `DATABASE_SSL_MODE`, `BREVO_SMTP_KEY`, `BREVO_SMTP_LOGIN`, and `SUPPORT_REPLY_DOMAIN` (the hostname of Ticket reply addresses, `t-<token>@<domain>`). Use `DATABASE_SSL_MODE=disable` for the private Compose PostgreSQL and `verify-ca`/`verify-full` for any new managed database; `prefer` is rejected because it silently falls back to plaintext. `require` is rejected too, because it never checks the server certificate. The verified modes also need `DATABASE_SSL_ROOT_CERT`: the in-container path of a readable CA file (e.g. a mounted Compose secret), not the certificate contents. Optional: `DATABASE_CONNECT_TIMEOUT` (default 5 seconds), `APP_VERSION`, `RELEASE_VERSION`, and `RELEASE_COMMIT_SHA` (baked into the image by CI), and `SUPPORT_INBOUND_SECRETS` (the inbound webhook secrets, see [Inbound email replies](#inbound-email-replies); empty disables the webhook).

Django trusts `X-Forwarded-Proto` from its upstream (`SECURE_PROXY_SSL_HEADER`), so it must stay reachable only through Caddy. Two invariants make that safe, and the offline tests (`deploy/tests/test_compose_runtime.sh`) pin both (case-insensitively for the header check, and also against `network_mode:` on the slots):

- **Caddy overwrites client forwarding headers.** Caddy 2.11 replaces any client-supplied `X-Forwarded-Proto`, `X-Forwarded-For`, and `X-Forwarded-Host` with its own values unless `trusted_proxies` is configured. Neither the Caddyfile nor the generated route sets `trusted_proxies` or forwards `X-Forwarded-*` with `header_up`; adding either needs an explicit decision.
- **The slots are `expose`-only.** `app-blue` and `app-green` (and the shared `x-app` template) declare `expose: 8000` and no `ports:`; only Caddy publishes TCP 80/443. A client can therefore reach Django only through Caddy.

Health probes are answered before host validation and the HTTPS redirect, so private plain-HTTP checks may target a slot directly, e.g. `http://app-blue:8000/health/ready/`:

- `/health/live/` — process liveness; touches no dependency. Public.
- `/health/ready/` — `200` only when PostgreSQL answers and every migration shipped in this release is applied; otherwise `503 {"status": "error"}` with no diagnostics. Public (external monitors probe it). On PostgreSQL both checks run in one transaction that first sets `SET LOCAL statement_timeout = '2s'` and `lock_timeout = '2s'`. Each limit applies per statement (the probe runs a few statements), so a stalled or locked database fails the probe after about 2 seconds per stuck statement with `503`, the cause logged server-side, instead of pinning a gunicorn worker until gunicorn's 60s timeout. The settings end with that transaction, so pooled connections (`conn_max_age=600`) keep their defaults; when the probe is called inside an existing atomic block it skips them rather than change the outer transaction. Connecting is not covered: it is bounded by `DATABASE_CONNECT_TIMEOUT` (default 5 seconds).
- `/health/release/` — application version, release, and commit identity. **Never served through the edge:** Caddy answers `404` itself for `/health/release*`, for every client, without contacting the app. There is deliberately no source-address exception: Docker IPv6 is off, so IPv6 clients reach Caddy through docker-proxy and appear as the private bridge gateway, and an address allowlist would expose the identity to them. The identity is reached only by direct slot probes (`release.sh` probes inside the slot container, in-network `http://app-<slot>:8000/health/release/` checks, the CI smoke test).

Changing the Caddyfile on a running host takes effect only after Caddy reloads it: the next `release.sh deploy` reloads Caddy when it switches routes, or reload it deliberately with `docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile` (with the runtime's Compose project and environment). Then confirm from outside the host that `https://DOMAIN/health/release/` answers `404`. If it still answers `200`, Caddy is reading the file it started with (a single-file bind mount keeps the original file when a checkout replaces it), and the Caddy container must be recreated in a maintenance window.

## Audit checks

On the host, `sudo ufw status numbered` must show TCP 22 only from the configured CIDRs and TCP 80/443 only (only from the Cloudflare ranges with `PUBLIC_WEB_SOURCES=cloudflare`); it must not show app, Docker, or PostgreSQL ports. In Hetzner, inspect the attached edge firewall for the same allow-list. Confirm `sudo sshd -T | grep -E 'passwordauthentication|permitrootlogin|pubkeyauthentication'`, `docker --version`, `docker compose version`, `stat -c '%U %G %a' /etc/mawareeth/runtime.env`, and `hcloud server describe SERVER` (deletion protection). Public checks must find only ports 80 and 443 (with `PUBLIC_WEB_SOURCES=cloudflare`, not even those from outside Cloudflare); port 22 is reachable only from an approved source.

Also confirm the Docker-port backstop is active and in effect: `systemctl is-active mawareeth-docker-firewall.service` must report `active`, and `sudo iptables -L DOCKER-USER -n` (plus `sudo ip6tables -L DOCKER-USER -n` where IPv6 is enabled) must show only the established-traffic accept, the 80/443 accept (one per Cloudflare range of that family with `PUBLIC_WEB_SOURCES=cloudflare`), a `RETURN` for traffic arriving from `docker0` and from `br-+` (connections containers start, such as DNS, Brevo, and the Storage Box; they continue to Docker's own rules), and the trailing drop. Without those two `RETURN` rules every container-started connection except to ports 80 and 443 is dropped, including DNS. Docker recreates its own chain independently of `ufw`, so the unit declares `BindsTo=docker.service` and `PartOf=docker.service` and is installed into `docker.service.wants`: it stops with Docker for any reason (including a crash) and reapplies the rules whenever Docker starts or restarts. `systemctl show -p BindsTo,PartOf,WantedBy mawareeth-docker-firewall.service` must list `docker.service`; on a host bootstrapped before this was added, rerun `bootstrap-host.sh` (idempotent) to install the updated unit. The same checks still apply after a `systemctl restart docker`.

## Heroku cutover history

Production moved from Heroku to this host on 2026-11-01, and Heroku is destroyed. See `_bmad-output/archive/phase-1/implementation-artifacts/spec-0-10-execute-production-cutover-and-retire-heroku.md` for timings and findings. The rehearsal and inventory tooling and their runbooks were removed afterwards; the last commit that has them is `e61f4dd`.

The final state of the Heroku database is kept in the restic repository as snapshot tag `heroku-final` (`heroku-final-20261101.dump`, a `pg_dump -Fc --schema=public` archive). Nightly retention never prunes it, because it lacks the `complete` tag. To inspect it, run Restic with the same repository settings as `backup.sh`, then `dump latest /heroku-final-20261101.dump --tag heroku-final` into `pg_restore -l` (or `pg_restore` into a scratch database, never into production).


## Capacity evidence

After candidate readiness and identity checks, `release.sh deploy` runs `release_check`
and `capacity_check --enforce-interview --json /tmp/capacity.json` with `exec -T`, before switching the route.
Each check is bounded by `MAWAREETH_DEPLOY_CHECK_TIMEOUT` (default 600 seconds).
Either failure aborts the candidate while the prior slot remains serving. Output is
kept in the root-only deploy log. Both slots are running during this measurement.

`release_check` also refuses a candidate whose Saved-case snapshot writer
(`SNAPSHOT_WRITE_VERSION`) the rollback target cannot read. Before running it,
`release.sh deploy` asks the active slot's `/health/release/` for `snapshot_reads`
and passes them as `--rollback-reads`; an image that does not report them (the
phase-1 image `02d3627`) counts as reading schema 1 only, and so does a slot whose
answer cannot be read. So switching the writer to 2 (and then running
`backfill_saved_cases`) needs one deploy of a schema-2-reading image with writer 1
first; a deploy that sets writer 2 over a schema-1-only slot aborts before the route
moves. A first (bootstrap) deploy has no rollback target and skips this check.

The same check compares snapshot *content*. `/health/release/` also reports
`snapshot_relationships` and `snapshot_features` (what the image's readers accept)
and `snapshot_writes_relationships` and `snapshot_writes_features` (what its
persisting writer can emit). `release.sh deploy` passes the active slot's reader
advertisement as `--rollback-relationships` and `--rollback-features`, and
`release_check` fails `rollback` when this image's writer can emit a relationship
code or feature (`country_basis`, `answers`, `offsets`, `bequest_prompt_dismissal`, `estate_currency`) the rollback slot does not advertise.
An image that advertises nothing, such as #128 (`68ec6dd4`), counts as the baseline:
the 23 relationship codes it read and no features. A malformed advertisement is
read the same way.

`SNAPSHOT_WRITE_EXTENDED` (`0` or `1`, default `0`) stages this. While it is `0`, a
save, autosave or Saved-case creation that holds a relationship code outside the
baseline, a Country pin or answers is refused with `unsupported_content` and writes
nothing; previews and the live session are unaffected, and the image advertises a
baseline-only writer, so deploying it over #128 passes. Rollout: deploy the Epic 14
image with the setting off; once it is the active slot, set
`SNAPSHOT_WRITE_EXTENDED=1` with a `--rotate-config` deploy, whose rollback slot is then
an image that advertises the full content. `release_check` refuses that deploy while
the rollback slot does not advertise the content. Keep the window short: while the
setting is off, a signed-in user cannot save a case whose later death derives a newer
code (a daughter becomes the grandson's `paternal_aunt`), not only one that adds a
newer relative. In that window `capacity_check` reports the affected workload's
autosave as `"skipped": "unsupported_content"` instead of measuring it.

**Read first, write later.** New relationship codes and features ship readable but held
back from the writer: list them in `WRITER_HELD_RELATIONSHIPS` / `WRITER_HELD_FEATURES`
in `api/snapshots.py`, and a save that holds them is refused with `unsupported_content`,
except a held `bequest_prompt_dismissal`, which the save drops (the prompt shows again),
so that save still succeeds. A new feature must also be added to `FEATURE_FIELDS` (or
dropped at save) so holding it is enforced; the gate's test checks this.
`estate_currency` went out this way and is now released: the reader shipped first, and once it was the active slot
and recorded in `api/fixtures/snapshots/matrix.json`, the hold was removed. The currency chooser is on wherever the
writer can emit the feature (`SNAPSHOT_WRITE_VERSION=2` and `SNAPSHOT_WRITE_EXTENDED=1`), and a new case there follows
the Country law's or Locale's currency instead of always starting in SAR. A case already in progress stays SAR until
its user picks another. Rolling back to an image that holds the feature keeps such cases open and calculating, but
refuses to save a case started, or given another currency, under the newer release (`unsupported_content`, nothing
written). The exception is a case whose user explicitly picked SAR: it is stored without a currency, as before the
release, and still saves. That older image cannot be changed, so prefer fixing forward unless the fault is worse than lost saving.
For each held entry, once the reader image is the active production slot, record its content: read the active
slot's `/health/release/`, confirm its `commit` is the image's, and copy
`snapshot_relationships`/`snapshot_features` into `reads_relationships`/`reads_features`
and `snapshot_writes_relationships`/`snapshot_writes_features` into
`writes_relationships`/`writes_features` of a new entry in
`api/fixtures/snapshots/matrix.json` (writes reflect the image's full writer, with
`SNAPSHOT_WRITE_EXTENDED=1`, which is what production runs). Release the writer in a
later release by removing the held entries. The `snapshots` gate of `release_check` (run in CI) fails a branch
whose writer emits content the latest recorded image does not read, so ordinary CI
deploys pass the rollback gate with `SNAPSHOT_WRITE_EXTENDED=1` left on.

The capacity log contains a JSON object with the image commit, the network model and
two groups of workloads. `workloads` holds the five 8.11 workloads: `standard_school`,
`standard_compare`, `fifty_compare`, `later_deaths_compare` and `disagree_compare`. Each
phase reports n, p50, p95, max (milliseconds), busy/conflict counts and `passed`. Standard
engine p95 must be below 200 ms; every end-to-end p95 (server plus modeled client time) must
be below 1000 ms. Other engine timings are informational. Retries and session lock waits
remain in measured samples. The model uses 150 ms RTT, 1600 kbps down, 750 kbps up and 100 ms
rendering. Response bodies are counted gzip-compressed (level 5), as Caddy's `encode zstd gzip`
sends them.

`workloads` also holds two Country workloads for each live Country version, so every deploy measures them:
`country_<id>_<version>_standard` (the five-heir family, engine p95 below 200 ms) and
`country_<id>_<version>_fifty` (50 Heirs), both with preview p95 below 1000 ms. `countries` lists the versions
measured and whether each is live. To measure a version before its go-live, name it with `--country`. It becomes
usable only inside that command's process: visitors are never offered it. The slot's image must hold the version file.

```console
docker compose -p mawareeth exec -T app-blue python manage.py capacity_check --no-interview --samples 20 --country sa@2022-06-17
docker compose -p mawareeth exec -T app-green python manage.py capacity_check --no-interview --samples 20 --country sa@2022-06-17
```

`interview` (Story 9.12) holds the Interview action mix. For each of `school` (the five-heir
standard family, Hanbali, grown to 47 Heirs), `compare` (all four Schools) and
`two_later_deaths` (two later estates), it times `add`, `bulk_add` (three more Heirs), `edit`,
`delete` (the cascade probe, then the confirmed removal; the later-death case removes the
person whose estate goes with them), `drop` (an anchored add; a drop onto the deceased while
the writer is schema 1) and `undo` (a restore of the earlier snapshot) through to a validated
current-revision preview. Each action runs from a restored Case, so the Case ends at up to 50
Heirs; the restore and any change an Undo reverses happen outside the timer. The contention
writer runs against the same Case in every workload. Each action reports the same fields as
above plus `samples_ms`, the raw end-to-end latencies. Each must stay below 1000 ms at p95, and
`interview_passed` is true only when all do.
The JSON also carries `device` and `network` (labels, `model` unless `--device` and `--network`
say otherwise; `network` also holds the modeled figures) and `workload` (the base Heirs, later
deaths, School and actions of each Interview Case). It holds no names, ids or family payloads.
`--no-interview` skips the mix, and then `interview`, `workload` and `interview_passed` are absent.

The deploy runs the Interview mix with `--enforce-interview`, so a missed Interview budget aborts
the candidate: the command exits 1 and the candidate is not switched. A miss is named in the output
(`budget missed: interview school add`) and sets `interview_passed: false`. Story 9.15 shrank the Undo
request (the snapshot is uploaded gzipped+base64 as `snapshot_gz`), bringing the `two_later_deaths`
actions, Undo included, under 1000 ms; `--no-interview` skips the mix, and then `interview`,
`workload` and `interview_passed` are absent.

The model does not replace a device. The real mid-range phone over 4G, the screen-reader runs
and real 400% zoom are manual gate items listed in
`_bmad-output/implementation-artifacts/epic-9-gate-evidence.md`.

To repeat in a slot, using the same Compose/runtime environment as the deployment:

```console
docker compose -p mawareeth exec -T app-blue python manage.py capacity_check --enforce-interview --samples 20 --json /tmp/capacity.json
docker compose -p mawareeth exec -T app-blue cat /tmp/capacity.json
```

The contention writer stands for the other slot, so on Linux (the release image and CI) it runs
in its own forked process, as a slot does, and the evidence says `"contention_writer": "process"`.
Elsewhere it is a thread (`"thread"`), which shares the timed requests' GIL and so overstates their
time: before December 2026 it was a thread everywhere, and `two_later_deaths` sat at 930-1040 ms
p95 and failed four of seven deploys on noise alone. It starts before the autosave worker's thread,
because a fork copies only the calling thread. It rests a random 100-200 ms between its edits: still faster
than a person, but it cannot keep winning against the same sample, as it did when it rested 2 ms (that failed
the first Saudi Arabia deploy on 109 conflicts, with a 3 ms engine). In `workloads`, the
harness waits, outside the timer, for a new edit before every fifth sample, so 20 samples meet at least four;
a writer that lands none within 10 seconds is a setup failure. `contending_edits` counts its edits. The
Interview mix reports that count too, but guarantees no minimum: 0 there means the action met no edit.

`--no-contention` is diagnostic only. The harness deletes its own Session rows,
even on failure, and never modifies Saved cases, shares or invitations. Its requests never
count in the product metrics (`metrics/DICTIONARY.md`).

Epic 8 adds no tables: its schema additions are `api_savedcase.revision` and
`api_savedcase.name`. Story 20.4 adds `public_api_prefilltoken` and Story 20.6 adds `public_api_apikey` and `public_api_usagecounter` (a request with a key reads one row, and a calculation answered for it writes one); these are part of the public API's budget.

### Public API load run

`public_api_load` proves the capacity and exactness gates of the public API and the MCP server with **both slots running**. It is run by hand before a wave of the public surface ships, never by `release.sh`. It makes synthetic traffic only and removes its own windows, tokens, keys, usage and event counts, also after a failure; what a killed run left is removed by the next run that uses the same `--json` path. It locks only rows it made, and real clients' limits and counts are unaffected. It does load the host, so run it in a quiet hour. The stall phase makes 8 answers of 503 on purpose, 4 on each slot, so `MawareethPublicApiUnavailable` (5 or more) may send one email and its resolved email; whether it does depends on how long the idle slot stays up.

Both slots must run the same release: deploy the release twice, so that both slot records name it, then start the idle slot. If the run says a target `did not answer`, the slot is still starting: run it again.

```console
docker compose -p mawareeth start app-<idle>
docker compose -p mawareeth exec -T app-<active> python manage.py public_api_load \
  --target http://app-blue:8000 --target http://app-green:8000 --label "shared host, <date>" --json /tmp/load.json
```

A token whose answer never arrived (a request that timed out) cannot be removed; it expires within 7 days. Exit 0: every gate passed. Exit 1: a gate missed and is named; read `gates` in the result. Exit 2: the run cannot be trusted (a target unreachable or on another release, the public API off, an unexpected status or answer); there is no result file. Options: `--samples` (requests of each group, default 20), `--concurrency` (default 4).

| Gate | Passes when |
|------|-------------|
| `latency` | every request of the group was answered 200 and its p95 is under 1000 ms, measured by the client with the connection. Groups: keyless API, keyed API and keyless MCP, each for 50 Heirs and for 50 Heirs with 2 later deaths, compare, one School and the preset with the most data; plus 50 Heirs under every other live preset |
| `admission` | the admission windows and event counts equal the requests admitted, and one address and one small-quota key, each sending 20 over their limit at once to both slots, get exactly their limit |
| `usage` | each key's usage equals its answered calculations |
| `lock_wait` | no sampled lock wait on the public tables reaches 500 ms and no request of the timed phase got 503; the burst of the `admission` gate is sampled too |
| `stall` | with the run's own window row, then its own usage row, locked, each slot answers 503 in under 1000 ms, and 200 after release |
| `database_scan` | no table holds the run's sentinel name, a raw key, a raw token or a synthetic address |

Then scan the logs, giving the file of hashes the run wrote beside its result (`/tmp/load.json.hashes`, hashes only), and copy both files off the container before stopping the idle slot:

```console
set -o pipefail
docker compose -p mawareeth logs --no-color --since 1h app-blue app-green caddy postgres 2>&1 \
  | docker compose -p mawareeth exec -T app-<active> python manage.py public_api_scan_logs --hashes /tmp/load.json.hashes; echo "exit $?"
docker compose -p mawareeth cp app-<active>:/tmp/load.json /root/public-api-load.json
docker compose -p mawareeth cp app-<active>:/tmp/load.json.hashes /root/public-api-load.json.hashes
docker compose -p mawareeth stop app-<idle>
```

It prints counts and line numbers, never the text: exit 0 nothing found, 1 a hit, 2 the input holds no public API line or the hashes file holds no hashes; with `pipefail`, any other exit means the logs could not be read whole. Record the results in `_bmad-output/implementation-artifacts/wave-4-checklist.md`.

## Legacy draft purge

Take a fresh restic backup and confirm that it succeeded before purging:

```console
sudo deploy/backup.sh backup
```

Use the active slot in the same Compose/runtime environment as deployment
(replace `app-blue` below with `app-green` if green is active):

```console
docker compose -p mawareeth exec -T app-blue python manage.py purge_empty_legacy_drafts --dry-run --expect 1145
```

Check `no_deceased=841 no_heirs=304 total=1145` (the production dry run of
2026-11-18 found exactly this) and the ascending ids.
Output contains only reason keys, counts and integer ids; no family data.
If the expected count differs, the command fails without deleting anything;
resolve the difference before proceeding (legacy pages can still create drafts).
After confirming the backup and dry-run counts, run:

```console
docker compose -p mawareeth exec -T app-blue python manage.py purge_empty_legacy_drafts --expect 1145
```

Check `deleted=1145`. The command reclassifies candidates under root-row locks
and deletes matching roots and their dependent legacy rows in one transaction.
Selection requires an unconvertible root with no root Deceased or no root Heir.
Populated roots are kept even if a later layer is broken. Saved cases, shares,
invites and users are untouched.

Calculation 2402 (owner 1829) is not selected: it has heirs (a mother and three
daughters). Its second, unlinked deceased row (11034) was deleted on 2026-11-19 by
owner decision, keeping the deceased the family is attached to (11033); the
removed row is kept root-only in
`deploy/runtime/backup/calc-2402-deceased-11034-20261119.txt`. 2402 now converts
and was turned into Saved case 2055 for its owner the same day.

Record the production purge date and deleted count in the legacy-import entry in
`_bmad-output/implementation-artifacts/deferred-work.md`.
