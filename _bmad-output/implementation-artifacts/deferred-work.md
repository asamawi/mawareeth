# Deferred Work

- source_spec: `_bmad-output/implementation-artifacts/spec-1-7c-relatives-linked-into-a-later-death.md`
  summary: Qualified review of the automatic relatives derivation table and ambiguity questions.
  evidence: Review all 23 lineage paths, full and half siblings, unnamed parents, multiple wives and female deceased cases in `api/kinship.py` before production reliance; Arabic and French wording also needs native review.

This backlog records work that remains open, grouped by area.
Entries use `- source_spec: <path in backticks> | none`, followed by one-line `summary:` and `evidence:` fields and an optional `resolved_by:` field.
Completed and obsolete items are removed; their history is in git.

## Deploy & host

- source_spec: `_bmad-output/implementation-artifacts/spec-0-4-create-secured-hetzner-host-baseline.md`
  summary: Document the admin user's passwordless sudo grant and the first-connection TOFU host-key acceptance (`StrictHostKeyChecking=accept-new`) as deliberate tradeoffs, and add a break-glass recovery procedure for an SSH lockout.
  evidence: Both are real, currently-undocumented security-relevant decisions in `bootstrap-host.sh`/`provision-host.sh`; `deploy/README.md` only warns "do not remove the only permitted CIDR" with no recovery path if it happens anyway.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-bootstrap-sandboxed-guest-validation-run.md`
  summary: Execute `bootstrap-host.sh`'s later public-web steps (`require_ufw_ipv6`, `converge_docker_web_rules`, `allow_public_web`, `persist_web_sources`) through the entry point, not only by call-line checks.
  evidence: The sandboxed run in `test_host_baseline.sh` stops at the first host change (`apt-get update`), so these steps are still proven only by `grep -cx` call checks and extracted-helper runs; reaching them needs stand-ins for the shell redirections into `/etc` that PATH stubs cannot intercept.

- source_spec: `_bmad-output/implementation-artifacts/spec-0-2-make-django-production-ready.md`
  summary: Deploy-check the real runtime configuration (e.g. `DJANGO_KEY` strength, `security.W009`), not just build placeholders.
  evidence: Image build and CI both run `check --deploy` with placeholder values; the runtime only enforces presence. Pre-existing.

- source_spec: `_bmad-output/implementation-artifacts/spec-0-5-build-the-private-compose-runtime.md`
  summary: Add an operator-approved retention and cleanup workflow for superseded content-addressed runtime snapshots after secret rotation.
  evidence: Snapshot lifecycle is a distinct operational policy requiring rollback-retention decisions; Story 0-5 safely creates immutable snapshots but does not delete prior secret material automatically.

- source_spec: `_bmad-output/implementation-artifacts/spec-0-6-implement-safe-blue-green-deployment.md`
  summary: Extend the supported runtime-configuration rotation to adopt the new snapshot in both slots with overlap for compatibility-affecting keys.
  evidence: Both-slot adoption of the new snapshot with overlap for compatibility-affecting keys remains unsupported. Partly shipped in `0a35899`: `release.sh deploy --rotate-config` and the README procedure rotate the candidate while the prior slot retains its old configuration.

## Backup & restore

- source_spec: `_bmad-output/implementation-artifacts/spec-0-7-implement-encrypted-backup-and-restore.md`
  summary: Run an application-level check (`manage.py migrate --check` from the release image) against the database that `verify-restore` restores, in addition to the per-table counts and content checksums.
  evidence: Review of 0.7 noted that a dump restoring with corrupted values but correct row counts would pass; counts satisfy the story's acceptance criteria but do not prove content integrity. Partly shipped in `620fbf8`: content checksums cover every user table; the application-level check remains open. Deferred by the backup/restore integrity spec: the throwaway PostgreSQL runs with `--network none`, so running the app image against it needs a private network and runtime secrets in the restore path; the content checksums already cover `django_migrations` exactly, so this would only add proof that the restored schema matches the code. Sources: `_bmad-output/implementation-artifacts/spec-0-7-implement-encrypted-backup-and-restore.md`; `_bmad-output/implementation-artifacts/spec-deferred-backup-restore-integrity.md`.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-pre-rehearsal-fixes.md`
  summary: Decide whether a host-state failure should keep that night's database dump and manifest (recording a degraded `host-state` result) instead of discarding the whole backup run.
  evidence: Review found that a deploy overlapping the nightly backup (a `.prev` record or snapshot removed between collection and `tar`) fails the run at `host-state` and discards a good `mawareeth.dump`, pushing the effective RPO to 48h; the approved intent chose fail-the-whole-run, so changing it needs a decision.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-backup-restore-integrity.md`
  summary: Add a CI job (or a docker-gated section of `deploy/tests/test_backup.sh`) that runs the exact `output_settings_sql` + `count_sql` from `backup.sh` on the pinned `POSTGRES_IMAGE`, round-trips the data through `pg_dump -Fc | pg_restore --no-owner --no-acl` into a server with different TimeZone/DateStyle defaults, and asserts every line matches `count_line_re` and that the output is unchanged.
  evidence: Review found that the stub suites only text-match the checksum SQL, so a broken cast or a missing setting would pass CI and surface only as `failed:dump` nightly or `checksum-mismatch` monthly; the round trip was verified once by hand on postgres:17.11 during this story, but nothing repeats it.

- source_spec: `_bmad-output/implementation-artifacts/spec-gh-64-backup-integrity-review-fixes.md`
  summary: Run the backup's count and checksum pass alongside `pg_dump` (both inside the exported snapshot) so the snapshot's xmin horizon is held for max(count, dump) instead of their sum.
  evidence: Deferred by the #64 review-fixes spec ("Never: running the checksum pass concurrently with `pg_dump`"); today `dump_and_count` checksums every table and only then starts `pg_dump --snapshot`, so the REPEATABLE READ transaction, and the vacuum horizon it pins on production, lasts for both passes back to back.

## Monitoring & alerts

- source_spec: `_bmad-output/implementation-artifacts/spec-0-8-add-monitoring-and-operational-controls.md`
  summary: Add external dead-man coverage for the shared p1 SMTP relay so a stopped relay is detected between quarterly alert-path drills.
  evidence: Review of 0.8 noted every host-side Mawareeth alert depends on p1's Prometheus/Alertmanager/SMTP; if any stops, all Mawareeth alerts go silent while Better Stack covers only the public endpoint. Complements the existing quarterly alert-path drill. Partly shipped in `ba2f7c7`: Watchdog/Better Stack cover Prometheus, Alertmanager and reachability; SMTP remains covered only by quarterly drills.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-collector-failure-alerts.md`
  summary: Prove at runtime that Alertmanager suppresses host alerts (including the new `MawareethHostMetricsMissing`, whose absent() branches fire during a scrape outage) while `MawareethHostDown` fires for the same project.
  evidence: `deploy/tests/test_monitor.sh` checks receiver selection with `amtool` and the inhibit matchers as text only; no harness evaluates inhibition. Settle with a throwaway Alertmanager that receives both alerts and lists `/api/v2/alerts?inhibited=false`, or rely on the quarterly alert-path drill.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-monitoring-gaps.md`
  summary: Move the Better Stack heartbeat URL out of `alertmanager.yml` into a root-only file read through `webhook_configs[].url_file`, if p1's Alertmanager version supports it.
  evidence: Review noted that substituting `${MAWAREETH_HEARTBEAT_URL}` puts a bearer URL into the generated config and depends on SCDF's config generator keeping a new variable; p1's Alertmanager version was not checked.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-monitoring-gaps.md`
  summary: Decide whether `MawareethMemoryPressure`'s swap branch (more than 50% of swap used for 10m) should use swap activity (`rate(node_vmstat_pswpin/pswpout)`) or memory PSI instead, since Linux does not free swap after pressure passes.
  evidence: Review found that a host can stay above 50% swap used long after pressure ends, which gives a warning that never resolves; the approved matrix specifies used-swap, so changing it needs a decision. Hetzner Ubuntu images ship without swap, so the branch is dormant until swap is added.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-credential-expiry-alerts.md`
  summary: Extend `monitor.sh token-check` with a read-only probe of the repository's Actions artifacts endpoint, so a token that is alive but lost Actions read or repository access alerts before a deploy fails.
  evidence: Review found that `/rate_limit` returns 200 for any live token, so `MawareethGithubTokenUnhealthy` stays silent for a re-scoped token; the approved spec limits the check to `/rate_limit` to spend no quota, and the runbook now documents the blind spot.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-credential-expiry-alerts.md`
  summary: Alert when a certificate file the running configuration requires disappears (`cert.pem` in cloudflare mode, the AOP files under `ORIGIN_CLIENT_AUTH=require`), for example by comparing file presence with the edge mode.
  evidence: Review found that deleting a required file removes its series, so an active `MawareethOriginCertificateExpiring` resolves and nothing fires until the next preflight; the approved matrix makes an absent file publish nothing, and telling required from unused needs `monitor.sh` to read `runtime.env`, which the spec lists as Ask First.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-credential-expiry-alerts.md`
  summary: Decide whether a token record moving from a dated `expires_epoch` to `never` should be flagged, since a renamed or stripped GitHub expiry header would silently turn off the 30-day token alert.
  evidence: Review found that HTTP 200 without `github-authentication-token-expiration` overwrites a known expiry with `never`; the approved matrix treats a missing header as a never-expiring token, and treating the change as an error would also alert on a legitimate rotation to a non-expiring token.

## CI

- source_spec: `_bmad-output/implementation-artifacts/spec-cloudflare-authenticated-origin-pulls.md`
  summary: Add a CI job that starts Caddy with the cloudflare-aop snippets and a throwaway CA, and proves live that a handshake without a client certificate, or with one from another CA, fails on both names while the throwaway client certificate succeeds.
  evidence: CI only runs `caddy adapt --validate` plus JSON shape checks, and test_release.sh uses a curl stub; the live handshake behaviour was checked once by hand during implementation and is not guarded against regressions.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-drf-foundation.md`
  summary: Watch npm dependencies for vulnerabilities and move off `eslint@9`, which npm reports as unsupported.
  evidence: The new `web` job runs no audit and the diff adds no update tooling, so nothing flags a Next or React advisory.

## Edge / Cloudflare

- source_spec: `_bmad-output/implementation-artifacts/spec-cloudflare-authenticated-origin-pulls.md`
  summary: Give the operator a check of Cloudflare's side of per-hostname Authenticated Origin Pulls (both hostnames `enabled` and status `active` via the API, or a probe through Cloudflare), since release.sh's loopback probes present the client certificate themselves and pass even when Cloudflare does not.
  evidence: Review noted a deploy with `require` succeeds while Cloudflare lacks or has lost the hostname association, leaving visitors on 52x; only the manual enablement order protects against it.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-content-security-policy.md`
  summary: Exercise Facebook and LinkedIn social login live on the deployed stack under the new CSP `form-action`.
  evidence: The export CSP allows `form-action 'self' https://www.facebook.com https://www.linkedin.com` because `/social-auth/login/…` redirects to those origins and Chrome applies `form-action` to redirects. Not testable locally; confirm both providers complete sign-in.

## Django / API

- source_spec: `_bmad-output/implementation-artifacts/spec-1-7-successive-deaths-manasikhat-in-the-interview.md`
  summary: Arrange qualified fiqh review of layered previews built from interview input.
  evidence: Story 1.7a adds linked identities, inferred death order and combined shares across layers; these interview-built previews need qualified review across the supported schools.

- source_spec: none
  summary: Run real end-to-end testing of the OAuth/social-login flow after the oauthlib and social-auth-core major-version upgrades.
  evidence: Both are major-version bumps directly backing `mawareeth/settings.py`'s social-login configuration; flattening `requirements.txt` (this story's earlier fix) made GitHub's dependency graph visible for the first time, surfacing these alerts. Deferred rather than bumped blind because a regression here breaks login, not just a lint check, and this environment has no way to exercise the live OAuth flow end-to-end. Partly shipped in `43eb2f1`, `e39cb3e` and `e800326`: dependency upgrades landed; no end-to-end social-login evidence is recorded.

- source_spec: `_bmad-output/implementation-artifacts/spec-calc-access-control.md`
  summary: Stop `ResultsView` and `NewResultsView` writing to the database on GET through `compute()`.
  evidence: Touches calculation behavior, which that spec leaves unchanged; Epic 2's pure engine is the natural place to resolve it.

- source_spec: `_bmad-output/implementation-artifacts/spec-calc-access-control.md`
  summary: Review production access logs for past anonymous writes and cross-account reads on calc routes, since the app keeps no audit trail of them.
  evidence: An operational investigation of possible past exposure, not a code change, and the outcome may require notifying users.

- source_spec: `_bmad-output/implementation-artifacts/spec-calc-access-control.md`
  summary: Count production `Calculation` rows with `user=None` and decide what happens to them, since the app now answers 404 for them and only Django admin reaches them.
  evidence: The count was not checked before the change, so the number of affected cases is unknown.


- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-case-write-integrity.md`
  summary: Decide whether to bound the case write lock wait (for example `SET LOCAL lock_timeout` with a clear "another change is in progress" response) and add a metric or log for lock wait time, before the interview opens widely.
  evidence: `CaseWriteLockMiddleware` waits with no timeout, so one visitor firing many parallel writes, or a hung request inside the lock, ties up workers and DB connections until gunicorn's timeout; the spec put any lock timeout under Ask First, and review flagged the lack of visibility.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-compute-transaction.md`
  summary: Decide whether to bound the `compute()` row-lock wait (for example `SET LOCAL lock_timeout`) on the results pages, which run it on every GET.
  evidence: Overlapping results-page views of one case now wait on `select_for_update()` with no limit, so a slow or stuck run ties up web workers; the spec put any lock timeout under Ask First.

- source_spec: `_bmad-output/implementation-artifacts/spec-perf-two-later-death-preview-server-time.md`
  summary: PLANNED as Story 9.16 (option b, 2026-11-28; `epics.md`). Capacity headroom: give two-later-death Interview actions headroom under the release capacity gate (p95 < 1,000 ms); options are (a) solve the four Sunni schools once when no school-specific rule can apply to any estate (~70 ms on production; owner declined on 2026-11-26 for legal-correctness risk) or (b) shrink the preview response (~16 KB gzipped vs ~5 KB for `compare`; changes the API contract and the web parser).
  evidence: The 957742e0 deploy (PR #115, 2026-11-26) passed `capacity_check --enforce-interview` with two_later_deaths p95 858–998 ms, 2 ms under budget (preview median 132 ms, write ~55 ms, network model ~530 ms). A slower host moment can fail a later deploy's gate; a failed gate leaves the route unchanged.

## Calculation engine & proof

- source_spec: `_bmad-output/implementation-artifacts/spec-2-1-standard-share-calculation-sunni-schools.md`
  summary: Add the Jafari school in its own story: its rules (no awl or radd as the Sunni schools have them, its own order of heirs and blocking), plus the relationships it needs that the engine does not model yet.
  evidence: `compute(madhab='jafari')` raises `UnsupportedCase` with `school_not_supported`. Jafari needs at least the distinction between paternal and maternal lines for grandparents, siblings and uncles, which the current relationship types do not record.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-1-standard-share-calculation-sunni-schools.md`
  summary: Get a ruling on the Malikiyya (husband, mother or grandmother, grandfather, two or more maternal siblings and a paternal brother) for the Maliki school, then replace the refusal with a result.
  evidence: The case raises `UnsupportedCase` with `malikiyya_disputed` under Maliki. Shafi'i gives the muqasama result (1/2, 1/6, 1/6, 0, 1/6 in the fixture).

- source_spec: `_bmad-output/implementation-artifacts/spec-2-1-standard-share-calculation-sunni-schools.md`
  summary: Decide whether Maliki should also refuse the family like Malikiyya but with a full brother (Shibh al-Malikiyya), which Story 2.1 calculates by the general grandfather rule.
  evidence: The spec's matrix refuses only the paternal-brother form and says anything unlisted matches Hanbali, but the author's understanding is that Malik rules on the full-brother form the same way, so a Maliki visitor could get a number their school disputes. This needs the qualified review.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-real-time-share-preview-from-supported-engine-cases.md`
  summary: Move the preview off database writes to an in-memory engine path before opening it widely.
  evidence: Each anonymous preview creates rows and rolls them back, which advances Postgres sequences and leaves dead rows for vacuum, and a request the browser aborted still runs to the end on the server. It costs about 100 queries for 6 heirs and 645 for 50.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-2-deterministic-proof-output-for-multi-school-results.md`
  summary: Add hadith, ijma and scholar citations to the proof, where the schools rest on them rather than on a verse.
  evidence: The spec allowed only 4:11, 4:12 and 4:176, so every rule without a verse (the grandfather with siblings, the mushtaraka, the akdariyya, awl and radd) names its school rule and no source text.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-2-deterministic-proof-output-for-multi-school-results.md`
  summary: Have a qualified reviewer check the proof's codes, the verse given to each relationship, and the Arabic and French labels.
  evidence: `calc/proof.py` and the three `django.po` files are unreviewed. In particular the verse is given by relationship (a grandfather, a grandchild and a grandmother get none), the paternal siblings are put under 4:176, and the labels state fiqh positions for each school.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-2-deterministic-proof-output-for-multi-school-results.md`
  summary: Say in the proof when a fixed share is split among several heirs of one type (e.g. two wives each with fraction 1/8 and share 1/16), with a count or a 'shared' condition, so the gap between fraction and share is explained.
  evidence: Story 2.2 review found wives and grandmothers keep their single-heir condition while their share is the group's fraction divided among them; changing it alters the version-1 proof contract and every fixture, so it needs its own change.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-3-expanded-multi-school-coverage-beyond-standard-cases.md`
  summary: Have a qualified reviewer read the grandmother rules, labels and positions added by Story 2.3.
  evidence: Unreviewed: the matrix of grandmother positions (father blocks his mother under Hanafi, Maliki and Shafi'i, not under Hanbali; the mother blocks both; unblocked grandmothers share one sixth), the school-rule codes `father_blocks_his_mother` and `grandmother_inherits_with_her_son` and their three-language labels, the new relationship labels (paternal and maternal grandmother, in Arabic and French) and the new engine and kinship messages in the three `django.po` files. The father rule is tagged on both grandmothers of the family, which a reviewer should confirm.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-maliki-shafii-later-radd.md`
  summary: Have a qualified reviewer and native Arabic and French speakers check the `radd_later_scholars` label ("Later Maliki and Shafi'i scholars: ...", "المتأخرون من المالكية والشافعية ...", "Les savants malikites et chaféites tardifs ...") and whether the plain `radd` label should also say that a spouse takes no radd.
  evidence: The label states a fiqh position for two schools and was written without review; review of this change flagged the French "tardifs" as awkward and the plain radd label as silent on the spouse.

## Interview & web UI

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-announce-edit-sheet-relationship-errors.md`
  summary: Check with real screen readers (NVDA, JAWS, VoiceOver, TalkBack) that the tree edit sheet's relationship alert is spoken on a refused or rejected pick, and again on an identical retry.
  evidence: The alert (`role="alert"` on `#heir-relationship-error`, inner span re-keyed per refusal) is tested in jsdom only; whether each screen reader speaks a replaced span with identical text is unverified.

- source_spec: none
  summary: Have a native Arabic and French speaker review the new "Cancel" label added to calc/templates/calc/calculation_confirm_delete.html — AR msgstr is empty.
  evidence: Added as msgid "Cancel" with msgstr "" in locale/ar and locale/fr as part of the case-delete confirmation story; EN is self-translating.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-drf-foundation.md`
  summary: Add shadcn/ui, React Query, Zustand and drf-spectacular with the first story that uses each.
  evidence: The foundation has one page and one read-only endpoint, so none of them has a user yet.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-3-deceased-info-add-heirs-via-guided-interview-form.md`
  summary: Extend the heir relationship list with the remaining maternal and paternal grandparent lines, lower generations, and the relatives Jafari and Hanafi distant-kindred rules need.
  evidence: `api/anonymous_case.py` lists 23 relationship IDs, including paternal and maternal grandmothers; `grandfather` represents the paternal grandfather. Missing are the maternal grandfather, more remote grandparent lines and lower generations, and the additional relatives needed by Jafari and Hanafi distant-kindred rules.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-family-tree-visualization-basic-render-updates.md`
  summary: Add node selection with arrow-key navigation, and pan or pinch zoom, to the family tree.
  evidence: Cut from Story 1.4, which draws a static tree inside a focusable scroll area with `role="img"`; the UX spec expects selectable nodes, and the list remains the way to edit and remove heirs.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-family-tree-visualization-basic-render-updates.md`
  summary: Build the full-viewport tree layout with the floating question card on desktop and the bottom sheet on tablet and mobile.
  evidence: Cut from Story 1.4, which keeps the tree, form and list stacked on the heir screen; the UX spec and epic context describe the immersive view.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-family-tree-visualization-basic-render-updates.md`
  summary: Add repeatable browser tests for the tree's rendering, reveal scrolling, RTL mirroring and keyboard path.
  evidence: The repo has no browser test tool, so these were checked once with a throwaway headless Edge script that is not in the repo, and a regression would pass lint, typecheck, unit tests and build. Addressed by Story 9.11: Playwright now covers the tree's geometry, reflow, RTL mirroring and reduced motion in en and ar.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-family-tree-visualization-basic-render-updates.md`
  summary: Decide how to keep the deceased visible once the tree outgrows its 45% viewport cap.
  evidence: In a headless browser, a six-heir family already overflowed the cap at 375px and 1280px, and revealing a new node on the last line scrolled the deceased out of view.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-real-time-share-preview-from-supported-engine-cases.md`
  summary: Show each heir's share on its tree node, with the fiqh citation and proof, in Story 2.2.
  evidence: Story 1.5 shows shares in a list under the form only, and the spec rules out shares on tree nodes, citations and proof.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-real-time-share-preview-from-supported-engine-cases.md`
  summary: Add browser tests (Playwright with axe) for the heir screen with the share preview: add, edit, remove, change school, a refused case, a failed request, RTL at 320px, dark mode, forced colors and a keyboard-only run.
  evidence: The suite has no browser runner yet. The staleness and display rules are covered by pure tests against the shared fixtures, and the component's effects, focus behavior and layout were not run in a browser. Addressed by Story 9.11 for RTL at 320px with text spacing and dark mode (axe and geometry); forced colors stay unproven.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-real-time-share-preview-from-supported-engine-cases.md`
  summary: Have a native reviewer check the preview's refusal sentences, especially the Malikiyya sentence, which in Arabic reads like a repeat of the school's name.
  evidence: All Arabic and French preview text is unreviewed, and these sentences explain to visitors why no number is given.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-6-fiqh-aware-validation-hajb-blocking-heirs.md`
  summary: Add browser tests (Playwright with axe) for the add form's labels on blocked relatives, the hint, the second-father and spouse errors, a changed gender with a saved spouse, Arabic at 320px, and a keyboard-only run.
  evidence: The labels, hint and error display were covered by pure tests and a built export only; no browser runner exists yet. Addressed by Story 9.11 for Arabic at 320px (reflow and axe with text spacing); the other clauses are covered by the earlier Interview specs.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-6-fiqh-aware-validation-hajb-blocking-heirs.md`
  summary: Have a native Arabic and French speaker and a fiqh reviewer check the new text: the kinship messages, the "does not inherit with the family so far" label and the hint under the relationship list.
  evidence: All new Arabic and French text is unreviewed, and the label states a fiqh result (hajb) to the visitor.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-4-full-recursive-manasikhat-calculation.md`
  summary: Have qualified reviewers check the manasikhat matrix and the Arabic and French refusal text.
  evidence: Automated tests cover the matrix; qualified fiqh and native-language review remains outstanding.

## Product scope / future epics

- source_spec: none
  summary: Results lifecycle covering draft or certified reporting, save or share flows, and privacy controls.
  evidence: Split from the broader Mawareeth V3 intent because reporting and privacy features can be reviewed and shipped independently of infrastructure migration.

- source_spec: none
  summary: Lawyer operations covering onboarding, approval, pricing, sponsorship, marketplace purchase, and certification audit.
  evidence: Split from the broader Mawareeth V3 intent because the marketplace and certification workflow form a separate commercial and operational slice.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-2-deterministic-proof-output-for-multi-school-results.md`
  summary: Show the proof on the results and preview screens (Epic 3).
  evidence: The preview API now returns `proof` with labels in the request language, but nothing in the web app displays it.


- source_spec: none
  summary: Move the anonymous interview case out of the database-backed Django session into browser storage, so no case data reaches the server's database before an explicit save.
  evidence: Raised by the project owner on 2026-11-10 while planning Story 1.7; the session storage of Stories 1.1-1.6 is kept for 1.7.

- source_spec: `_bmad-output/implementation-artifacts/spec-1-7-successive-deaths-manasikhat-in-the-interview.md`
  summary: Story 1.7b, the web interview for successive deaths: strict parsing of `deaths`, the new writes and `proof: null`; the active layer, the mark/unmark and order-of-death question, and the "someone already in this case" link choice in the flow; a breadcrumb of deaths, the tree drawing one layer at a time with its deceased labelled by death order, the list actions "also died" / "open their heirs" / "did not die", people named by their earliest row in the preview; all text in ar/en/fr; and the TypeScript side of the layered preview fixtures.
  evidence: Split from Story 1.7 on 2026-11-10 to keep the spec within size; 1.7a delivers the session layers, writes, preview and contracts that this builds on.

- source_spec: none
  summary: Story 3.1b, the layered (successive-death) proof on the results page: carry the engine's v2 layered proof through the preview API with session ids and labels, add it to the contract, fixtures and the web parser, and show each layer's explanation on the results page.
  evidence: Split from Story 3.1 on 2026-11-10 at the project owner's choice; 3.1 delivers the results page with the single-death proof, kirat and citations and states that layered explanations are not available yet.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1b-scholars-inheritance-table.md`
  summary: Story 3.1c, successive deaths in the scholars' table: carry the engine's v2 layered proof through the preview API (session ids, labels, no engine pks; layer `heir` from the session death by order) with contract, fixtures and strict parser, and show the classic side-by-side manasikhat table (each later death's problem beside the earlier ones with the deceased's shares, the multiplier and the running jami'a, checked on the server against the engine's final fractions) on the results page and the interview preview, with each layer's explanation as row side notes.
  evidence: Split from Story 3.1b on 2026-11-10 at the project owner's choice; 3.1b delivers the scholars' table for single-death cases, which 3.1c extends.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2-save-draft-report-to-registered-account.md`
  summary: FR-19 anonymization is not implemented; names and estate are stored as entered.
  evidence: SavedCase stores the explicit input snapshot. Anonymization remains deferred by Story 4.2.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-4-share-report-with-registered-users-or-email-invitees.md`
  summary: Request native review of the new Arabic, English and French invitation UI and email text.
  evidence: Review invitation, sign-in and expiry wording, including Arabic RTL readability.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-5-whatsapp-share-for-registered-users.md`
  summary: Request native review of the new Arabic, English and French WhatsApp share strings.
  evidence: Review the WhatsApp button, ready status, "Open WhatsApp" label and unavailable-fallback wording, including Arabic RTL readability.

- source_spec: `_bmad-output/implementation-artifacts/spec-legacy-calculations-in-saved-cases.md`
  summary: Done 2026-11-18 21:06 UTC: the production purge deleted the 1,145 empty legacy drafts `api.0004` did not convert (`deleted=1145`); kept as the Story 8.12 record.
  evidence: Release 02d3627 ran the import on 2026-11-13: converted=2053, reported=1146, ownerless=0, owners affected 965 (841 no deceased, 304 no heirs, and calculation 2402 of owner 1829 with more than one deceased). The production dry run of 2026-11-18 found `no_deceased=841 no_heirs=304 total=1145`, matching the report; `purge_empty_legacy_drafts --expect 1145` (Story 8.12) deletes them. Calculation 2402 is not empty (a mother and three daughters) and the command never selects it. Its extra, unlinked deceased row 11034 was deleted on 2026-11-19 by owner decision, keeping 11033, which the family is attached to; the row is kept root-only in `deploy/runtime/backup/calc-2402-deceased-11034-20261119.txt`, and 2402 now converts. On 2026-11-19 it was converted, like the `api.0004` import does, into Saved case 2055 for owner 1829 (schema 1, default name); the legacy row stays, as for every converted calculation. The purge ran per `deploy/README.md`, "Legacy draft purge": a fresh restic backup (`result=ok`, 21:04 UTC), the cross-tree check (1,145 roots, no later-death layers, 304 people, 2 marriages, zero references from outside), then `--expect 1145` (`deleted=1145`). A dry rerun finds `total=0`; 2,054 root calculations remain (the 2,053 converted plus 2402), and Saved cases were not touched. The full import report is in the host's root-only `deploy/runtime/logs/migrate-20261113T224032Z-3125246.log`.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-add-heir-picker.md`
  summary: Request native review of the two new add-heir picker strings in Arabic, English and French: "More relatives" (button) and "Other relationship" (select label).
  evidence: ar "أقارب آخرون" / "صلة قرابة أخرى"; en "More relatives" / "Other relationship"; fr "Autres proches" / "Autre lien de parenté". Check wording and the Arabic RTL layout of the picker.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-retire-the-remaining-legacy-django-pages.md`
  summary: Remove the `django-crispy-forms`, `crispy-bootstrap4` and `django-icons` dependencies from `pyproject.toml` and `uv.lock`.
  evidence: Story 13.8 removed their apps and settings and deleted every template that loaded them, but kept `pyproject.toml` and `uv.lock` unchanged by spec. Nothing imports them now.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-auth-pages.md`
  summary: Harden auth abuse controls beyond the per-IP `auth` quota: per-account login attempt limits (and current-password attempts on `auth/password-change/`), a per-recipient password-reset email cooldown, and sending reset email off the request path so response timing cannot reveal whether an account exists.
  evidence: Review of the Next.js auth pages found that distributed clients can still target one account or one inbox, and the reset response time differs for existing accounts. The old Django views had the same exposure and no throttle at all.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-password-change-page.md`
  summary: Request native Arabic, English and French review of the new password-change strings (`auth.change`, `auth.old_password`, `auth.noPassword` in `web/src/i18n/messages.ts`).
  evidence: Review the change-password title, current-password label and social-only account explanation, including Arabic RTL readability.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-site-root-landing-seo.md`
  summary: Request native Arabic, English and French review, and fiqh review for the Arabic and French fiqh terms, of all new landing, about and FAQ text (`landing`, `about`, `faq`, `footer` and the metadata descriptions in `web/src/i18n/messages.ts`).
  evidence: The text was drafted by the model, not translated from reviewed sources. It states only what the product does today (four Sunni schools, successive deaths, proof with citations, draft PDF, save and share) and that results are not a fatwa. The English first about paragraph fixes the grammar of the old "is was first launched" sentence; the Arabic and French about history paragraphs are the existing `.po` translations of the old wording. Revised 2026-11-13 (model-drafted, in `web/src/i18n/public-pages.ts`): the "Compare the schools" step, the schools coverage card, the FAQ answer on schools and the about limits now describe "one result when the four agree, a choice when they differ", and no longer say that the Jafari school is unsupported. Revised again 2026-11-14: the about history's "Mawareeth 2.0 is the latest release" line is replaced by a model-drafted sentence on what Mawareeth does today, and the "What Mawareeth does today" list was redrafted.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-site-root-landing-seo.md`
  summary: Review the ported terms and privacy text (`terms` and `privacy` in `web/src/i18n/messages.ts`) and the drafted `metaDescription` for each, in all three languages.
  evidence: No `.po` msgstr for these pages was empty, so ar and fr are the existing translations copied verbatim. English is the msgid verbatim, including its typos (for example "webste"). Only the two short meta descriptions are new drafts.

- source_spec: `_bmad-output/implementation-artifacts/spec-nextjs-site-root-landing-seo.md`
  summary: Update the terms and privacy text for accounts, sharing and email delivery.
  evidence: The ported wording predates registration, saved cases, share links, email invitations and WhatsApp sharing, and still describes advertising partners; the owner kept the meaning unchanged for this move.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-stale-chunk-fallback.md`
  summary: Native Arabic and French review of the new `pageError` text (`title`, `body`, `reload`, `interview`) in `web/src/i18n/messages.ts`, shown by the error fallback when a page or script chunk fails to load.
  evidence: The Arabic and French wording was drafted without native review; the English is the source text ("This page did not load correctly", "Reload the page to continue. Your saved answers are kept.", "Reload page", "Back to the interview").

- source_spec: `_bmad-output/implementation-artifacts/spec-school-only-when-it-matters.md`
  summary: Request native Arabic, English and French review, and fiqh review for the Arabic and French wording, of the new school-of-law text: `schoolsAgree`, `schoolsDiffer`, `schoolsDifferBecause`, `chooseSchool` (interview) and `saveNeedsSchool` (results) in `web/src/i18n/messages.ts`, and the new msgid "Same result in all four Sunni schools" in `locale/{ar,fr,en}/LC_MESSAGES/django.po` (draft PDF School line).
  evidence: The strings were given by the owner in the spec, not drafted from reviewed sources. The Arabic reads "النتيجة نفسها في المذاهب السنية الأربعة" (with "السنية", matching en and fr; the spec text omitted it). Check "the same result in the four Sunni schools" is stated precisely enough in fiqh terms, and the compiled `.mo` files were regenerated with polib because `msgfmt` is not installed on the development host.

- source_spec: `_bmad-output/implementation-artifacts/spec-school-only-when-it-matters.md`
  summary: A case with no school costs four engine runs per preview request (and per save, shared view and draft PDF of such a case), because the preview compares the four Sunni schools. This extends the "move the preview off database writes" item above.
  evidence: Each run builds and rolls back its own rows inside a transaction. A school-set case still costs one run. Moving the engine to an in-memory path, or caching the comparison by the case's basis, would remove the multiplier.

## Terms and Locale settings (Story 8.5)

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: Native review of the new `basis.*` terms (all three Locales, `review: pending`).
  evidence: Drafted new, no earlier text existed. en: compare "Compare the four Sunni schools", school "One school", country "Country law"; ar: compare "مقارنة المذاهب السنية الأربعة", school "مذهب واحد", country "قانون البلد"; fr: compare "Comparer les quatre écoles sunnites", school "Une seule école", country "Droit du pays".

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: Native review of the two empty `Cancel` msgstrs that were filled in `locale/{ar,fr}/LC_MESSAGES/django.po`.
  evidence: ar "إلغاء", fr "Annuler" (en was already "Cancel").

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: Native and fiqh review of every server or PDF string that converged onto the web wording in `i18n/terms/<locale>.json` (all `review: pending`). Before is the old gettext text, after is the catalog text. Relationship names and the other school names already matched.
  evidence: ar `refusal.school_not_supported`: "هذا المذهب غير مدعوم حتى الآن" -> "المذهب الجعفري غير مدعوم بعد، فلا تُعرض أنصبة." | ar `refusal.malikiyya_disputed`: "مسألة المالكية مختلف فيها داخل المذهب المالكي، لذلك لا تُعطى نتيجة" -> "اختلف علماء المذهب المالكي في هذه الحالة (المالكية)، فلا تُعرض أنصبة." | ar `refusal.manasikhat_unsupported`: "حالة المناسخات هذه غير مدعومة" -> "معاينة الوفيات المتعاقبة غير مدعومة لهذه الحالة. يرجى مراجعة البيانات وطلب مراجعة من مختص في المواريث." | en `refusal.school_not_supported`: "This school of law is not supported yet" -> "The Jafari school is not supported yet, so no shares are shown." | en `refusal.malikiyya_disputed`: "The Malikiyya case is disputed within the Maliki school, so no result is given" -> "Scholars of the Maliki school disagree about this family (the Malikiyya case), so no shares are shown." | en `refusal.manasikhat_unsupported`: "This successive inheritance case is not supported" -> "A preview for successive deaths is not supported for this case. Check the details and seek a qualified inheritance review." | en `school.shafii`: "Shafii" -> "Shafi'i" | fr `refusal.school_not_supported`: "Cette école juridique n'est pas encore prise en charge" -> "L'école jafarite n'est pas encore prise en charge, aucune part n'est donc affichée." | fr `refusal.malikiyya_disputed`: "Le cas de la Malikiyya est controversé au sein de l'école malikite, donc aucun résultat n'est donné" -> "Les savants de l'école malikite divergent sur cette famille (le cas de la Malikiyya), aucune part n'est donc affichée." | fr `refusal.manasikhat_unsupported`: "Ce cas de successions successives n'est pas pris en charge" -> "L'aperçu des décès successifs n'est pas pris en charge pour ce cas. Vérifiez les informations et demandez un examen par une personne qualifiée en successions." | fr `school.maliki`: "Malékite" -> "Malikite" | fr `school.jafari`: "Jafarite" -> "Jaafarite".

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: Fiqh copy still outside the catalog, left for Stories 8.6/8.7 and Epic 12: general UI copy in `messages.ts`, the legacy calc template heir-class msgids (`Mother`, `GrandFather`, ...), report `COMBINATION_RELATIONS`, and the results/table fiqh copy in `messages.ts` and `.po`.
  evidence: These are not code-keyed in `engine/contracts/codes.py`, so the catalog has no key for them yet. `SAME_IN_ALL_SCHOOLS` stays a gettext msgid.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: The Locale `review` state for ar, en and fr in `i18n/locales.json` stays `pending` until Epic 12/18 decides how a Locale becomes reviewed.
  evidence: Nothing in this story marks any Locale or term reviewed. `numbering_system` is `latn` for all three, matching today's Latin digits in the PDF.
  resolution: Resolved 2026-12-20 by owner decision (Epic 18, Story 18.1 planning): ar, en and fr are `reviewed` in `i18n/locales.json`, so the FR-29 Locale Beta label applies only to new Locales. Term-level `review` in `i18n/terms/*.json` is unchanged.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-5-keep-terms-and-locale-settings-consistent-across-consumers.md`
  summary: Confirm the PDF glyph check (`python -m i18n.glyphs`) passes on CI with `fonts-noto-core`.
  evidence: The development host has no Noto fonts, so the check was only run locally to the "family not installed" failure (exit 1) and by unit tests with fake cmaps.

## One presented answer (Story 8.6)

- source_spec: `_bmad-output/implementation-artifacts/spec-8-6-produce-one-presented-answer-for-every-renderer.md`
  summary: Native and fiqh review of the two new catalog keys (all three Locales, `review: pending`). Copied byte for byte from `messages.ts`; nothing was reworded.
  evidence: `notice.disclaimer` = `footer.note` (en "Mawareeth is a calculation aid, not a fatwa or legal advice."; ar "مواريث أداة مساعدة على الحساب وليست فتوى ولا استشارة قانونية."; fr "Mawareeth est une aide au calcul, pas une fatwa ni un conseil juridique."). `comparison.same_in_all_schools` = the `schoolsAgree` key (en "Same result in all four Sunni schools"; ar "النتيجة نفسها في المذاهب السنية الأربعة"; fr "Même résultat dans les quatre écoles sunnites").

- source_spec: `_bmad-output/implementation-artifacts/spec-8-6-produce-one-presented-answer-for-every-renderer.md`
  summary: The new `default_currency` field of the Locale registry (`i18n/locales.json`, required by the validator) needs an owner re-check when a Locale is added.
  evidence: ar SAR, en USD, fr EUR (owner decision 2026-11-16). `presentation.default_currency(locale, preset=None)` returns the preset's currency when a preset is given; no caller passes one until the Country extension.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-6-produce-one-presented-answer-for-every-renderer.md`
  summary: Notice slots with no copy yet: `country_notice`, `citation`, `civil_law`, `obligatory_bequest_prompt` (FR-14) and `locale_beta`. They are selected by `presentation.select_notices` but disabled in `ENABLED_NOTICES`, which holds only `disclaimer`.
  evidence: Copy and enabling belong to Epics 9-12. The predicates are tested with an `enabled` override so they are ready.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-6-produce-one-presented-answer-for-every-renderer.md`
  summary: Display changes the consumers will show once they render PresentedResult strings (AD-19). The full labelled table is `presentation/tests/fixtures/display-changes.json`.
  evidence: Amounts gain a currency in Babel's form (en "$125.00", fr "125,00 €", ar "‏125.00 ر.س.‏" with CLDR's own right-to-left marks around it) where preview showed a bare "125.00". fr percent gains the CLDR no-break space ("12,5 %", was "12.5%" in the PDF). Percent and kirat keep the PDF's half-up rounding. The Arabic amount text contains U+200F from CLDR itself; presentation injects no control characters. A family with no heirs yet raises `PresentationError("no_heirs")`: the legacy preview is "not ready" there. A person is `blocked` only with a zero final share (`presentation/compare.py` `answers`), as the legacy layered preview flagged it, so someone blocked in the first estate who inherits from a later death is not shown as blocked.

## Existing consumers switched after full parity (Story 8.7)

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: Native and fiqh review of the seven new column catalog keys (all three Locales, `review: pending`). Copied byte for byte from the existing `.po` msgstr of the legacy table captions; nothing was reworded.
  evidence: `table.column.base` = "Shares", `awl` = "Excess", `radd` = "Shortage", `remainder` = "Remainder", `radd_calc` = "Shortage calc", `radd_union` = "Calc Union", `correction` = "Correction" (ar "السهام", "العول", "الرد", "الباقي تعصيبًا", "مسالة الرد", "الجامعة", "التصحيح"; fr "Parts", "Excès", "Pénurie", "Reste", "Pénurie calc", "Calc Union", "Correction"). The legacy gettext captions in `api/preview._column_labels` stay for the legacy `table` field until it is removed.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: The legacy Django results pages (`ResultsView`, `NewResultsView`) now look the way PresentedResult draws them: one table of presented rows (name, quote, percentage, relationship with its Arabic original, amount), an unallocated row and the scholars' table, instead of the per-class ORM column layout with its rowspan and JS cell merging. Product and visual review needed; Epic 12 decides whether the pages are retired.
  evidence: `calc/templates/calc/_presented_result.html` is shared by both pages. Later deaths are still refused on these pages (the existing `manasikhat_unsupported` page). The pages render `percentage` and `blocked` with the existing msgids; `Unallocated remainder` is reused for the unallocated row.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: Still awaiting removal: the legacy preview fields (`shares`, `unallocated`, `proof`, `table`, `schools`, `rules` beside `presented`; next release, once no cached bundle needs them). `Calculation.legacy_compute`, `calc.manasikhat` and `calc/legacy_preview_reference.py` were removed on 2026-12-26. The ORM derived columns go with migration `calc.0029`, a contract migration: deploy it with `release.sh deploy --allow-contract`, after a release without the old calculation is serving.
  evidence: `api/test_preview_corpus.py` holds the preview, legacy fields included, to the engine, and `engine/tests/frozen_answers.json` keeps the removed calculation's answers.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: Amounts now carry a currency symbol everywhere they are rendered from `presented` (the legacy session estate is SAR explicit): en "SAR1,000.00", ar "‏1,000.00 ر.س.‏". The PDF, the web and the legacy pages show it; the legacy preview `amount` field is unchanged ("1000.00").
  evidence: Owner decision 2026-11-16 for phase-1 bare decimals. The PDF "Estate" line and the web `formatEstate` still echo the typed estate.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: `formatEstate` in `web/src/interview/answers.ts` formats the visitor's typed estate (an input, not a result) with `Intl` and is left as it is.
  evidence: The acceptance grep for `Intl.NumberFormat` is over the result renderers; `answers.ts` is the only remaining use.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: Small display differences of the switch for review: the web shows the unallocated share with its amount only (the percent beside it is not in PresentedResult); the "Death n" caption, the table's `span`, `group_span` and `order` stay plain integers (structural, not formatted leaves); the PDF's new Rounding line uses the untranslated msgid `Rounding` in ar and fr until a translator adds it (no gettext tools on the development host); a blocked heir's empty scholars'-table cell is empty in the PDF, where it printed "None".
  evidence: v3 formats every numeric leaf of the table (`{value, text, dir}`) except those structural counts. The web proof panels take a fixed share's fraction from the table's own prescribed text. The step values on the Full results page are the table's column totals (`radd` reads the union column when there is one).

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: A preview or results response from this release carries `presented` (v3). A web bundle from the release before parses the body without it; a bundle from this release treats an answer without a valid `presented` as a failed preview. `invalid_family` was added to `UnsupportedCase.message` so a core refusal of an impossible family has a sentence on the legacy pages.
  evidence: The additive field is why the legacy fields stay for one release. A spouse of the deceased's own sex alone is still refused by the preview's consumer guard (the Family holds no gender for its root), through `presentation.refused_outcome`.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: Two new gettext msgids have no ar or fr translation yet and show in English there. One is "The case is busy. Try again.", the retryable 503 body of a legacy write whose case lock wait passes 500 ms. The other is "Rounding", the PDF rounding line. Both need native translation and review.
  evidence: Neither msgid is in `locale/{ar,fr}/LC_MESSAGES/django.po`. The other captions the legacy pages use already have translations: Name, Quote, Percentage, Relation, Amount, Unallocated remainder and blocked.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-7-switch-existing-calculation-consumers-only-after-full-parity.md`
  summary: The copied column captions need a terminology review before they leave `pending`.
  evidence: The ar `table.column.radd_calc` "مسالة الرد" is missing its hamza ("مسألة"). en "Excess"/"Shortage" for awl/radd are not the usual fiqh terms. fr "Pénurie" for radd and the English "Calc Union" / "Shortage calc" in fr need a translator. These are the legacy `.po` texts, copied unchanged per the no-rewording rule.

## Story 8.8 follow-ups

- The 8.10 writer switch must append its release image to `api/fixtures/snapshots/matrix.json`.
- The schema 2 encoder raises above 2^53 minor units.
- Alias row ids are regenerated when reading schema 2; person ids remain stable.
- Unreadable rows are hidden from My cases rather than shown with an error.
- The web displays typed snapshot errors as its generic failure.

## Story 8.9 follow-ups

- The new offline message (`offlineEditing`, ar and fr) needs native review.
- Removals and un-marking a death send `confirm_cascade: true` until the Epic 9 impact dialog exists.
- The currency, eligibility-answer, tree-drop and redeem commands plug into `api/case_commands.py` later.
- The limit stays 50 Heirs per layer (AD-26 says 50 Heirs).
- A web bundle opened across the deploy gets 400 `invalid_revision` on writes until it reloads.
- The case lock measurements are `mawareeth.case_lock` log records, not metrics yet.
- Resolved: a same-Case revision conflict now refreshes the Interview in place for the deceased form, the legacy heir form, mark and unmark death and the school choice (as it already did for the panel, bulk, tree adds, sheet edit/delete and Undo). The screen, the open form and the visitor's school pick stay, the live Case is adopted and the conflict alert shows. A conflict with a different case id still shows the existing-case screen.
- The edit sheet's unsent draft is still dropped on a same-Case conflict. It saves on blur, so keeping a stale value could resend it and overwrite the other tab's change. Keeping it needs an explicit-retry design.
- A live guest session created before this release has no `changed_at`, so its expiry runs from `started_at`. A guest who started more than 24 hours ago and is still editing at deploy time sees the Case expire once.
- The 503 `busy` response is shown as the generic failed notice. The web does not retry using `Retry-After`.

## Story 8.10

- Resolved 2026-11-22: production writes schema 2. After the Epic 8 + 9 release (`05ecadd`, PRs #110 and #111) deployed, `SNAPSHOT_WRITE_VERSION=2` was added to `/etc/mawareeth/runtime.env` and rotated with `release.sh deploy --rotate-config` (the rollback-reads check passed; app-blue serves and reports `snapshot_writes: 2`). A fresh restic backup ran (`20261122T165832Z`), then `backfill_saved_cases` (dry run first) converted 2,055 rows and named 2,054, with 0 malformed; every row decodes as schema 2. Images older than 8.8 (such as `02d3627`) can no longer serve: they read only schema 1. On the host, `runtime.sh prepare` and `release.sh deploy` both need `MAWAREETH_RELEASE_MANIFEST=/etc/mawareeth/release-manifest.json`.
- The new name msgids need native review.
- Backfill names use the site default Locale, not each user's.
- Legacy `Calculation.name` is not carried into names.
- Alias row ids are regenerated in v2.
- Save-conflict UX belongs to Epic 9.

## Story 8.11

- Foundation counts are log-based; Prometheus export and alert rules remain deferred.
- Network/render constants stand in for Story 9.12's real-device measurements.
- Production capacity evidence comes from the first deploy log.
- A production-backup restore rehearsal remains an operator step.

## Epic 8 retrospective follow-ups

Items the Epic 8 stories deferred only in their own spec, collected by `_bmad-output/implementation-artifacts/epic-8-retro-2026-11-18.md` (findings F13, F16, F17).

- source_spec: `_bmad-output/implementation-artifacts/spec-8-2-reproduce-existing-single-estate-school-answers-in-memory.md`
  summary: The engine cannot refuse a spouse of the deceased's own sex (a husband alone for a male deceased), because Family v1 has no gender for the root.
  evidence: `engine/core.py` `is_impossible` is gender-free; `calc/test_engine_parity.py` pins that the engine calculates these. Production is protected by the preview's consumer guard (`presentation.refused_outcome`), not by the core. Settle with a Family version carrying the root's gender.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-engine-refuses-uncomputed-family-content.md`
  summary: The bequest, gift and eligibility stories must replace the `invalid_family` refusal of a Family carrying gifts, bequests or answers with real computation, or with a dedicated refusal reason with reviewed text and a Result/Comparison/PresentedResult version bump, before any producer emits these fields.
  evidence: `engine/core.py` `evaluate` now refuses them as `invalid_family`, whose text tells the user the family is impossible. No producer reaches it today (adapters send empty lists; snapshots reject the fields as `unsupported_content`).

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-engine-refuses-gender-contradicting-relationship.md`
  summary: Count production legacy successive-death Calculations where a heir row's stored `sex` contradicts its class and that heir later dies with a spouse heir, since their result changed when the legacy adapter began taking gender from the class.
  evidence: The engine now refuses any gender-contradicting person (`invalid_family`) and `calc/adapters.py` takes legacy heir gender from the row class. A stored female `Son` linked to a female `Deceased` with a `Husband` heir used to calculate and is now refused; with a `Wife` heir it used to be refused and now calculates. Run a read-only production query joining `Heir` (class vs `sex`) to `Deceased.heir` and the later layer's spouse rows; none is expected.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-4-give-every-family-action-one-engine-decision.md`
  summary: Blocked labels and the answer disagree when the full sisters' cap exhausts the paternal siblings' pool beside a grandfather. The add-relative label says "not blocked" while the share is zero.
  evidence: `engine/kinship.py` keeps the wave-1 label; `engine/single.py` gives the paternal sibling `excluded_by_full_siblings` and share 0. `engine/tests/test_queries.py` `test_solver_consistency` pins the exception. Needs a fiqh/UX decision on labelling that case.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-6-produce-one-presented-answer-for-every-renderer.md`
  summary: A persisted currency that is not explicit is re-defaulted from the viewer's Locale at presentation time, so two viewers can see different currencies for one Case.
  evidence: `presentation/present.py` uses `default_currency(fmt.locale)` unless `currency.explicit`. Unreachable today (phase-1 estates convert to SAR explicit); settle before the currency picker writes non-explicit currencies.

- source_spec: none
  summary: Country writes must wait until every rollback-eligible image reads schema 2.
  evidence: Declared in `epic-8-context.md` (Cross-Story Dependencies) and carried by no story. Today Country Basis resolution is unavailable and `api/snapshots.py` rejects Country bases, so nothing writes them yet. The Country epic must check this before enabling writes. Status 2026-11-22: production writes and reads schema 2 and every rollback-eligible image reads it, so the prerequisite holds while no image older than 8.8 is redeployed.

- source_spec: `_bmad-output/implementation-artifacts/spec-8-12-purge-the-empty-legacy-drafts-the-import-could-not-convert.md`
  summary: Before the production purge, check that no row outside the purged trees references a heir inside them through `Heir.same_person` or `Deceased.heir`; both cascade on delete.
  evidence: Legacy views only link heirs within one calculation tree, so none is expected. Run a read-only query on production that counts such cross-root references; if any exist, resolve them before `purge_empty_legacy_drafts` runs.

- source_spec: `_bmad-output/implementation-artifacts/spec-9-2-render-the-family-as-lineage-cards-on-a-navigable-canvas.md`
  summary: Story 9.2 added or changed Interview tree and Heirs-list copy in ar, en and fr; every string needs native review before release.
  evidence: |-
    Keys in `web/src/i18n/messages.ts` (interview), en / ar / fr:
    - `treeDeceased`: "The deceased" / "المتوفى" / "La personne décédée" (one label for any gender is the owner decision; the female Arabic form is still open per EXPERIENCE.md).
    - `treeDiedBefore` male/female: "Died before" / "توفي قبله", "توفيت قبله" / "Décédé avant", "Décédée avant".
    - `treeDiedLater` male/female: "Died later · own estate" / "توفي لاحقاً · تركة مستقلة", "توفيت لاحقاً · تركة مستقلة" / "Décédé plus tard · succession propre", "Décédée plus tard · succession propre".
    - `treeNoShare`: "No share in this case" / "لا نصيب في هذه الحالة" / "Aucune part dans ce cas".
    - `treeAddParent`: "+ Add parent" / "+ إضافة أحد الوالدين" / "+ Ajouter un parent".
    - `treeAddSpouse` (new draft, not in the mock): "+ Add spouse" / "+ إضافة الزوج أو الزوجة" / "+ Ajouter un conjoint".
    - `treeFit`: "Fit tree" / "ملاءمة الشجرة" / "Ajuster l'arbre".
    - `treeZoomIn` / `treeZoomOut`: "Zoom in" / "Zoom out", "تكبير" / "تصغير", "Zoom avant" / "Zoom arrière".
    - `treeZoomStatus`: "Zoom {percent}" / "التكبير {percent}" / "Zoom {percent}".
    - `treeHint`: "Drag to move around the tree. Use the buttons to zoom." / "اسحب للتنقل في الشجرة. استخدم الأزرار للتكبير والتصغير." / "Faites glisser pour parcourir l'arbre. Utilisez les boutons pour zoomer."
    - `heirsEmpty` (changed): "No heirs yet. Press a relationship to add one." / "لا يوجد ورثة بعد. اضغط على صلة قرابة لإضافة وارث." / "Aucun héritier pour l'instant. Appuyez sur une relation pour en ajouter un."

- source_spec: `_bmad-output/implementation-artifacts/spec-9-3-add-one-relative-with-one-press.md`
  summary: Story 9.3 added Add relatives panel copy in ar, en and fr; every string needs native review before release.
  evidence: |-
    Keys in `web/src/i18n/messages.ts` (interview), en / ar / fr ("More relatives" reuses `heirMoreRelatives`):
    - `addRelativesHeading`: "Add relatives" / "إضافة أقارب" / "Ajouter des proches".
    - `addGroupSpouse`: "Spouse" / "الزوجية" / "Conjoint".
    - `addGroupParents`: "Parents" / "الوالدان" / "Parents".
    - `addGroupChildren`: "Children" / "الأبناء" / "Enfants".
    - `addGroupSiblings`: "Siblings" / "الإخوة والأخوات" / "Frères et sœurs".
    - `addRelative`: "Add {relationship}" / "إضافة {relationship}" / "Ajouter {relationship}".
    - `conflictNotice`: "This case changed in another tab. The latest version is shown, and your last change was not saved." / "تغيّرت هذه الحالة في نافذة أخرى. تُعرض الآن أحدث نسخة، ولم يُحفظ تغييرك الأخير." / "Ce dossier a été modifié dans un autre onglet. La dernière version est affichée et votre dernière modification n'a pas été enregistrée."

## Story 9.4

Native review pending for the following Arabic, English and French interview strings in `web/src/i18n/messages.ts`.

- `editClose`, `statusLegend`, `statusAlive`, `statusDiedBefore`
- `removeImpactIntro`, `removeImpactEstate`
- `fieldErrors.status.invalid`, `fieldErrors.status.schema_unsupported`, `fieldErrors.status.first_estate_only`, `fieldErrors.status.status_locked`

## Story 9.5

Native review is pending for these interview strings in `web/src/i18n/messages.ts`.

| Key | English | Arabic | French |
| --- | --- | --- | --- |
| `stepperFewer` | One fewer {relationship} | إنقاص عدد {relationship} | Diminuer le nombre ({relationship}) |
| `stepperMore` | One more {relationship} | زيادة عدد {relationship} | Augmenter le nombre ({relationship}) |
| `stepperCount` | Number of {relationship} to add | عدد من سيُضاف ({relationship}) | Nombre à ajouter ({relationship}) |
| `heirsAdded` | {count} × {relationship} added. | تمت إضافة {count} × {relationship}. | {count} × {relationship} ajoutés. |

## Story 9.6

Native review is pending for these interview strings in `web/src/i18n/messages.ts`.

| Key | English | Arabic | French |
| --- | --- | --- | --- |
| `undoLastChange` | Undo last change | تراجع عن آخر تغيير | Annuler la dernière modification |
| `undoAction` | Undo | تراجع | Annuler |
| `undoDone` | Last change undone. | تم التراجع عن آخر تغيير. | Dernière modification annulée. |
| `undoFailed` | That change could not be undone. Try again. | تعذّر التراجع عن هذا التغيير. حاول مرة أخرى. | Impossible d’annuler cette modification. Réessayez. |

## Story 9.7

Native review is pending for these interview strings in `web/src/i18n/messages.ts`.

| Key | English | Arabic | French |
| --- | --- | --- | --- |
| `addRelativeHere` | Add relative here | أضف قريبًا هنا | Ajouter un proche ici |
| `addHereGroup` | Relatives to add to {person} | الأقارب الذين يمكن إضافتهم إلى {person} | Proches à ajouter à {person} |
| `addHereNone` | No relatives can be added here. | لا يمكن إضافة أقارب هنا. | Aucun proche ne peut être ajouté ici. |
| `dropHere` | Drop here | أفلت هنا | Déposer ici |
| `dropNotHere` | Not allowed | غير مسموح | Non autorisé |
| `notAllowedHere` | Not allowed here: {reason} | غير مسموح هنا: {reason} | Non autorisé ici : {reason} |
| `positionNotAllowed` | {relationship} cannot be added at this person. | لا يمكن إضافة {relationship} عند هذا الشخص. | Impossible d’ajouter {relationship} à cette personne. |
| `fieldErrors.anchor.not_allowed` | That relative can no longer be added there. | لم يعد من الممكن إضافة هذا القريب هناك. | Ce proche ne peut plus être ajouté à cet endroit. |
| `fieldErrors.anchor.schema_unsupported` | This case cannot record who a relative belongs to yet. | لا يمكن لهذه الحالة تسجيل من ينتمي إليه القريب بعد. | Ce dossier ne peut pas encore enregistrer à qui un proche est rattaché. |

## Story 9.8

Arabic and French copy for later-death estates awaits native review.

| Key | English | Arabic | French |
| --- | --- | --- | --- |
| `statusDiedLater` | Died after the deceased, before division | توفي بعد المتوفى وقبل القسمة | Décédé après le défunt, avant le partage |
| `laterDeathLimit` | A case can hold up to two later deaths. | يمكن أن تتضمن الحالة وفاتين لاحقتين على الأكثر. | Un dossier peut comporter au plus deux décès ultérieurs. |
| `openOwnEstate` | Open own estate: {heir} | افتح التركة المستقلة: {heir} | Ouvrir la succession propre : {heir} |
| `laterDeathAddedMale` | {heir} died later. Open own estate to add his heirs. | توفي {heir} لاحقًا. افتح تركته المستقلة لإضافة ورثته. | {heir} est décédé plus tard. Ouvrez sa succession propre pour ajouter ses héritiers. |
| `laterDeathAddedFemale` | {heir} died later. Open own estate to add her heirs. | توفيت {heir} لاحقًا. افتحي تركتها المستقلة لإضافة ورثتها. | {heir} est décédée plus tard. Ouvrez sa succession propre pour ajouter ses héritiers. |
| `estateLevel` | Estate level | مستوى التركة | Niveau de succession |
| `fieldErrors.empty.invalid` | That request could not be read. | تعذرت قراءة هذا الطلب. | Cette demande n'a pas pu être lue. |

## Story 9.9: manual screen-reader release evidence (pending)

Keyboard and axe coverage is automated (unit, Playwright lineage navigation in en and ar, axe in ar, en and fr). Screen-reader verification is not claimed and stays a manual release item. Still owed: Arabic NVDA/Chrome, VoiceOver/Safari iOS and TalkBack runs over the canonical outline (add, edit, delete with cascade, Undo, open and return to an estate) with normal, blocked, died-before and died-later people. Each finding records browser, reader and action.

## Story 9.10

Native review of the new Interview status copy in Arabic and French, and screen-reader checks of the coalesced status, stay pending for a person.

| Key | English | Arabic | French |
| --- | --- | --- | --- |
| `previewReadyCount` | Heirs: {count}. Shares ready. | عدد الورثة: {count}. الأنصبة جاهزة. | Héritiers : {count}. Parts prêtes. |
| `previewStillWorking` | Still working on the preview… | ما زال تحديث المعاينة جاريًا… | Mise à jour de l'aperçu toujours en cours… |

Screen-reader check still owed: that the one polite atomic status speaks once per change (an add, a zoom, a slow preview and its result) with NVDA/Chrome, VoiceOver/Safari iOS and TalkBack, in Arabic and English. Each finding records browser, reader and action.

## Story 9.11

Automated and proven in Playwright: column geometry at 320, 639, 640, 1023, 1024, 1279 and 1280px in en and ar, 320px reflow with WCAG 1.4.12 text spacing, the obstruction contract, 300ms motion-safe card transitions, reduced motion, RTL derived from the registry, and axe at 320px and with the side panel open in light and dark.

Still pending for a person:

- Real 400% browser zoom of the Interview at 1280px (the 320px CSS-width run is a stand-in, not the same engine path).
- Real-device NVDA/Chrome, VoiceOver/Safari iOS and TalkBack runs over the responsive layouts, including the edit panel in the inline-end column and the modal sheet. Each finding records browser, reader and action.
- Epic 11 will register the sticky summary under the key `summary` in `useObstruction`; until then only the in-flow toast registers.

- source_spec: `_bmad-output/implementation-artifacts/spec-9-13-link-a-later-estate-heir-from-the-edit-sheet-and-retire-the-old-add-form.md`
  summary: Remove the dormant add-form draft machinery in `web/src/interview/flow.ts` (`heirFormKey`, `resetHeirForm`, `restoreHeirForm`, parked heir drafts, `formEpoch`) now that the old "Add an heir" form is gone.
  evidence: Story 9.13 removed the form but kept this state, because edit-sheet close/restore runs through it (about 17 call sites) and roughly 2,650 lines of `flow.test.ts` exercise it; it now maintains drafts no UI can resume.
- source_spec: `_bmad-output/implementation-artifacts/spec-9-13-link-a-later-estate-heir-from-the-edit-sheet-and-retire-the-old-add-form.md`
  summary: An Interview tab opened before a deploy that adds a Case row field (e.g. 9.13's `link_candidates`) rejects the new rows in its strict parser and drops later-estate heirs until reload.
  evidence: The old bundle's strict `ROW_KEYS` (`web/src/api/case.ts`) refuses unknown row keys; every additive contract change has this skew. A build-version reload prompt, or a tolerant parse for unknown row keys, would settle it (medium, unverified in a live deploy).
- source_spec: `_bmad-output/implementation-artifacts/spec-11-2-give-the-interviews-space-to-family-entry-and-build-one-readable-share-preview-body.md`
  summary: DONE in story 11.3 (the fixme tests are re-enabled through the sheet; the failed-preview test became a no-bar status test, see below). Restore the preview e2e coverage in story 11.3, when `SharePreviewBody` renders in the summary sheet: the `test.fixme` tests (the schools-agree, differ and refusal tests, the older-revision test, the 9.10 slow, rename, failed, offline and reconnect tests in `interview.spec.ts`, the names/terms/fractions bidi test, and the pending-preview axe test in `accessibility.spec.ts`), plus the preview assertions removed with a `// 11.3:` comment from the offline-editing, four-daughters, died-later estate, empty-estate and link-a-later-heir tests.
  evidence: Story 11.2 removed the Share preview from the Interview page, so those tests had nothing to assert on. Waits now use `data-preview-state` and `data-preview-revision` on the Interview root.
- source_spec: `_bmad-output/implementation-artifacts/spec-11-2-give-the-interviews-space-to-family-entry-and-build-one-readable-share-preview-body.md`
  summary: DONE in story 11.3 (summary bar, sheet, School choice and Full results are back). Until 11.3 the Interview shows no shares, no School choice, no preview error or Retry and no Full results link.
  evidence: The preview lifecycle (`useSharePreview` via `SharePreviewController`) still runs and feeds blocked badges and the polite status, but `SharePreviewBody` is rendered nowhere. When the schools differ, the Interview announces it but offers no way to choose a School until 11.3 (`choiceFailed` in `start-case.tsx` is unused for the same reason).
- source_spec: `_bmad-output/implementation-artifacts/spec-11-3-open-the-full-preview-from-a-sticky-summary-bar-and-modal-sheet.md`
  summary: DONE after the Epic 11 retro (action item 2): the bar now also shows for a refusal (its text, Full results, and the reason in the sheet) and for a failure (its text and Retry in place of Full results), and stays through the next request. Was: a full refusal, or a first-load or online error with no shares to keep, has no visible summary bar, so the user sees no refusal text, no Retry and no Full results link there; it is status-only (the one polite status announces it). Review in 11.4/11.1.
  evidence: The UX rule hides the bar until the Share preview has shares (`available` or `choose`), so `refused` and an online `error` without kept rows show nothing visible. Retry is in the sheet whenever the sheet is open (an offline error with kept rows, or an online failure while it is open); only a first-load failure with the sheet closed has no bar and no Retry. The e2e test "a failed first preview keeps the family, says so once in the status and shows no bar" pins this.

## Story 9.12

The pending manual items are now one list, with runbooks and the blocking flag, in `_bmad-output/implementation-artifacts/epic-9-gate-evidence.md`:

- Real mid-range phone over 4G, p95 under one second with up to 50 Heirs (the 8.11 note that the network and render constants stand in for this run).
- Arabic NVDA/Chrome, VoiceOver/Safari iOS and TalkBack runs (the 9.9, 9.10 and 9.11 items above).
- Real 400% browser zoom at 1280px (the 9.11 item above).

Epic 9's gate and retrospective stay open until the owner records them.

- source_spec: `_bmad-output/implementation-artifacts/spec-9-12-prove-the-complete-family-entry-journey-meets-capacity-and-speed-gates.md`
  summary: RESOLVED in Story 9.15 (`spec-9-15-bring-two-later-death-interview-actions-under-the-one-second-budget.md`): the Undo (`restore`) request now uploads its snapshot gzipped+base64 (`snapshot_gz`), cutting that upload from about 14.5 KB to 4.4 KB, and the deploy runs `capacity_check --enforce-interview`. The whole-Case write responses were left unchanged (the redundant snapshot they carry is small once gzipped and feeds the client's Undo stack). The manual gate rows (real phone over 4G, Arabic screen readers, 400% zoom, native ar/fr review) remain pending in `epic-9-gate-evidence.md`.
  evidence: The modelled `two_later_deaths` `undo` p95 was 999.9, 1069 and 1080 ms over three runs, and `bulk_add` reached 1077 ms (budget 1000 ms). After 9.15 the modelled `undo` network time fell about 110 ms (682 to 572 ms) and clean `capacity_check --samples 20` runs put every Interview action under 1000 ms p95; the dev machine's thermal noise can still spike a run, so the enforced 3-run record is taken on the deploy host.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-0-warn-before-unsaved-changes-are-discarded.md`
  summary: Race Save and checked Open against an edit in one session and check the stored snapshot, the link revision and the surviving Case.
  evidence: Review of 10.0; the PostgreSQL session lock was read as covering both routes, but tests check the route hook and not the saved data. Story 10.5 (autosave) makes this race common.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-1-name-a-case-and-show-whether-saving-succeeded.md`
  summary: Story 10.1 part B, conflict recovery: "This case changed elsewhere" with exactly "Open latest version" and "Save as a new case" (explicit create, relink the working copy, no merge or overwrite).
  evidence: Split by the owner on 2026-11-26. Part A ships naming and a truthful status with a distinct conflict message; part B needs a new create operation and relinking under concurrency. Story 10.1 stays open until B ships; 10.5 (autosave) depends on it.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-1-name-a-case-and-show-whether-saving-succeeded.md`
  summary: Bind a resumed Save, Share or WhatsApp after sign-in to the case it started on; refuse it if the working case changed during sign-in.
  evidence: Review of 10.1; `?resume=` carries only the action (web/src/i18n/paths.ts), and results reloads whatever case the session holds. Behaviour predates 10.1.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-2-find-and-rename-named-cases-in-my-cases.md`
  summary: Native review needed for the new My cases strings in en, ar and fr (`cases.sortLabel`, `sortRecent`, `sortName`, `rename` with {name}, `renameSave`, `renameCancel`, `renameSaving`, `renameFailed`, `renameConflict`, `retry`, `loading`, `untitled`). Wording is draft; ar and fr are machine-written.
  evidence: Story 10.2 added them to web/src/i18n/messages.ts; the field text reuses the existing results.name* strings.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-3-open-saved-cases-directly-and-keep-guest-recovery-separate.md`
  summary: Native review needed for the new strings in en, ar and fr (`cases.newCase`, `cases.newCaseFailed`, `interview.expiredTitle`, `interview.expiredLifetime`, `interview.openFailed`, `interview.backToCases`, `cases.discardConfirmNew`). Wording is draft; ar and fr are machine-written.
  evidence: Story 10.3 added them to web/src/i18n/messages.ts. The New Case discard dialog reuses the existing `cases.discard*` strings except its confirm button, which uses `cases.discardConfirmNew`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-preserve-received-invitations-and-label-shared-cases-as-read-only.md`
  summary: Native review needed for the new `shared.readOnly` string in en, ar and fr (en "Read-only view of the owner's latest saved case. You cannot edit or rename it here."). Wording is draft; ar and fr are machine-written.
  evidence: Story 10.4 added it to web/src/i18n/messages.ts; it is the first line of the shared-case-banner on /shared/.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-5-save-an-opened-saved-case-automatically.md`
  summary: Native review needed for the new strings in en, ar and fr (`interview.autosaveNeedsHeirs`, `interview.autosaveUnavailable`, `nav.discardAndSignOut`). Wording is draft; ar and fr are machine-written.
  evidence: Story 10.5 added them to web/src/i18n/messages.ts. The Interview autosave line reuses the existing `results.saving/saved/saveError/saveRetry/saveConflict/saveNeedsSchool/conflict*` strings; the sign-out discard dialog reuses `cases.discardTitle/discardBody/discardNo` and confirms with `nav.discardAndSignOut`.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-show-school-agreement-and-ask-for-a-school-only-when-shares-differ.md`
  summary: Native review needed for the changed `interview.chooseSchool` question in en, ar and fr ("Which school of law do you follow?", "أي مذهب فقهي تتبع؟", "Quelle école juridique suivez-vous ?"). Wording is draft; ar and fr are machine-written.
  evidence: Story 11.1 changed the three strings in web/src/i18n/messages.ts from an instruction to a question; it is the legend of the School choice group on Share preview and Full results.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-keep-summary-controls-reachable-at-narrow-widths-and-high-zoom.md`
  summary: A real browser zoom (400% on a desktop) and real-device rotation were not run; Playwright used 320px and 320x200 viewports as stand-ins. The in-flow "Share preview" button sits at the end of the Interview flow in compact landscape; its position should be reviewed in the Epic 12 copy and UX review.
  evidence: Story 11.4 e2e (Story 11.4 block in web/e2e/interview.spec.ts) resizes the viewport; no new strings were added.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-5-preserve-the-results-table-and-make-result-actions-clear.md`
  summary: DONE after the Epic 11 retro (action item 1): `openPreview`/`openPreviewAnywhere` now wait for the sheet's open animation (`settleSheet` in web/e2e/family.ts), and the whole accessibility file passes; the axe check had measured the sheet mid-fade. Was: pre-existing, from Story 11.4. `web/e2e/accessibility.spec.ts:179` ("the 320px bar with text spacing, then the open sheet") fails in en, ar and fr light mode with `color-contrast (serious): .text-accent` whenever the whole accessibility file runs in chromium, and passes when run alone with `-g`. It is order- or load-dependent, and the contrast of a `.text-accent` element in the open Share preview sheet needs a look.
  evidence: On 2026-11-28 the baseline 0c31c948 (Story 11.5's diff reverse-applied, fresh build) failed the same 3 tests with 64 passed. With 11.5 applied the result was the same, and 12/12 passed in isolation. The 11.4 run recorded one failure of this test under load.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-6-explain-the-estate-input-and-identify-user-supplied-facts.md`
  summary: Native review needed for the changed `interview.estateHint` and the new catalog terms `notice.supplied_facts` and `notice.supplied_facts_no_amount` in en, ar and fr. Wording is draft; ar and fr are machine-written.
  evidence: Story 11.6 changed `estateHint` in web/src/i18n/messages.ts and added the two terms to i18n/terms/{en,ar,fr}.json (review "pending"). They show on the Interview estate field, on Full results and in the draft PDF.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-7-make-rounding-adjustments-visible-and-reconcile-displayed-totals.md`
  summary: Native review needed for the new `interview.previewRounding` message (web) and the `Rounding adjustment` msgstr (PDF) in en, ar and fr. Wording is draft; ar (فرق التقريب) and fr (Ajustement d'arrondi) are machine-written.
  evidence: Story 11.7 added `previewRounding` to web/src/i18n/messages.ts and the msgid `Rounding adjustment` to locale/{en,ar,fr}/LC_MESSAGES/django.po. They label the rounding line in the sheet, Full results and the draft PDF.

- source_spec: `_bmad-output/implementation-artifacts/epic-11-retro-2026-11-28.md`
  summary: Pre-existing, load-dependent. `web/e2e/interview.spec.ts` "the obstruction follows the bar plus the floating toast, and the bar alone when the toast flows" (Story 9.11, uses `page.clock`) fails at `expect(toast).toHaveCount(0)` after `clock.fastForward(10_500)` when run with 8 workers, and passes alone.
  evidence: On 2026-11-28 the code before the retro fixes (git stash, fresh build) failed 11 of 12 runs with `--repeat-each=12 --workers=8`, the same way as with the fixes applied. It passes when run alone, and it failed at this line in the second full chromium run of the four affected specs during the fix.

## Epic 11 follow-up review (retro action item 3, 2026-11-28)

Adversarial, edge-case and verification-gap lenses over 9fe5f141 (11.1), e4fa6aef (11.2), b7efa8d2 (11.4) and 04966b7c (11.5). Fixed in the same commit: a stale-only preview response left the Interview pending for good (now a failure with Retry, as on Full results); the draft PDF printed "School: Same result in all four Sunni schools" for a chosen School (now names the School, with the agreement on its own line); the 320x400 Undo test checked `restorePosts` without waiting. Added: browser e2e for the mixed all-refused envelope and for a guest signing in through the real login form and resuming Share link.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-late-reveal-must-not-scroll-focus-away.md`
  summary: In the epic gate, the reduced-motion check ("bar and toast at 375x800 in ar", the row-clear poll near web/e2e/interview.spec.ts:2840) failed once. It could not be tied to the late add-heir reveal: the reduced-motion reveal runs synchronously, and the check passed in both full runs on 2026-11-29.
  evidence: `scripts/epic_e2e_gate.py --epic 11`, first run only. Cause unknown; the scroll padding may not be applied yet when the focus scroll runs under load. Look again if it recurs.
- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-show-school-agreement-and-ask-for-a-school-only-when-shares-differ.md`
  summary: Six invalid PresentedResult fixtures ("table number without text", "table float number", "table number not left to right", "table column without label", "table unknown column code", "table row cell count") also break the 11.1 rule that a Sunni School answer reports agreement or difference (`comparison_outcome: null`), so deleting the table checks would not fail the suites. Setting `comparison_outcome: "difference"` makes the table the only fault (checked), but the fixture lock refuses a changed fixture without a contract version bump, which would break browser tabs on v4.
  evidence: contracts/fixtures/invalid/presented_result.json; engine/contracts/presented.py:301-305; web/src/contracts/presented.ts:262-264; scripts/contract_fixtures_lock.py. Needs a decision: fold into the next presented_result bump, or let the lock accept invalid-fixture-only changes.
- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-show-school-agreement-and-ask-for-a-school-only-when-shares-differ.md`
  summary: The Country Basis has no production path yet (`basis_from_madhab` builds only compare or school), so its API-level preview test belongs to Epic 14.
  evidence: api/preview.py `basis_from_madhab`; presentation/tests/test_present.py (the Country Basis presentation tests).
- Rejected, with reasons: shared/received pages lacking the disclaimer (their banner carries the disclaimer wording; recorded as F6 in the retro); the in-flow toast registering its height with no bar (the 9.11 obstruction contract); four School evaluations per School Basis (the 11.1 owner decision; capacity check p95 452 ms); compact landscape showing only the opener (the 11.4 AC; position already logged for Epic 12); Download PDF losing an in-flight download when the `${kase.id}:${kase.madhab}`-keyed `AuthGate` remounts (rechecked 2026-11-29: `AuthGate` renders only on Full results, and `kase` changes there only through `reload`, which shows the loading line and unmounts the whole `Available` tree first, so the key never changes while it is mounted; the same finding was rejected as blind 7 in the 11.5 review). PDF and Save/Share are still independent of each other, which is intended.
- source_spec: `_bmad-output/implementation-artifacts/spec-9-16-give-two-later-death-interview-actions-headroom-by-shrinking-downloads.md`
  summary: e2e preview, share and received stubs serve fixtures slimmed by `web/e2e/api.ts:slimPreview`, so no browser test runs the real server-built preview body through the web parser.
  evidence: The Story 9.16 review found that both sides share one strip list. The server key-set tests (`api/tests.py`, `api/test_preview_performance.py`) now pin the served shape. A live-server e2e test of one preview of each status would settle it.
- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-keep-focus-clear-of-a-tall-summary-bar.md`
  summary: Under parallel load (`--workers=6`), the 9.11 e2e "the obstruction follows the bar plus the floating toast, and the bar alone when the toast flows" fails at `await expect(toast).toHaveCount(0)` (web/e2e/interview.spec.ts:2274): after `page.clock.fastForward(10_500)` the Undo toast is still there.
  evidence: Pre-existing. A build of HEAD (without this spec's change) failed it 6 of 6 with `--repeat-each=6 --workers=6`. It passes alone and in the single-worker targeted run. Probably the fake-clock fast-forward races the toast's timer setup under load; settle by checking that the toast's 10s timer is armed before fast-forwarding.
- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-replace-outdated-legal-claims-and-record-legacy-retirement-decisions.md`
  summary: Native-speaker and owner review is still needed for all new or changed ar/en/fr text from Story 12.1: the Terms and Privacy bodies and metadata in `web/src/i18n/public-pages.ts`, and the moved page ("This page has moved", its sentence and "My cases", in `locale/{ar,en,fr}/LC_MESSAGES/django.po`). Arabic and French are AI drafts.
  evidence: `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md` lists every row as "draft - awaiting owner review". No outside legal or scholarly sign-off is claimed.
- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-replace-outdated-legal-claims-and-record-legacy-retirement-decisions.md`
  summary: The surviving Django legacy pages (index, detail, forms, deletes, profile, error) are served without a Content-Security-Policy, and they still load Bootstrap, jQuery, Popper and Font Awesome from CDNs.
  evidence: `mawareeth/web_headers.py` sets the CSP for the exported pages only. The new `calc/templates/calc/moved.html` is standalone (no scripts, no CDN assets) so it does not widen this gap.
  resolution: Resolved by `_bmad-output/implementation-artifacts/spec-deferred-12-1-legacy-pages-csp-and-local-assets.md` (assets vendored under `calc/static/calc/vendor/`, `LegacyPageCSPMiddleware` adds a same-origin CSP).
- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-replace-outdated-legal-claims-and-record-legacy-retirement-decisions.md`
  summary: The `locale/*/LC_MESSAGES/django.po` files still hold old "webste" msgids (the retired Django privacy text: "Provide, operate, and maintain our webste" and similar). No template uses them any more. The spec forbade changing existing msgstr, so they were left; remove them with the next catalog clean-up.
  evidence: `git grep -n -i webste -- locale`.
  resolution: Resolved by `_bmad-output/implementation-artifacts/spec-deferred-12-small-cleanups.md` (the four msgids were removed from the three `.po` files, `.mo` recompiled, copy-review entries marked obsolete).

## Story 12.2

- The native and owner review backlog for Arabic and French copy is now tracked per string in `i18n/copy-review.json` (owner view: `epic-12-copy-review-checklist.md`, regenerated by `npm run i18n:write`). Nothing is marked reviewed; the entries above stay as history.

- source_spec: `_bmad-output/implementation-artifacts/spec-12-2-local-translation-review-ui.md`
  summary: The translation review page's browser JavaScript (`web/scripts/review-ui.html`: filters, edit and save, outcome controls) has no automated test; only the server API is tested.
  evidence: A one-off Playwright smoke run passed on 2026-11-30 (load 160 entries, Arabic RTL, search, edit and revert, owner outcome), but it is not part of `npm test` or the e2e suite.
  resolution: Resolved by `_bmad-output/implementation-artifacts/spec-deferred-12-small-cleanups.md` (`web/e2e/review-ui.spec.ts` runs in the `chromium` e2e project against a temporary copy of the repo).

## Story 12.3

- source_spec: `_bmad-output/implementation-artifacts/spec-12-3-clarify-proof-and-refusal-wording-without-implying-scholarly-approval.md`
  summary: Owner and native review is needed for the new and changed Arabic and French text: the proof term `proof.group.shared`, the `refusal.malikiyya_disputed` and `refusal.invalid_family` rewrites, and the Ja'fari sentence added to the landing coverage, the FAQ schools answer and the about page limits text.
  evidence: All of it is AI-drafted and ships as `pending` / `awaiting-scholar`; nothing is marked reviewed. `npm run i18n:write` lists `catalog:proof.group.shared` in `epic-12-copy-review-checklist.md`. The owner's packet of the proof, refusal and kinship wording with worked examples and the open scholar questions is `epic-12-proof-refusal-review-packet.md`, regenerated by `python manage.py proof_review_packet` (`--check` fails on drift). The old entries above stay as history.

## Story 12.5

- source_spec: `_bmad-output/implementation-artifacts/spec-12-5-expose-daily-counts-and-document-metric-interpretation.md`
  summary: Open owner questions, documented in `metrics/DICTIONARY.md` and not decided: (1) SM-C2 delete/Undo events (`tree_delete`, `tree_delete_undone`) are proposed only; (2) whether SM-3 counts country choices per command or once per Case; (3) whether prefill redemption gets its own event; (4) whether repeat opens or requests of the same prefilled link count each time.
  evidence: FR-44 lists no delete or Undo event, so SM-C2 cannot be calculated today.
- source_spec: `_bmad-output/implementation-artifacts/spec-12-5-expose-daily-counts-and-document-metric-interpretation.md`
  summary: The Daily counts admin strings ("No recorded events for this selection.", "Total events in this selection: N") are English-only and not translatable. They are owner-only, so no `.po` change was made.
  evidence: `metrics/templates/admin/metrics/dailycount/change_list.html`.
  resolution: Resolved by `_bmad-output/implementation-artifacts/spec-deferred-12-small-cleanups.md` (both strings are translatable; ar and fr are AI drafts tracked as pending in `i18n/copy-review.json`).

## Story 12.6

- source_spec: `_bmad-output/implementation-artifacts/spec-12-6-give-the-owner-a-repeatable-five-heir-usability-test.md`
  summary: Four owner confirmations are open, not yet recorded: (1) the fixture family; (2) the start and stop boundaries and the counting rules; (3) the median scoring method; (4) native review of the Arabic protocol. The Arabic protocol `metrics/usability/protocol.ar.md` is AI-drafted and needs native and owner review.
  evidence: `metrics/usability/README.md` is marked "Status: draft — awaiting owner review". No participant has been tested and SM-1 has not been measured.

- source_spec: none
  summary: Epic 12 deferred small cleanups bundle — remove the unused "webste" msgids (12.1), add an automated browser test for `web/scripts/review-ui.html` (12.2), and make the Daily counts admin strings translatable (12.5).
  evidence: Split on 2026-12-02 from the Epic 12 deferred-work build so the legacy-page CSP and local assets change ships as its own spec; this bundle is built next as a separate spec.
  resolution: Resolved 2026-12-02 by `_bmad-output/implementation-artifacts/spec-deferred-12-small-cleanups.md`.

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-validate-po-conversion-types.md`
  summary: The CI validator `validatePo` (`npm run i18n`) accepts a msgstr that replaces `%(total)s` with the brace form `{total}` (the page shows the literal text), and one that adds a named placeholder the msgid lacks, such as `%(unknown)d` (Django raises KeyError). The review tool's `checkEdit` refuses the first; neither path checks the second.
  evidence: `web/src/i18n/validate.ts` (`validatePo`, conversion check compares only names converted in both texts; no extra-name check). An extra-name check must allow msgstr[0] to use the count name from msgid_plural.

## Story 13.1

- source_spec: `_bmad-output/implementation-artifacts/spec-13-1-accept-a-question-and-email-its-ticket-number-reliably.md`
  summary: Native review is needed for the new AI-drafted Arabic and French `django.po` msgstrs: the topic labels "Question about my result", "API access" and "Something else", the acknowledgement subject "Mawareeth support: your request, Ticket %(number)s", and the acknowledgement body ("Thank you for contacting Mawareeth. / Your Ticket number is %(number)s. / You can reply to this email to add to your request."). Arabic: "سؤال عن نتيجتي", "الوصول إلى واجهة البرمجة (API)", "شيء آخر", "دعم مواريث: طلبك، التذكرة رقم %(number)s". French: "Question sur mon résultat", "Accès à l'API", "Autre chose", "Assistance Mawareeth : votre demande, ticket n° %(number)s".
  evidence: `locale/ar/LC_MESSAGES/django.po` and `locale/fr/LC_MESSAGES/django.po` (entries referencing `support/topics.py` and `support/views.py`); nothing is marked reviewed.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-1-accept-a-question-and-email-its-ticket-number-reliably.md`
  summary: Open configuration question, not decided: the 503 `Retry-After` is a fixed 30 seconds. Items 1 (rate-window row retention) and 2 (sent outbox payload cleanup) were resolved by `purge` in `support/deletion.py` (Story 13.5).
  evidence: `support/deletion.py` `purge` deletes `contact` rate windows older than `SUPPORT_CONTACT_WINDOW_HOURS` and clears sent outbox bodies after `SUPPORT_SENT_PAYLOAD_DAYS`. Outbox rows (sent and failed) are deleted with their Ticket through the cascade in `support/models.py` (`Outbox.ticket_message` -> TicketMessage -> Ticket); failed bodies stay until the Ticket is deleted. The `Retry-After` value is still fixed and is the only open question.

## Story 13.2

- source_spec: `_bmad-output/implementation-artifacts/spec-13-2-ask-for-help-from-contact-or-whatsapp-and-see-the-real-outcome.md`
  summary: Native review is needed for all new Arabic and French UI strings in `web/src/i18n/messages.ts`.
  evidence: |-
    All Arabic and French values below are AI-drafted and ship as pending; nothing is marked reviewed.

    **`contact` namespace** (all three locales — ar and fr need native review):
    | Key | English | Arabic | French |
    | --- | --- | --- | --- |
    | `heading` | Contact support | تواصل مع الدعم | Contacter le support |
    | `topicLabel` | Topic | موضوع الاستفسار | Sujet |
    | `messageLab` | Message | رسالتك | Message |
    | `messageHint` | Describe your question or issue | صِف استفسارك أو مشكلتك | Décrivez votre question ou problème |
    | `emailLabel` | Email address | البريد الإلكتروني | Adresse e-mail |
    | `caseLinkLabel` | Case link (optional) | رابط الحالة (اختياري) | Lien du dossier (facultatif) |
    | `caseLinkHint` | If your question relates to a specific case, paste its link here | إذا كان استفسارك يتعلق بحالة محددة، الصق رابطها هنا | Si votre question concerne un dossier particulier, collez son lien ici |
    | `submit` | Send | إرسال | Envoyer |
    | `submitting` | Sending… | جارٍ الإرسال… | Envoi en cours… |
    | `successSent` | Request received. Ticket #{number}, a confirmation was sent to your email. | تم استلام طلبك. رقم التذكرة: #{number}. تم إرسال تأكيد إلى بريدك الإلكتروني. | Demande reçue. Ticket n° {number}, une confirmation a été envoyée à votre adresse e-mail. |
    | `successPending` | Request received. Ticket #{number}. You will receive a confirmation email shortly. | تم استلام طلبك. رقم التذكرة: #{number}. ستصلك رسالة التأكيد قريبًا. | Demande reçue. Ticket n° {number}. Vous recevrez un e-mail de confirmation bientôt. |
    | `whatsappLabel` | Contact us on WhatsApp | تواصل عبر واتساب | Nous contacter sur WhatsApp |
    | `whatsappGreeting` | Hello, I need help with Mawareeth. | مرحبًا، أحتاج مساعدة في مواريث. | Bonjour, j'ai besoin d'aide avec Mawareeth. |
    | `retryAt` | Too many requests. Try again after {time}. | طلبات كثيرة. حاول مرة أخرى بعد {time}. | Trop de demandes. Réessayez après {time}. |
    | `errorNetwork` | Could not reach the server. Your message was not sent. | تعذّر الاتصال بالخادم. لم يُرسَل طلبك. | Impossible de joindre le serveur. Votre message n'a pas été envoyé. |
    | `errorRejected` | Your request could not be processed. Check your details and try again. | لم نتمكن من معالجة طلبك. تأكد من التفاصيل وحاول مرة أخرى. | Votre demande n'a pas pu être traitée. Vérifiez vos informations et réessayez. |
    | `errorUnknown` | An unexpected error occurred. Please try again. | حدث خطأ غير متوقع. يرجى المحاولة مرة أخرى. | Une erreur inattendue s'est produite. Veuillez réessayer. |
    | `loadError` | Could not load the form. | تعذّر تحميل النموذج. | Impossible de charger le formulaire. |
    | `characterCount` | {count} / {limit} | {count} / {limit} | {count} / {limit} |

    **`footer` additions** (ar and fr need native review):
    | Key | English | Arabic | French |
    | --- | --- | --- | --- |
    | `contact` | Contact | تواصل معنا | Contact |
    | `whatsapp` | WhatsApp | واتساب | WhatsApp |
    | `whatsappGreeting` | Hello, I need help with Mawareeth. | مرحبًا، أحتاج مساعدة في مواريث. | Bonjour, j'ai besoin d'aide avec Mawareeth. |

    **`results.contactHelp`** (ar and fr need native review):
    | Locale | Value |
    | --- | --- |
    | ar | هل تحتاج مساعدة؟ تواصل مع الدعم |
    | en | Need help? Contact support |
    | fr | Besoin d'aide ? Contacter le support |

    **`interview.contactHelp`** (ar and fr need native review):
    | Locale | Value |
    | --- | --- |
    | ar | هل تحتاج مساعدة؟ تواصل مع الدعم |
    | en | Need help? Contact support |
    | fr | Besoin d'aide ? Contacter le support |

- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-13-contact-honeypot-and-field-errors.md`
  summary: Native review is needed for the seven new AI-drafted Arabic and French Contact error strings in `web/src/i18n/messages.ts` (`contact` namespace). Nothing is marked reviewed.
  evidence: |-
    | Key | ar | en | fr |
    | --- | --- | --- | --- |
    | `fieldRequired` | هذا الحقل مطلوب. | This field is required. | Ce champ est obligatoire. |
    | `fieldInvalid` | لا يمكن قبول هذه القيمة. تحقّق منها وحاول مرة أخرى. | This value cannot be accepted. Check it and try again. | Cette valeur ne peut pas être acceptée. Vérifiez-la et réessayez. |
    | `topicInvalid` | اختر موضوعًا من القائمة. | Choose a topic from the list. | Choisissez un sujet dans la liste. |
    | `messageTooLong` | رسالتك طويلة جدًا. اختصرها إلى {limit} حرف أو أقل. | Your message is too long. Shorten it to {limit} characters or fewer. | Votre message est trop long. Réduisez-le à {limit} caractères maximum. |
    | `emailInvalid` | أدخل بريدًا إلكترونيًا صالحًا، مثل name@example.com. | Enter a valid email address, for example name@example.com. | Saisissez une adresse e-mail valide, par exemple nom@example.com. |
    | `caseLinkInvalid` | أدخل رابطًا كاملًا يبدأ بـ https://. | Enter a full link that starts with https://. | Saisissez un lien complet commençant par https://. |
    | `caseLinkTooLong` | هذا الرابط طويل جدًا. | This link is too long. | Ce lien est trop long. |

- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-manage-account-details-in-the-web-app.md`
  summary: Native review needed for the new Account strings in ar and fr (`nav.account` and the `account` namespace).
  evidence: `web/src/i18n/messages.ts`.

    | Key | ar | en | fr |
    | --- | --- | --- | --- |
    | `nav.account` | حسابي | Account | Compte |
    | `account.heading` | حسابي | Account | Compte |
    | `account.save` | حفظ التغييرات | Save changes | Enregistrer les modifications |
    | `account.saved` | تم حفظ التغييرات. | Your changes have been saved. | Vos modifications ont été enregistrées. |
    | `account.passwordLink` | تغيير كلمة المرور | Change password | Modifier le mot de passe |
    | `account.emailNote` | لا يمكن تغيير البريد الإلكتروني هنا. | Your email address cannot be changed here. | Votre adresse e-mail ne peut pas être modifiée ici. |
    | `account.contactLink` | تواصل معنا لتغييره | Contact us to change it | Contactez-nous pour la modifier |

- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-manage-account-details-in-the-web-app.md`
  summary: The Account page cannot change the email. A verified email change is deferred: send a confirmation link to the new address, apply the change only after it is followed, and reject an address already on another account. An unverified change would let an account holder capture a victim's later Facebook/LinkedIn sign-in and saved cases because the social pipeline uses `associate_by_email` (`mawareeth/settings.py:465`).
  evidence: `api/auth_views.py` `AccountView` ignores any `email` key.

## Story 13.3

- source_spec: `_bmad-output/implementation-artifacts/spec-13-3-answer-and-manage-tickets-in-one-admin-queue.md`
  summary: Native review is needed for the new AI-drafted Arabic and French `django.po` msgstrs on the Ticket admin: "Reply to the visitor", "Sent by email when you save.", "Delivery" and "Sent at". Arabic: "الرد على الزائر", "يُرسل بالبريد الإلكتروني عند الحفظ.", "التسليم", "وقت الإرسال". French: "Répondre au visiteur", "Envoyé par e-mail à l'enregistrement.", "Livraison", "Envoyé le".
  evidence: `locale/ar/LC_MESSAGES/django.po` and `locale/fr/LC_MESSAGES/django.po` (entries referencing `support/admin.py`); nothing is marked reviewed.

## Story 13.4

- source_spec: `_bmad-output/implementation-artifacts/spec-13-4-attach-visitor-email-replies-to-the-correct-ticket.md`
  summary: Native review is needed for the new AI-drafted Arabic and French `django.po` msgstrs for the attachment notice sent to a visitor whose email carried files. Arabic: "استلمنا بريدك الإلكتروني بشأن التذكرة %(number)s. لا نقبل المرفقات، لذلك لم نحتفظ بأي ملفات أرفقتها. يرجى كتابة التفاصيل في نص رسالتك." French: "Nous avons bien reçu votre e-mail concernant le ticket %(number)s. Les pièces jointes ne sont pas acceptées ; les fichiers joints n'ont donc pas été conservés. Veuillez écrire les détails dans le texte de votre e-mail."
  evidence: `locale/ar/LC_MESSAGES/django.po` and `locale/fr/LC_MESSAGES/django.po` (entry referencing `support/replies.py`); nothing is marked reviewed.

## Story 13.5

- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-delete-support-data-on-schedule-and-on-request.md`
  summary: Native review is needed for the AI-drafted Arabic and French text of the deletion-link email (`locale/ar` and `locale/fr` `django.po`, entry referencing `support/replies.py`: "We received a request to delete Ticket %(number)s ...") and of the confirmation page strings under `supportDeletion` in `web/src/i18n/messages.ts` (heading, explanation, confirm, working, deleted, invalid, contactLink, error, retry). Nothing is marked reviewed.
  evidence: `locale/ar/LC_MESSAGES/django.po`, `locale/fr/LC_MESSAGES/django.po`, `web/src/i18n/messages.ts` (`supportDeletion`, ar and fr blocks).
- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-delete-support-data-on-schedule-and-on-request.md`
  summary: Hand-off to the Epic 12 legal-page owner. The published privacy text states the support-Ticket retention in the future tense and does not name the channel. It should now say, as present fact: closed Tickets are kept 12 months after closing; deletion on request is done within 30 days; requests go through Contact or by replying to the Ticket email; a request is honoured only from the Ticket's own email or after confirming a link sent to it; email goes through Brevo; WhatsApp chats stay in WhatsApp. This story did not edit the privacy text. Whether Brevo keeps copies of delivered mail, and for how long, is an open retention question.
  evidence: `web/src/i18n/public-pages.ts` (support-Ticket bullet in each locale); `web/src/i18n/privacy-support-facts.test.ts` guards the 12 and 30 figures; `deploy/README.md` "Support data retention and deletion".
  resolution: Done on 2026-12-28: the privacy text describes support Tickets as it works now, in all 8 Locales. Native and owner review of the new text is still open.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-delete-support-data-on-schedule-and-on-request.md`
  summary: For Story 13.6. After a restore, the Ticket number sequence is rewound, so a number deleted after the backup can be issued again to a new visitor. Replay matches by reply-token hash, so it is safe, but any alert or runbook that talks about Ticket numbers across a restore must account for reuse. On a rebuilt host the host ledger file is lost, so deletions after the chosen backup cannot be replayed (a documented residual risk).
  evidence: `support/deletion.py` `replay`; `deploy/README.md` restore runbook steps 0 and 9.

## Story 14.3

- source_spec: `_bmad-output/implementation-artifacts/spec-14-3-add-the-relationships-reached-by-descendants-and-distant-kin-rules.md`
  summary: Native and fiqh review is needed for the AI-drafted ar/en/fr catalog text of the eight new relationships (`relationship.maternal_grandfather`, `son_of_daughter`, `daughter_of_daughter`, `son_of_son_of_son`, `daughter_of_son_of_son`, `paternal_aunt`, `maternal_uncle`, `maternal_aunt`), the refusal `refusal.distant_kin_unsupported`, the proof rule `proof.rule.distant_kin`, the conditions `with_daughter_of_son`, `with_son_of_son_of_son`, `in_place_of_daughter`, `in_place_of_father`, `in_place_of_mother`, the blocked-by codes `son_of_son`, `heirs`, `nearer_distant_kin`, and the `second_maternal_grandfather` field error in `web/src/i18n/messages.ts`. All are `review: pending`.
  evidence: `i18n/terms/ar.json`, `i18n/terms/en.json`, `i18n/terms/fr.json`, `web/src/i18n/messages.ts` (`fieldErrors.relationship.second_maternal_grandfather`, ar, en and fr blocks).
- source_spec: `_bmad-output/implementation-artifacts/spec-14-3-add-the-relationships-reached-by-descendants-and-distant-kin-rules.md`
  summary: Renewed owner and native review is needed for the Arabic and French `proof.rule.*` terms and the French `proof.condition.*` terms. Adding the new terms to those prefix groups changed the group hash, so the recorded 2026-11-30 reviews no longer matched. The review states in `i18n/copy-review.json` (`catalog:proof.rule` ar and fr, `catalog:proof.condition` fr) and the matching catalog terms were set back to pending; the earlier review is in git history (commit 1559cda4). Texts of the earlier terms are unchanged.
  evidence: `i18n/copy-review.json`, `i18n/terms/ar.json`, `i18n/terms/fr.json`.
- source_spec: `_bmad-output/implementation-artifacts/spec-14-3-add-the-relationships-reached-by-descendants-and-distant-kin-rules.md`
  summary: Hand-off to Epics 15 and 17 (and to the owner gate for membership [TO CONFIRM]). Not built: Hanafi qaraba (ranked, 2:1 or four-class arithmetic), half-blood aunts and uncles, siblings' children as distant kin, deeper daughter lines (a daughter's child's child) and the Obligatory bequest. A School gives the typed refusal `distant_kin_unsupported` for any distant relative who would inherit. The Saudi-shaped `tanzil_equal` expectations are derived fixtures (derived from research [8] arts. 232-236) and are not owner-checked.
  evidence: `engine/tests/test_distant_kin.py`, `engine/single.py` (`distribute_distant_kin`).
- source_spec: `_bmad-output/implementation-artifacts/spec-14-3-add-the-relationships-reached-by-descendants-and-distant-kin-rules.md`
  summary: Depth limit. The son's line is supported to the third generation (son's son's son and daughter) and follows the tree lines 5 to 6 (`web/src/interview/tree.ts`); deeper generations of the son's line are a hand-off. The legacy `calc/` calculation and `api/preview.py` `HEIR_CLASSES` have no class for the eight new codes by design; the shared engine computes them.
  evidence: `engine/single.py`, `web/src/interview/tree.ts`, `api/preview.py`.

## Story 14.4

- source_spec: `_bmad-output/implementation-artifacts/spec-14-4-change-the-basis-from-share-preview-and-full-results.md`
  summary: Native and fiqh review of the Country law link, list, line and Beta notice text is needed (the AI-drafted ar/en/fr text). Catalog terms (`review: pending`): `basis.country_line` ("Country law: {country}, version of {date}"; ar "قانون البلد: {country}، إصدار {date}"; fr "Droit du pays : {country}, version du {date}") and `notice.country_beta` (ar "تجريبي: لم يراجع عالم مؤهل هذه القواعد بعد."; fr "Bêta : ce paramétrage national n'a pas encore été relu par un savant qualifié."). UI messages (`interview.countryLawLink`, `countryLawHeading`, `countryLawLoading`, `countryLawNone`, `countryLawLoadFailed`, `countryLawBack`, `countryLawBeta`, `countryLawBetaNote`, `countryLawGone`): ar "احسب وفق قانون بلد", "اختر قانون بلد", "جارٍ تحميل قوانين البلدان…", "لا يتوافر قانون بلد حتى الآن.", "تعذّر تحميل قوانين البلدان.", "العودة إلى المذاهب الأربعة", "تجريبي", "تجريبي: لم يراجع عالم مؤهل هذه القواعد بعد.", "قانون هذا البلد لم يعد متاحًا."; fr "Calculer selon le droit d'un pays", "Choisir le droit d'un pays", "Chargement des droits nationaux…", "Aucun droit national n'est encore disponible.", "Impossible de charger les droits nationaux.", "Retour aux quatre écoles", "Bêta", "Bêta : ce paramétrage national n'a pas encore été relu par un savant qualifié.", "Ce droit national n'est plus disponible.". "Beta"/"تجريبي" keeps its source-assumption status (EXPERIENCE.md Voice and Tone: Beta (law)). Country names and version dates are Babel's (territory name and long date), so they need no catalog review.
  evidence: `i18n/terms/{ar,en,fr}.json`, `web/src/i18n/messages.ts` (`interview.countryLaw*`, ar, en and fr blocks), `i18n/copy-review.json` (`catalog:notice.country_beta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-14-4-change-the-basis-from-share-preview-and-full-results.md`
  summary: Hand-off to Story 14.6. A Country pin lives only in the live session Case. `api/views.py` `_prepare_save` (save, update and autosave) refuses a Country-basis Case with 400 `unsupported_content` and writes nothing, and `api/snapshots.py` `_refuse_country` stays. Both are lifted only after the active and rollback reader-writer round-trip tests. Until then the live pin is kept by the session. The draft PDF of a pinned case is built from the Country preview (`reports/views.py` `draft_pdf_response`), so it shows the Country line and shares but not the Country Beta notice (`reports/report.py` selects only the disclaimer); Story 14.5 adds the preset name, version date and Beta to the PDF.
  evidence: `api/views.py` `_prepare_save`, `api/snapshots.py` `_refuse_country`, `api/test_country_basis.py`.
  resolved: Story 14.6 persists the pin through the schema-2 writer and both readers (`_refuse_country` deleted, `_prepare_save` no longer refuses a pin; writer 1 still refuses it with `unsupported_content`), and the draft PDF now carries the version stamp and the newer-version line.

## Story 14.5

- source_spec: `_bmad-output/implementation-artifacts/spec-14-5-cite-country-rules-in-proof-and-draft-pdf.md`
  summary: Native and fiqh review is needed for the AI-drafted ar/en/fr text of the Country citations, all `review: pending`. Catalog terms: `citation.statute` ("{statute}, art. {article}"; ar "{statute}، المادة {article}"; fr "{statute}, art. {article}"), `citation.gap_school` ("Default School for gaps: {school}"; ar "المذهب الافتراضي للمسائل غير المنصوص عليها: {school}"; fr "École par défaut pour les lacunes : {school}"), `citation.gap_provision` (en "{statute}, art. {article} refers matters it does not address to the default School. It does not itself set this share."; ar "{statute}، المادة {article} تحيل ما لم تتناوله إلى المذهب الافتراضي، ولا تحدد هي نفسها هذا النصيب."; fr "{statute}, art. {article} renvoie les questions qu'elle ne traite pas à l'école par défaut. Elle ne fixe pas elle-même cette part."), `statute.sa_psl_m73` (en "Saudi Personal Status Law (Royal Decree M/73)"; ar "نظام الأحوال الشخصية السعودي (المرسوم الملكي م/73)"; fr "Loi saoudienne sur le statut personnel (décret royal M/73)") and `basis.beta` ("Beta"; ar "تجريبي"; fr "Bêta"). UI messages: `results.proofSource` ("Source"; ar "المصدر"; fr "Source") and `interview.countryLawUncited` (en "This country law cannot cite a rule this family needs, so no shares are shown."; ar "لا يستطيع قانون هذا البلد الاستشهاد بقاعدة تحتاجها هذه الأسرة، لذلك لا تُعرض أي أنصبة."; fr "Ce droit national ne peut pas citer une règle dont cette famille a besoin, donc aucune part n'est affichée."). The statute name in `statute.sa_psl_m73` and the wording that the fallback provision gives context only are the points for the owner and scholar to confirm.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:citation`, `catalog:statute`, `catalog:basis.beta`), `web/src/i18n/messages.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-14-5-cite-country-rules-in-proof-and-draft-pdf.md`
  summary: Hand-off to Story 14.8 (Saudi preset). A heir that no switchable rule decided cites the default School ("Default School for gaps: Hanbali") even where the statute itself states that heir's share, because the preset citation map has one entry per rule key and none for the shared rules. 14.8 may revisit this (for example by adding citation keys for shared rules). The reserved citation key `gap_provision` is the only key outside `RULE_SCHEMA` and `SETTING_SCHEMA`; it needs a statute citation and a passed owner check with outcome `approved` at the go-live gate. No real Saudi article numbers are shipped: the article numbers in `presentation/tests/test_citations.py` are test data only.
  evidence: `presentation/citations.py`, `presets/registry.py` (`citation_problems`), `presentation/tests/test_citations.py`.

## Story 14.6

- source_spec: `_bmad-output/implementation-artifacts/spec-14-6-preserve-pinned-versions-and-offer-explicit-recalculation.md`
  summary: Native and fiqh review is needed for the AI-drafted ar/en/fr text of pinned-version handling, all `review: pending`. Catalog terms: `basis.country_stamp` (en "Version: {preset_id} {preset_version}"; ar "الإصدار: {preset_id} {preset_version}"; fr "Version : {preset_id} {preset_version}") and `basis.country_newer` (en "A newer version exists: {date}. This draft uses the version shown above."; ar "توجد نسخة أحدث: {date}. تستخدم هذه المسودة النسخة المعروضة أعلاه."; fr "Une version plus récente existe : {date}. Ce brouillon utilise la version indiquée ci-dessus."). UI messages in `interview`: `countryRecalcNotice` (en "A newer version of {country} law exists ({newer}). This case uses the version of {pinned}. Recalculate?"; ar "توجد نسخة أحدث من قانون {country} ({newer}). تستخدم هذه الحالة نسخة {pinned}. هل تريد إعادة الحساب؟"; fr "Une version plus récente du droit {country} existe ({newer}). Ce cas utilise la version du {pinned}. Recalculer ?"), `countryRecalculate` ("Recalculate"; "إعادة الحساب"; "Recalculer"), `autosavePinChanged` ("Save to keep the new country law version in My cases."; "احفظ للاحتفاظ بنسخة قانون البلد الجديدة في حالاتي."; "Enregistrez pour conserver la nouvelle version du droit national dans Mes cas."), `countryPinnedLine` ("Country law: {country}, version of {date}"; "قانون البلد: {country}، نسخة {date}"; "Droit national : {country}, version du {date}") and `countrySharedNewer` ("A newer version of this country law exists ({date}). Only the case owner can recalculate."; "توجد نسخة أحدث من قانون هذا البلد ({date}). لا يستطيع إعادة الحساب إلا مالك الحالة."; "Une version plus récente de ce droit national existe ({date}). Seul le propriétaire du cas peut recalculer.").
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:basis.country_stamp`, `catalog:basis.country_newer`), `web/src/i18n/messages.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-14-6-preserve-pinned-versions-and-offer-explicit-recalculation.md`
  summary: The country name in the Recalculate notice and the shared banner comes from the browser's `Intl.DisplayNames` (region of the preset id), because `country_update` carries dates only. It can differ from the server's Babel name for rare regions. The Recalculate offer is shown whenever `country_update.newer` is set on an owner preview: beside an available pinned answer and beside a refusal of the pinned version (unavailable or uncited), never for `not_ready`/`choose_school` or to recipients.
  evidence: `web/src/app/[locale]/interview/country-law.tsx` (`countryName`, `CountryRecalculate`).

## Story 14.7

- source_spec: `_bmad-output/implementation-artifacts/spec-14-7-ask-required-country-facts-and-refuse-uncovered-rules.md`
  summary: Native and fiqh review of the Country fact questions and refusal sentences is needed for the AI-drafted ar/en/fr text, all `review: pending`. Catalog terms: `refusal.facts_required` ("This country's law needs a few answers about this family before shares can be shown."), `refusal.sect_shia_unsupported` ("Ja'fari courts apply rules Mawareeth does not support yet, so no shares are shown."), `refusal.sect_other_religion` (1959 law for non-Muslims, not covered), `refusal.sect_unknown`, `refusal.pregnancy_unsupported`, `refusal.killing_unsupported`, `refusal.mixed_religion_unsupported`, `refusal.unknown_death_order_unsupported` and `refusal.no_heirs_unsupported`. UI labels in `web/src/i18n/messages.ts` `interview.countryFacts`: the five question legends (sect: "Was the deceased Sunni?"), the options Sunni / Shia / Another religion / Not known, Yes / No, the section heading and "For {name}'s estate". The 1959 law reference and the wording of every refusal need a qualified Lebanese-law reviewer before Story 14.9.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:refusal`, `messages:interview.previewReasons`), `web/src/i18n/messages.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-14-7-ask-required-country-facts-and-refuse-uncovered-rules.md`
  summary: Hand-off to Stories 14.8 and 14.9. Every Country rule set now refuses what it does not declare: `parse_preset` lays `COUNTRY_SETTING_DEFAULTS` (sect `not_asked`, pregnancy, killing, mixed religion, unknown death order and no heirs `refused`) under the preset's `[settings]`, and `refused` is the only mode the schema accepts. A preset that wants to cover a situation (14.8 simultaneous deaths, the unborn reserve) must add a checked mode to `engine/rule_set.py` `SETTING_SCHEMA` and the engine behaviour with it. The Lebanon preset asks the sect question with `[settings] sect = "sunni_only"`. Coverage settings need no citation (`presets/registry.py` `citation_problems` requires one for rule keys only), so a preset's settings are not in its citation map.
  evidence: `engine/rule_set.py`, `engine/facts.py`, `engine/core.py` (`evaluate`), `presets/registry.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-14-7-ask-required-country-facts-and-refuse-uncovered-rules.md`
  summary: Writer 1 refuses to persist a case that holds answers (`unsupported_content`), as it does for a Country pin, and the radios show only what the server holds, so they update after the Full results reload rather than at the click (focus returns to the answered question after the reload).
  evidence: `api/snapshots.py` `ensure_writable`, `web/src/app/[locale]/results/results-view.tsx` `ResultsCountryLaw`.

## Deferred from: story 14.8 (Saudi Arabia preset)

- The effective date 2022-06-18 is the owner's choice. Secondary sources say 17 or 18 June. The official source (Umm al-Qura) is still to be confirmed (checklist blocker `effective-date-official-source`).
- Every citation's `checked_on` (2026-11-16) is the access date of research [8], not an owner check. The preset has no `[[checks]]`, so it stays unregistered and off in production.
- Open checklist blockers in `presets/sa/2022-06-18.checklist.toml`: official text and article numbers, apostasy, obligatory-bequest absence, 2025 executive regulations, distant-kin membership and cross-class fractions [TO CONFIRM], the Hanbali gap default (art. 251 names no School), accidental killing (art. 200), unborn reserve (art. 240), simultaneous deaths (art. 203), religion bar (art. 202), property of unknown owner (art. 237).
- The shared-rule citation hand-off (see the earlier entry on shared-rule citations) still stands.
- `capacity_check` has no Country workload. The 50-Heir preview budget for `sa` is covered only by `presets.test_saudi`.

## Deferred from: story 14.9 (Lebanon Sunni preset)

- Resolved 2026-12-26: `lb@2011-08-29` is superseded by `lb@2025-05-01`, which follows the 2025 family code. See "Lebanon corrected preset 2025-05-01" below. The entries here are history.
- The version date 2011-08-29 is the date of Law 177/2011 (owner choice). It was published in Official Gazette no. 41 on 2011-09-03. Confirm against the Gazette (checklist blocker `effective-date-official-source`).
- Every `checked_on` (2026-11-16) is the access date of the Lebanon research, not an owner check. The preset has no `[[checks]]`, so it stays unregistered and off in production.
- Open checklist blockers in `presets/lb/2011-08-29.checklist.toml`: Council decision 46/2011, later Council decisions, arts. 382-492, the 1917 Ottoman Family Rights Law, obligatory-bequest absence [ASSUMPTION, TO CONFIRM], lone-spouse radd, distant kin, mixed religion, sect conversion, miri land, foreign property, the Hanafi fallbacks (unborn child, simultaneous deaths, killer bar, difference of religion, no-heir outcome), apostasy, the 2007 practice source and qualified review.
- Native and legal review is needed for the new statute term `statute.lb_sharia_courts_1962` in ar/en/fr (`review: pending`): en "Lebanese Law on the Organisation of Sunni and Ja'fari Sharia Courts (1962, as amended by Law 177/2011)"; ar "قانون تنظيم القضاء الشرعي السني والجعفري (1962، المعدّل بالقانون 177/2011)"; fr "Loi libanaise portant organisation de la justice charaïque sunnite et jaafarite (1962, modifiée par la loi 177/2011)".
- Lone-spouse radd for Lebanon is [TO CONFIRM]. A lone spouse refuses with `no_heirs_unsupported` for now.
- Sect conversion, miri land, foreign property and apostasy need engine fact questions before go-live. They are blockers, not refusals.
- Re-check the Lebanon findings by 2027-05, or on any new Supreme Sunni Islamic Council decision.
- `capacity_check` has no Country workload. The 50-Heir preview budget for `lb` is covered only by `presets.test_lebanon`.

## Epic 14 retro item 54 (rollback gate)

- source_spec: `_bmad-output/implementation-artifacts/spec-epic-14-retro-item-54-rollback-gate-vocabulary.md`
  summary: The web Save, autosave and Save-as-new clients map the `unsupported_content` refusal to a generic failure with Retry, so during the staged-writer window a signed-in user whose later-death case derives a newer code sees "save failed" and can retry forever with no explanation.
  evidence: `web/src/api/saved-cases.ts:44-47` and `:88-90` return a generic failure for any 400 code other than school_required, case_incomplete and name errors. This is pre-existing (spec-14-4 deferred #2), but the staged writer makes it reachable for ordinary School cases with later deaths (review triage #12). A fix needs a localized message in ar/en/fr.
- source_spec: `_bmad-output/implementation-artifacts/spec-epic-14-retro-item-54-rollback-gate-vocabulary.md`
  summary: Unverified (medium if true). A new `release.sh` deploying an older candidate image whose `release_check` lacks `--rollback-relationships`/`--rollback-features` would abort at `release_check`, once the active slot advertises content.
  evidence: `deploy/release.sh` adds the flags whenever the prior slot advertises them, and older images reject unknown arguments. To settle it, check how `release.sh` on the host is versioned relative to the candidate image, and whether deploying back to a pre-change image is a supported procedure (review triage #9).

## Story 15.1 (shared Obligatory bequest)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-1-calculate-a-shared-preset-driven-obligatory-bequest-before-inheritance.md`
  summary: Native and fiqh review is needed for the two new proof terms in ar/en/fr, all `review: pending`: `proof.rule.obligatory_bequest` (en "Obligatory bequest for the descendants of a child who died before the deceased"; fr "Legs obligatoire aux descendants d'un enfant décédé avant le défunt"; ar "وصية واجبة لأبناء ولد توفي قبل المتوفى") and `proof.step.obligatory_bequest` (en "The obligatory bequest is set aside before the rest of the estate is divided"; fr "Le legs obligatoire est prélevé avant le partage du reste de la succession"; ar "تُخرج الوصية الواجبة قبل قسمة باقي التركة"). Adding a term to the `catalog:proof.step` group changed its review hash, so its ar and fr owner and native reviews of 2026-11-30 (and the five terms' `reviewed` state) were reset to `pending` and need renewing.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:proof.step`), `web/src/i18n/catalog.generated.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-1-calculate-a-shared-preset-driven-obligatory-bequest-before-inheritance.md`
  summary: Open legal points for 15.4 (Egypt) and 15.5 (Morocco), which the shared step settles one way and the owner checks must confirm. (1) Whether the cap comes before or after offsets: the step caps the aggregate first, then subtracts the gift credited to the branch root, then credits each beneficiary's own gifts and voluntary bequests. (2) The two-phase heir set is the root's spouse or spouses and its kept first-generation children only (no parents or other heirs), and the one-third cap applies after phase two. (3) "Died before" and "died with" share one status (`died_before_or_with`). (4) `bequest_excluded_if_heir = false` is refused as an unsupported interaction (`invalid_family`). (5) The valuation base: gifts and bequests are taken as fractions of the single `estate.amount_minor`, which the family must supply as the estate before the bequest is deducted. Also unconfirmed: a predeceased `daughter_of_son` or `son_of_son_of_son` with children is refused as an impossible lineage, because the vocabulary has no relationship below them.
  evidence: `engine/bequest.py`, `engine/tests/test_bequest.py`, `presets/README.md` (bequest rules).

## Story 15.2 (offset facts)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md`
  summary: Native and owner review is needed for the new strings under `messages:interview.countryFacts.offsets` in ar/en/fr (the group stays `pending`; no owner or native approval was invented). en: heading "Gifts and bequests already made"; estateNote "Enter the estate amount as what is left after debts and funeral costs. Do not deduct the Obligatory bequest or the voluntary bequests listed here, because the calculation sets them aside itself."; legendGift "Gift to {name} during the deceased's life"; legendBequest "Voluntary bequest to {name}"; none "None"; amount "An amount"; amountLabel "Amount in SAR"; save "Save"; estateRequired "A gift or bequest is more than zero, so the calculation needs the estate amount. Add it in the deceased's details."; errors invalid "Enter a number such as 1250 or 1250.50.", decimals "Use at most two decimals.", too_large "That amount is too large.", generic "That could not be saved. Try again." The ar and fr texts are in `web/src/i18n/messages.ts` and need a native read.
  evidence: `web/src/i18n/messages.ts` (`countryFacts.offsets`, three locales), `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` (regenerated).
- source_spec: `_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md`
  summary: Changed string for owner confirmation: `messages:interview.statusDiedBefore` now names death before or at the same time as the deceased. en "Died before or at the same time as the deceased"; fr "Décédé avant le défunt ou en même temps que lui"; ar "توفي قبل المتوفى أو في الوقت نفسه معه". The wording, and whether simultaneous death qualifies in every Country, is pending owner confirmation (Egypt art. 76 and Morocco simultaneous-death scope, epic context). Before and with death still share the single `died_before_or_with` status.
  evidence: `web/src/i18n/messages.ts`, `web/src/app/[locale]/interview/edit-sheet.tsx:199`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md`
  summary: Open legal points still [TO CONFIRM] for 15.4 and 15.5: the valuation base of the offset amounts (the form tells families to enter the estate after debts and funeral costs and before any bequest, and every gift and bequest is a fraction of that one amount), and the accounting of voluntary bequests (credited to the recipient and paid from the estate, then abated by `bequest_competing`).
  evidence: `engine/bequest.py` (`_amounts`, the offsets block), `web/src/i18n/messages.ts` (`estateNote`).
- source_spec: `_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md`
  summary: Implementation choices to confirm. (1) An offset amount may have at most 13 whole digits, not the estate's 15, so its minor units stay below the contract's largest safe integer. (2) `"1,250.5"` (thousands comma with a decimal point) is read as 1250.5 for offsets only; the estate keeps refusing it. (3) The test preset `presets/testing/zy` cites the existing term `sa_psl_m73` only so the file passes the citation checks; it is an unchecked fixture. (4) `ensure_writable` treats offsets like answers: refused on a persisting save under writer 1 and, with writer 2, unless `SNAPSHOT_WRITE_EXTENDED`.
  evidence: `api/anonymous_case.py` (`clean_offset_amount`), `api/snapshots.py` (`ensure_writable`), `presets/testing/zy/2026-01-01.toml`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md`
  summary: (high, before 15.4/15.5 go live) Offsets with odd cents can make the bequest step produce reduced fractions above the contract's safe-integer bound. In the review's example (estate SAR 900000.01, gift 0.01, voluntary bequests 400000.01 and 200000.02) one share was 16200001889999971/72900009720000099, and the preview, shared link, received view and PDF parsers reject it. Fix by rounding offsets to a declared base, bounding denominators, or a reviewed refusal.
  evidence: `engine/bequest.py` (`_amounts`, the offsets block), `engine/contracts/values.py:67-71`, `web/src/contracts/values.ts:52-56`.
  resolved_by: `_bmad-output/implementation-artifacts/spec-deferred-15-2-unsafe-integer-bequest-offsets.md`
- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-15-2-unsafe-integer-bequest-offsets.md`
  summary: Native and fiqh review of the new term `bequest.step.offsets_rounded` (all three drafts, `review: pending`, in the `catalog:bequest` group). en: "The exact gifts and bequests gave numbers too large to calculate, so each person's gifts and each person's voluntary bequests were rounded to the nearest {unit} of the estate." The fr and ar drafts follow the neighbouring `bequest.step.*` register. Handoff: the later-death layering outside the bequest step is not guarded against unsafe integers, and a result still unsafe after rounding raises `UnsafeBequestFraction`, which the existing preview and report error handlers log by type and traceback before serving HTTP 503.
  evidence: `i18n/terms/{ar,en,fr}.json`, `engine/bequest.py` (`UnsafeBequestFraction`, `OFFSET_UNIT`), `presentation/bequest.py`.

## Story 15.3 (separate bequest row and cited proof)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-3-show-bequests-separately-with-cited-calculation-steps.md`
  summary: Native and fiqh review plus owner confirmation are needed for the AI-drafted ar/en/fr text of the Obligatory bequest block, all `review: pending` (the `catalog:bequest` copy-review entry stays `awaiting-scholar`/`pending`; no review was invented). Catalog terms `bequest.*`: label (en "Obligatory bequest"; fr "Legs obligatoire"; ar "الوصية الواجبة"); methods `two_pass`/`two_phase`; the step templates `eligibility`, `excluded_heirs`, `hypothetical_share`, `hypothetical_share_factor`, `cap_within`, `cap_reduced`, `offset_root`, `offset_person`, `offset_none`, `split_male_double`, `split_equal`; `remainder` (en "The heirs share the remaining {fraction} of the estate. Each person's fraction shown is of the whole estate."; the earlier table clause was dropped because the Share preview has no table), `eligibility_none` (en "No descendant qualifies for an obligatory bequest."; fr "Aucun descendant n'a droit à un legs obligatoire."; ar "لا يستحق أي فرع وصية واجبة."; used when no beneficiary remains), the reworded `split_*` templates (amount after the cap and any gift to the parent); and the surface labels `beneficiary_note` (en "Receives a bequest, not an inheritance"), `beneficiaries`, `steps_heading`, `steps_toggle`, `source`. The web labels in `messages.interview.bequest` are read from the same catalog terms.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:bequest`), `web/src/i18n/messages.ts` (`interview.bequest`), `presentation/bequest.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-3-show-bequests-separately-with-cited-calculation-steps.md`
  summary: Assumptions to confirm. (1) A zero entitlement still emits the block (share 0, its steps, any zero-share beneficiary rows). No surface shows a group row for it, but Full results and the PDF still list the steps in the proof, so a family can see why nothing was set aside. (2) The `split` step states the branch's amount after the cap and after the root's gift (capped minus offset), which is what the rows divide; the `offset` step states the offset on its own. (3) For a later-death result the group amount sums every first-estate bequest allocation, including a beneficiary who died later and has no row, so the group can exceed its listed beneficiaries. (4) Persons with no name to show (the predeceased parent, with no name or relationship on the case) are left out of a step's name list rather than shown as an id. (5) Presentation now needs the preset's RuleSet to word the `offset` and `split` steps: `presentation.Outcome` gained an optional `rule_set`, set for a Country Basis.
  evidence: `presentation/bequest.py`, `presentation/compare.py` (`Outcome.rule_set`), `reports/report.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-3-show-bequests-separately-with-cited-calculation-steps.md`
  summary: The PDF layout for the bequest block was verified through the rendered HTML only: WeasyPrint's native libraries are not installed on the development host, so the real PDF text and page layout of the group row, remainder line, table note and steps were not extracted.
  evidence: `reports/tests.py` (`BequestReportTests`), `api/test_offsets.py` (`BequestPresentationTests`).

## Story 15.4 (Egypt preset)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md`
  summary: Owner decisions of 2026-12-12 recorded in `presets/eg/1946-08-01.toml`. (1) The version date is 1946-08-01 (owner choice; the checklist blocker `effective-date-official-source` confirms it against the official source). (2) Art. 22 uses the case reading, not "the better of" the epic's wording: an unblocked residuary sibling group (a brother, or sisters made residuary by a female descendant) takes the grandfather in as one more brother and they share the residue; otherwise the sisters keep their fixed shares and he takes the residue; either way never less than a sixth, with awl when the shares pass 1; blocked siblings are not counted and there is no akdariyya. The epic's "better of sharing or residue" wording is not what the engine does, and the owner must confirm the reading (blocker `art-22-case-reading`).
  evidence: `presets/eg/1946-08-01.toml`, `presets/eg/1946-08-01.checklist.toml`, `engine/single.py` (`_grandfather_by_siblings_present`).
- source_spec: `_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md`
  summary: Every `checked_on` in the Egypt file is 2026-11-16, the research access date. It records a research check, not an owner check. The checklist has `registered = false`, no `[[checks]]`, and 13 open blockers: effective date, art. 76 text and memorandum (son's-line depth and the first-generation daughter's line), the reported constitutional challenge to art. 76 (recheck by 2027-01), Law 219/2017 effects, simultaneous-death scope, zero-residue heir status, arts. 77-79 competing bequests and abatement, the art. 22 case reading, arts. 31-38 class membership (classes 1, 2 and 4 only), mushtaraka and akdariyya as Hanafi gaps, the Hanafi gap default, the required topics (killer art. 5, religion art. 6, unborn arts. 42-43, missing art. 45, apostasy not found), and the owner's confirmation of the fatwa 8330 known answer.
  evidence: `presets/eg/1946-08-01.checklist.toml`, `presets/test_egypt.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md`
  summary: New pending copy for native and fiqh review, in ar/en/fr, all `review: pending`: statute names `statute.eg_inheritance_77_1943` (en "Egyptian Inheritance Law 77/1943"), `statute.eg_wills_71_1946` (en "Egyptian Wills Law 71/1946"), `statute.eg_law_1_2000` (en "Egyptian Law 1/2000 (personal status procedure)"); proof rules `proof.rule.grandfather_by_siblings_present` and `proof.rule.distant_kin_ranked`; proof option `proof.option.residue_after_shares`; proof conditions `proof.condition.distant_class_1`, `distant_class_2` and `distant_class_4`. The groups `catalog:statute`, `catalog:proof.rule`, `catalog:proof.option` and `catalog:proof.condition` stay pending (the epic-12 copy checklist is regenerated).
  evidence: `i18n/terms/{ar,en,fr}.json`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md`
  summary: Two generic rule values were added (additive codes, no contract version bump, as in 14.3): `grandfather_with_siblings = "by_siblings_present"` and `distant_kin = "ranked_classes"`. Class 3 of distant kin (descendants of siblings) is not reachable with the current relationship vocabulary, so only classes 1, 2 and 4 rank. A sibling who is made residuary beside the grandfather cites art. 22 through the `with_grandfather` condition, while a sister who keeps an ordinary fixed share in case (b) cites the Hanafi gap with the Law 1/2000 art. 3 context.
  evidence: `engine/single.py`, `engine/kinship.py`, `presentation/citations.py`, `engine/tests/test_egypt_rules.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md`
  summary: (1) The spec's "Depth" row (predeceased daughter, then a predeceased daughter, then a child) cannot reach a depth exclusion on the real engine: the relationship vocabulary has no child below a daughter's child, so the family is refused as `invalid_family` with no numbers. The daughter line therefore stops at the first generation by lineage, and the test pins that refusal. (2) The preset's `default_currency = "EGP"` is not used by the preview presentation, which shows the Locale's default currency, so amounts for an Egypt case read in SAR, USD or EUR by language. (3) The pre-existing 15.2 unsafe-integer offsets issue still has to be settled before Egypt goes live. (4) No real generated PDF and no capacity-check Country workload for Egypt (WeasyPrint is missing locally; `capacity_check` has no Country workload).
  evidence: `presets/test_egypt.py` (`test_depth`), `api/preview.py` (`_country_preview`), `engine/bequest.py`.

## Story 15.5 (Morocco preset)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md`
  summary: Agent decisions recorded in `presets/ma/2004-02-05.toml`. (1) The version date 2004-02-05 (publication of Law 70-03 in BO 5184) is an agent choice, not an owner decision; the checklist blocker `effective-date` confirms the effective date against the official source. (2) Every `checked_on` is 2026-11-16, a research check, not an owner check. (3) The two-phase method, the spouse sharing in radd (art. 349) and the daughter's line at one generation rest on the French commentary (idpbarcelona.net, nor_loi_70_03.pdf, read 2026-12-12), not on article text, and the file comments say so. The checklist has `registered = false`, no `[[checks]]` and 12 open blockers: effective date, official Arabic text against the French translation, art. 372 lineage (including the exclusion of daughters' children's descendants), phase-1 heir mapping, art. 349 spouse radd, art. 371 order of accounting and approval, arts. 369/302 proportional sharing, simultaneous deaths, the arts. 362-363 reading, the required topics (killer art. 333, religion art. 332, live birth art. 331, missing person art. 327, apostasy not found), the Moudawana reform recheck by 2027-01, and the owner's confirmation of the two commentary examples (13/144 and 49/960).
  evidence: `presets/ma/2004-02-05.toml`, `presets/ma/2004-02-05.checklist.toml`, `presets/test_morocco.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md`
  summary: Phase 1 of `two_phase` now models the root's own hypothetical estate (the 15.1 open point). The deceased's husband or wife is the root's father or mother (more than one wife is refused `invalid_family`), the deceased's parents are the root's grandparents (paternal if the deceased is male, maternal if female), the deceased's other sons and daughters are the root's full siblings, and another grandchild through a son is a nephew. A relative with no code relative to the root (a brother's daughter, a sister's child, a great-grandchild outside the root's tree, any other first-estate relationship) is ignored when the root has a kept male child, or when it is a brother's daughter or a sister's child and `distant_kin = "excluded"`; otherwise the family is refused `invalid_family`. The Family contract holds no gender for the deceased, so it is inferred from the first estate (a wife means male, a husband female); a first estate with a father or mother and no spouse is refused `invalid_family`. The synthetic `TwoPhaseTests` values changed with the derivation in the test (a mother and a wife give the child 17/24, so 7/16 x 17/24 = 119/384).
  evidence: `engine/bequest.py` (`_others`, `_factor`), `engine/tests/test_bequest.py`, `engine/tests/test_morocco_rules.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md`
  summary: Four generic rule values were added (additive codes, no contract version bump, as in 14.3 and 15.4): `spouse_radd = "included"`, `distant_kin = "excluded"` (blocked with the new `blocked_by` code `not_an_heir`), `grandfather_with_siblings = "shares_with_malikiyya"` (the `shares` position plus arts. 362-363, with the new proof rule `grandfather_malikiyya` and the existing option `residue_after_shares`) and `bequest_offsets = "credit_and_top_up_with_approval"` (as `credit_and_top_up`, but a voluntary bequest above the beneficiary's part, after own gifts, is refused `invalid_family` because the heirs' approval under art. 371 is not modelled). Under it the `bequest_competing = "proportional"` setting cannot be reached: recipients can only be beneficiaries and any excess refuses. Bequests to third parties (art. 302) are not modelled.
  evidence: `engine/single.py`, `engine/kinship.py`, `engine/bequest.py`, `engine/rule_set.py`, `engine/contracts/codes.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md`
  summary: New pending copy for native and fiqh review, in ar/en/fr, all `review: pending`: `statute.ma_family_code_70_03` (en "Moroccan Family Code (Law 70-03, 2004)", fr "Loi marocaine n° 70-03 portant Code de la famille (2004)"), `proof.rule.grandfather_malikiyya` and `proof.blocked_by.not_an_heir`. The `catalog:statute`, `catalog:proof.rule` and `catalog:proof.blocked_by` groups stay pending (the epic-12 copy checklist is regenerated). The proof text for the existing option `residue_after_shares` mentions the sisters' shares, which fits art. 22 of Egypt better than arts. 362-363; review it for Morocco.
  evidence: `i18n/terms/{ar,en,fr}.json`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md`
  summary: (1) Label departure: the Country label stays Babel's territory name plus the version date ("Maroc, version du 5 février 2004"), as for Egypt; the epic's "Loi marocaine (Code de la famille 2004)" label is not used. (2) The Interview has no input path for the husband or wife of a predeceased child (the placement table has none, and `family_from_session` builds persons only from heirs), so the served app-path test adds the daughter's husband to the session Family through a test patch of `api.preview.family_from_session`; the engine, presentation and fixture tests use the real Family with the spouse. Until an input path exists, a served Morocco case has no spouse in phase 1. The snapshot decoder still drops such a spouse (15.1 deferred item). (3) Morocco amounts are shown in the Locale's currency, not MAD, as for Egypt (`calc/adapters.py` fixes SAR). (4) The 15.2 unsafe-integer offsets issue must be settled before Morocco goes live. (5) The art. 370 phase-1 example assumes full siblings; paternal or maternal half-siblings cannot be told apart in the Family.
  evidence: `presets/test_morocco.py` (`with_the_daughters_husband`), `calc/adapters.py`, `engine/placement.py`.

## Story 15.6 (Obligatory-bequest prompt on School results)

- source_spec: `_bmad-output/implementation-artifacts/spec-15-6-offer-live-bequest-laws-when-a-school-result-omits-eligible-descendants.md`
  summary: New pending copy for native and fiqh review, in ar/en/fr, all `review: pending`: the catalog notice `notice.obligatory_bequest_prompt` (en "Some countries' laws give these grandchildren an Obligatory bequest: an extra share set aside for grandchildren whose parent died before or with the deceased. See the result under a country's law?"), and the UI strings `bequestPromptLabel` (en "Obligatory bequest under a country's law"), `bequestPromptNotNow` (en "Not now", ar "ليس الآن", fr "Pas maintenant") and `bequestPromptDismissFailed` (en "We could not save that choice, so the suggestion stays. Try again."). The Arabic and French drafts of the notice are the spec's own; the label and failure drafts are agent-written. The copy-review entry for `catalog:notice.obligatory_bequest_prompt` is now built.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/messages.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-6-offer-live-bequest-laws-when-a-school-result-omits-eligible-descendants.md`
  summary: Eligibility treats an unanswered gift or voluntary-bequest offset as amount 0, for the prompt query only (`share_changing_presets(..., require_bequest=True)`). Offsets can only reduce a top-up, so the prompt claims only that the law gives the grandchildren a bequest. A stored offset is still applied: covering offsets, or a nonzero offset with no estate amount, hide the prompt. Unanswered Country *facts* (pregnancy, killing, mixed religion, unknown death order, sect) are likewise taken as their non-refusing answer (`False`, or `'sunni'` for sect) for eligibility only (owner decision, 2026-12-12); under a School Basis nothing asks them, so without this the prompt could never show. An answered refusing value (for example `killing = True`) still hides the prompt. After the family chooses the law, the Country facts panel asks every question before any numbers show.
  evidence: `engine/queries.py` (`share_changing_presets`), `api/preview.py` (`bequest_choices`), `api/test_bequest_prompt.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-6-offer-live-bequest-laws-when-a-school-result-omits-eligible-descendants.md`
  summary: The prompt dismissal (`bequest_prompt_dismissed`, a sorted list of pins) is dropped by the baseline writer (`SNAPSHOT_WRITE_EXTENDED` off) and the version 1 writer: `_prepare_save` removes it unless `writer_content()` lists the new `bequest_prompt_dismissal` feature, and a save never fails because of it. Only the extended v2 writer stores it, as the optional fourth top-level key `prompts: {bequest_dismissed: [...]}`. The reader and writer feature lists (and `deploy/README.md`) now include `bequest_prompt_dismissal`, so a deploy of the extended writer over a rollback slot that does not advertise it fails the rollback check, as for `answers` and `offsets`.
  evidence: `api/snapshots.py`, `api/views.py` (`_prepare_save`), `deploy/README.md`, `api/test_release_restore_checks.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-6-offer-live-bequest-laws-when-a-school-result-omits-eligible-descendants.md`
  summary: Reset semantics are key equality: the prompt is shown while the set of qualifying laws differs from the stored dismissed set. A family or Basis edit never clears the field, so a family that dismisses, edits until no law qualifies, and edits back to the same single qualifying law still sees it hidden. It returns only when the qualifying set differs, for example when another law becomes live or an offset change adds or removes a law. Undo restores the earlier snapshot and with it the earlier dismissal. The command is refused with 400 `prompt_not_shown` when nothing is shown.
  evidence: `api/preview.py` (`shown_bequest_choices`), `api/anonymous_case.py` (`dismiss_bequest_prompt`), `api/test_bequest_prompt.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-15-6-offer-live-bequest-laws-when-a-school-result-omits-eligible-descendants.md`
  summary: Production lists no country (eg and ma are unregistered), so no `bequest_prompt` is served and `presented` is byte-identical to before this story until a preset is registered. The new fixture `contracts/fixtures/presented_result/compare-bequest-prompt-ar.json` was produced with the real presentation layer for the story family (compare, ar, prompt on) and locked. `api/test_offsets.py` (`SchoolIsolationTests`) now compares a School preview without the prompt and its notice, because the prompt legitimately follows stored offsets.
  evidence: `contracts/fixtures/presented_result/compare-bequest-prompt-ar.json`, `contracts/fixtures.lock.json`, `api/test_offsets.py`.

## Story 16.1 (Choose and retain the estate currency)

- source_spec: `_bmad-output/implementation-artifacts/spec-16-1-choose-and-retain-the-estate-currency.md`
  summary: New UI strings for native review, in ar/en/fr (agent-written, all unreviewed): `interview.currencyLabel` (en "Estate currency"), `interview.currencyHint` (en "The amount you enter is in this currency. It is never converted."), `interview.fieldErrors.estate.currency_precision` (en "This currency does not allow that many decimal places. Change the amount or choose another currency."), `interview.fieldErrors.currency.offsets_precision` (en "A saved gift or bequest has more decimal places than this currency allows. Change those amounts first.") `interview.fieldErrors.currency.invalid_currency` (en "Choose a currency from the list."), `interview.currencyAutomatic` (en "Automatic: {label}"), `interview.currencyFit` (en "Nothing was changed. Correct the estate amount or the gift and bequest amounts first, then try again.") `interview.countryFacts.offsets.amountLabelCurrency` (en "Amount in {currency}", used when the case currency is not the legacy SAR; the existing `amountLabel` is unchanged) and `interview.countryFacts.offsets.errors.currency_precision` (en "That amount has more decimal places than the chosen currency allows."). Currency names in the chooser are Babel's, in the page Locale.
  evidence: `web/src/i18n/messages.ts`, `api/contracts/interview.json`.
- source_spec: `_bmad-output/implementation-artifacts/spec-16-1-choose-and-retain-the-estate-currency.md`
  summary: Writer-release follow-up: this release only adds the reader. `estate_currency` is in `WRITER_HELD_FEATURES`, so the chooser is off, a new case stays SAR and a save carrying another currency is refused with `unsupported_content`. A later release removes `estate_currency` from `WRITER_HELD_FEATURES` once this reader image is the active production slot and its content is recorded in `api/fixtures/snapshots/matrix.json`, with the staged rollout described in `deploy/README.md` (Read first, write later; then `SNAPSHOT_WRITE_EXTENDED=1` by a `--rotate-config` deploy whose rollback slot advertises `estate_currency`).
  evidence: `api/snapshots.py` (`WRITER_HELD_FEATURES`, `currency_active`), `deploy/README.md`, `api/test_estate_currency.py`.
  resolution: Released in code 2026-12-23 by `_bmad-output/implementation-artifacts/spec-retro-16-item-83-release-the-estate-currency-chooser.md` (commit `4c5758bb`). Still to do after the deploy: check on production that a new French case shows "Automatique" with the euro, that EGP survives save and reopen and appears in the draft PDF, and that the new slot lists `estate_currency` in `snapshot_writes_features`.
- source_spec: `_bmad-output/implementation-artifacts/spec-16-1-choose-and-retain-the-estate-currency.md`
  summary: A Basis or School change refused because it would re-default an implicit currency below the estate's or an offset's decimals returns 400 `{estate: currency_precision}` or `{currency: offsets_precision}`; the browser shows that field's message plus `currencyFit` in the existing Basis-change failure notice and leaves the case unchanged. SAR, explicit and a missing key are the same legacy Case: a chosen SAR reads, exports and saves as a Case without the key. Open follow-up (unverified): a Case pinned to a Country version that later becomes unavailable falls back to the Locale default currency (see the spec's `deferred` entry).
  evidence: `api/anonymous_case.py` (`_check_redefault`, `_read_currency`), `web/src/interview/flow.ts` (`choose`), `web/src/api/case.ts` (`currencyFault`).

## Story 16.3 (Country notice in every Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-16-3-show-the-selected-country-law-s-notice-in-every-locale.md`
  summary: Native and fiqh review wanted for the five new catalog terms `preset.{sa,eg,ma,lb,ae}.notice` in ar and fr (all `review: pending`; the en texts for eg, ma, ae and lb are the PRD's own, the ar and fr drafts are agent-written). The Saudi notice has no PRD text: all three Locales are AI-drafted and need owner review before `sa` goes live. Supplying the copy does not activate any preset.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:preset`).

## Story 16.4 (Civil-law notice)

- source_spec: `_bmad-output/implementation-artifacts/spec-16-4-explain-civil-law-limits-under-every-school-in-every-locale.md`
  summary: Native and fiqh review wanted for the new catalog term `notice.civil_law` in ar and fr (`review: pending`, AI-drafted in all three Locales). It is shown under every School and compare Basis and never under a Country Basis. UK-specific wording (UJ-4's Birmingham example) is an open content decision; the shipped text is generic advice about the applicable local civil law.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:notice.civil_law`).
- source_spec: `_bmad-output/implementation-artifacts/spec-deferred-16-1-flaky-undo-toast-obstruction-e2e.md`
  summary: The obstruction e2e test (interview.spec.ts, Story 9.11) once failed in CI at its final poll (registered obstruction ≤ the bar's box) after the toast had gone, a variant not reproduced locally in 160+ runs.
  evidence: maybe-false (if true: medium, unverified). Master CI run 50528201214 failed at that poll. Every local failure was the hovered-toast dismissal fixed by this spec. A recurrence's trace (the registered obstruction, the bar's box and the preview state) would settle it.
  resolution: Settled by the recurrence on master CI run 50636042075 (2026-12-20). The trace shows the final poll stuck in `locator.boundingBox` "waiting for locator('[data-summary-bar]')" (interview.spec.ts:2316). `bar.count()` was 1, then the bar unmounted (the preview had failed, and the page snapshot has no summary bar), and boundingBox waited until the poll timed out. This is a test race, not a product defect. Fixed by reading the bar and the variable in one `page.evaluate`.

## Story 17.2 (Jordan preset)

- source_spec: `_bmad-output/implementation-artifacts/spec-17-2-deliver-the-jordan-preset-with-statute-backed-tests.md`
  summary: Owner decision (2026-12-20): art. 290 uses the Egypt case reading, `grandfather_with_siblings = "by_siblings_present"`, not "better of" as the epic wording says. An open blocker confirms it against the Official Gazette text. The version date 2019-06-02 is the researched Official Gazette no. 5578 publication date (Refworld, an archived gazette copy), not an owner check, and an open blocker confirms the effective date. Every `checked_on` is 2026-11-16, the research digest's access date (unofficial source). `jo@2019-06-02` stays unregistered with 15 open blockers (article numbering, art. 281(c) apostate wording, art. 279(b), the art. 312 ordering, the art. 279(d) daughter's-line exclusion, class membership of arts. 301-310, mushtaraka, akdariyya and art. 325 gaps, required topics, derived fixtures, son's-line depth vocabulary, notice review). Recheck by 2027-06.
  evidence: `presets/jo/2019-06-02.toml`, `presets/jo/2019-06-02.checklist.toml`, `presets/test_jordan.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-17-2-deliver-the-jordan-preset-with-statute-backed-tests.md`
  summary: Native and fiqh review wanted for the new pending catalog terms `statute.jo_personal_status_15_2019` and `preset.jo.notice` in ar, en and fr (all three AI-drafted; no certified or court-approved claim). Supplying the copy does not activate the preset.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:statute`, `catalog:preset`).

## Story 17.3 (UAE preset)

- source_spec: `_bmad-output/implementation-artifacts/spec-17-3-deliver-the-uae-preset-with-statute-backed-tests.md`
  summary: `ae@2025-04-15` (Federal Decree-Law 41/2024) stays unregistered with 13 open blockers (effective date, official gazette text, the Maliki default under art. 1, the art. 240 mushtaraka split, the grandfather article, the art. 179 offset wording, the arts. 234-238 distant-kin order, the non-Muslim and home-country-law refusal, the Shia refusal, required topics, derived fixtures, daughter's-line depth vocabulary, statute-name review). Every `checked_on` is 2026-11-16, the research access date (unofficial translation), not an owner check. Recheck by 2027-06.
  evidence: `presets/ae/2025-04-15.toml`, `presets/ae/2025-04-15.checklist.toml`, `presets/test_uae.py`.
  resolved: `spec-uae-corrected-preset-2024-10-14.md`: `ae@2025-04-15` is superseded by `ae@2024-10-14`.
- source_spec: `_bmad-output/implementation-artifacts/spec-17-3-deliver-the-uae-preset-with-statute-backed-tests.md`
  summary: Follow-up story needed (owner decision 2026-12-20). Add a UAE religion/election question with a non-Muslim refusal, a home-country-law refusal and a Shia refusal, each with UAE-neutral copy. The only existing religion refusal text names Lebanon's 1959 law, and `sect = "sunni_only"` would serve it for `other_religion`. Until then `[settings]` stays empty and both refusals are open go-live blockers.
  evidence: `presets/ae/2025-04-15.checklist.toml` (`non-muslim-and-home-law-refusal`, `shia-refusal`).
  resolved: `spec-uae-corrected-preset-2024-10-14.md`: the `religion` and `other_law` questions.
- source_spec: `_bmad-output/implementation-artifacts/spec-17-3-deliver-the-uae-preset-with-statute-backed-tests.md`
  summary: Art. 240 mushtaraka: if the owner confirms males double, the engine needs a 2:1 mushtaraka value. The file uses equal shares (the tradition) until then.
  evidence: `presets/ae/2025-04-15.checklist.toml` (`art-240-mushtaraka-split`).
  resolved: `spec-uae-corrected-preset-2024-10-14.md`: the Arabic of art. 240 gives equal shares, so no new value is needed.
- source_spec: `_bmad-output/implementation-artifacts/spec-17-3-deliver-the-uae-preset-with-statute-backed-tests.md`
  summary: Native and fiqh review wanted for the new pending catalog term `statute.ae_personal_status_41_2024` in ar, en and fr (AI-drafted). `preset.ae.notice` already existed (16.3) and is unchanged. Supplying the copy does not activate the preset.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:statute`).

## Story 17.4 (Algeria preset)

- source_spec: `_bmad-output/implementation-artifacts/spec-17-4-deliver-the-algeria-preset-with-a-configurable-daughters-line.md`
  summary: `dz@2005-02-27` (Family Code, Law 84-11 as amended in 2005) stays unregistered with 14 open blockers (effective date, Official Journal text, the Maliki default under art. 222, decision 932349, son-line depth commentary, art. 171 excluded-if-heir and offsets, the art. 172 parent's-share condition, competing bequests, art. 167 radd and distant kin, grandfather/mushtaraka/akdariyya gaps, required topics, derived fixtures, daughter-line depth vocabulary, statute-name and notice review). Every `checked_on` is 2026-11-16, the research access date (secondary sources), not an owner check. Recheck by 2027-06.
  evidence: `presets/dz/2005-02-27.toml`, `presets/dz/2005-02-27.checklist.toml`, `presets/test_algeria.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-17-4-deliver-the-algeria-preset-with-a-configurable-daughters-line.md`
  summary: Retrieve the holding of Supreme Court decision 932349 on whether a daughter's children inherit by tanzil. `bequest_daughter_line_depth = 1` rests on the retrieved arts. 169 and 172 only, and the notice says the question is unsettled. The art. 172 condition ("did not inherit from their father or mother at least the parent's share") is not modelled.
  evidence: `presets/dz/2005-02-27.checklist.toml` (`decision-932349-daughters-line`, `art-172-inherited-from-parent-condition`).
- source_spec: `_bmad-output/implementation-artifacts/spec-17-4-deliver-the-algeria-preset-with-a-configurable-daughters-line.md`
  summary: Native and fiqh review wanted for the new pending catalog terms `statute.dz_family_code_84_11` and `preset.dz.notice` in ar, en and fr (all AI-drafted; no certified or court-approved claim). Supplying the copy does not activate the preset.
  evidence: `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (`catalog:statute`, `catalog:preset`).

## Story 18.1 (Publish a Locale pipeline)

- source_spec: `_bmad-output/implementation-artifacts/spec-18-1-publish-a-locale-through-the-registry-with-beta-label-switcher-and-discoverable-pages.md`
  summary: Native review wanted for the new pending catalog term `notice.locale_beta` in ar and fr (AI drafts; the en text is the FR-29 wording). It is the note beside the Locale Beta pill. It does not show for ar, en or fr while they are `review: reviewed`.
  evidence: `i18n/terms/{ar,en,fr}.json`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-1-publish-a-locale-through-the-registry-with-beta-label-switcher-and-discoverable-pages.md`
  summary: Server-side fallback text (PDF, email) falls back to English through `i18n.term` and gettext with no per-string `lang="en"` marking, because PDF and email have no per-string lang plumbing. Add it when a Locale first publishes with a gap.
  evidence: `i18n/__init__.py` (`term`), `reports/templates/reports/draft.html`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-1-publish-a-locale-through-the-registry-with-beta-label-switcher-and-discoverable-pages.md`
  summary: Native wording of the `basis.beta` pill ("Beta") per Locale is still an AI draft in every Locale; each new Locale needs a native check of the pill word.
  evidence: `i18n/terms/{ar,en,fr}.json` (`basis.beta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-18-1-publish-a-locale-through-the-registry-with-beta-label-switcher-and-discoverable-pages.md`
  summary: `validateCatalogs` rejects Arabic script in any non-`ar` catalog, which would block an Urdu (`ur`) catalog. Story 18.2 must make that check direction- or script-aware. The RTL fixture `qab` therefore carries Latin test text.
  evidence: `web/src/i18n/validate.ts` (`ARABIC_SCRIPT` check), `web/src/i18n/fixtures/terms/qab.json`.

## Story 18.2 (Urdu Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: Native Urdu review of all AI-drafted Urdu text: the term catalog, web messages, public pages, the `.po` (server messages, emails, PDF labels). The Urdu `ur` Locale is published with `review: "pending"` and every term `review: "pending"`. Wording outside the owner-confirmed fiqh terms (proof steps, refusals, statute names, Quran references, notices, `.po` terms such as جدہ, قیراط, عاد اعظم, اکدریہ, مشترکہ) was drafted by the model.
  evidence: `i18n/terms/ur.json`, `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts`, `locale/ur/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: Owner confirmation of the Urdu fiqh terms was recorded on 2026-12-20 in the build-auto result for Story 18.2 (relationship terms, وصیتِ واجبہ, رد, the School names and the agreement line). It is deliberately not entered in `i18n/copy-review.json` and no Locale or term is marked reviewed.
  evidence: `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-2-use-mawareeth-in-urdu-right-to-left.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: Native wording of the Urdu `basis.beta` pill. "Beta" is written تجرباتی (experimental) because بیٹا is also the Urdu word for "son"; a native speaker should confirm the pill word. The same word is used for `countryLawBeta` and `notice.country_beta`.
  evidence: `i18n/terms/ur.json` (`basis.beta`), `web/src/i18n/messages.ts` (`countryLawBeta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: Server-side `lang="en"` marking beyond relationship labels stays open (from 18.1). Story 18.2 marks only the presented relationship label (`translated.lang`) with the Locale it was read from; PDF and email fallback text still carries no per-string `lang`. No Urdu key can fall back, because the validator makes every `ur` key mandatory.
  evidence: `i18n/__init__.py` (`term_with_locale`), `presentation/present.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: The Interview add buttons and heirs list show the Urdu relationship term only; the Arabic original is shown beside it in the Share preview, Full results and the draft PDF (the PDF now lists it for every Locale). Decide whether the Interview should show it too.
  evidence: `web/src/app/[locale]/interview/add-relatives.tsx`, `web/src/app/[locale]/interview/relationship-text.tsx`, `reports/templates/reports/draft.html`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-2-use-mawareeth-in-urdu-right-to-left.md`
  summary: The Urdu draft PDF could not be generated on the dev machine (WeasyPrint native libraries unavailable, no Noto fonts); the PDF-bytes test and `uv run python -m i18n.glyphs` need a CI run to confirm. The `django.mo` for `ur` was written by a stand-in script because GNU gettext is not installed; regenerate it with `compilemessages -l ur` where gettext exists.
  evidence: `reports/tests.py` (`UrduReportTests`), `locale/ur/LC_MESSAGES/django.mo`.

## Story 18.3 (Hindi Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: Native Hindi review of all AI-drafted Hindi text: the term catalog, web messages, public pages, the `.po` (server messages, emails, PDF labels). The Hindi `hi` Locale is published with `review: "pending"` and every term `review: "pending"`. Wording outside the owner-confirmed fiqh terms (proof steps, refusals, statute names, Quran references, notices, `.po` terms such as तमासुल, कीरात, जामिआ, औल, मुश्तरका, अकदरिय्या, असबा) was drafted by the model.
  evidence: `i18n/terms/hi.json`, `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts`, `locale/hi/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: Owner confirmation of the Hindi fiqh terms was recorded on 2026-12-20 in the build-auto result for Story 18.3 (the Proposed Hindi column: relationship terms, अनिवार्य वसीयत, शेष-वापसी, the School names, मसलक and the agreement line). It is deliberately not entered in `i18n/copy-review.json` and no Locale or term is marked reviewed.
  evidence: `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-3-use-mawareeth-in-hindi.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: Native wording of the Hindi `basis.beta` pill. "Beta" is written बीटा (a transliteration); a native speaker should confirm the pill word. The same word is used for `countryLawBeta` and `notice.country_beta`.
  evidence: `i18n/terms/hi.json` (`basis.beta`), `web/src/i18n/messages.ts` (`countryLawBeta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: The Hindi screen and PDF font stack was taken as the recommended default (Q2 was not answered separately by the owner): Noto Sans Devanagari first, then Nirmala UI, Kohinoor Devanagari, Mangal on screen, and `["Noto Sans Devanagari", "Noto Sans", "Noto Naskh Arabic"]` in the PDF. Naskh stays in the PDF stack for the Arabic term beside each relationship. No web font. Confirm or change.
  evidence: `web/src/app/[locale]/globals.css`, `i18n/locales.json`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: The Hindi draft PDF could not be generated on the dev machine (WeasyPrint native libraries unavailable, no Noto fonts); the PDF-bytes and text-extraction tests, the conjunct and matra shaping check, and `uv run python -m i18n.glyphs` need a CI run to confirm. The `django.mo` for `hi` was written with Babel because GNU gettext is not installed; regenerate it with `compilemessages -l hi` where gettext exists.
  evidence: `reports/tests.py` (`HindiReportTests`), `locale/hi/LC_MESSAGES/django.mo`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-3-use-mawareeth-in-hindi.md`
  summary: Deferrals from 18.2 that also touch Hindi stay open: the Interview add buttons and rows show no Arabic term, the PDF proof summary shows no Arabic term, and the PDF watermark is the English word DRAFT. The legacy terms and privacy paragraphs in the `.po` were translated faithfully from the old English boilerplate and need the same native review.
  evidence: `web/src/app/[locale]/interview/relationship-text.tsx`, `reports/templates/reports/draft.html`, `locale/hi/LC_MESSAGES/django.po`.

## Story 18.4 (Indonesian and Malay Locales)

- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: Native Indonesian and Malay review of all AI-drafted text: the term catalogs, web messages, public pages, the `.po` files (server messages, emails, PDF labels). `id` and `ms` are published with `review: "pending"` and every term `review: "pending"`. Wording outside the owner-confirmed fiqh terms (proof steps, refusals, statute names, Quran references, notices, `.po` terms such as awl, tamasul, jamiah, musytarakah, akdariyah, and the `ms` terms `Lebihan` and `Gabungan pengiraan` for the Awl and radd-union table columns) was drafted by the model.
  evidence: `i18n/terms/id.json`, `i18n/terms/ms.json`, `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts`, `locale/id/LC_MESSAGES/django.po`, `locale/ms/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: Owner confirmation of the Indonesian and Malay fiqh terms was recorded on 2026-12-21 in the build-auto result for Story 18.4 (the Q1 tables: relationship terms, Wasiat wajibah, Radd, the School names, Mazhab, the agreement lines, and the deliberate id/ms general wording of ahli waris and waris, pewaris and si mati, harta warisan and harta pusaka, bagian and bahagian, utang and hutang). It is deliberately not entered in `i18n/copy-review.json` and no Locale or term is marked reviewed.
  evidence: `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-4-use-mawareeth-in-indonesian-and-malay.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: Native wording of the `basis.beta` pill in each Locale. "Beta" is kept as the Latin word "Beta" in both Indonesian and Malay (the same word is used for `countryLawBeta` and `notice.country_beta`). A native speaker should confirm the pill word.
  evidence: `i18n/terms/id.json`, `i18n/terms/ms.json` (`basis.beta`), `web/src/i18n/messages.ts` (`countryLawBeta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: In Indonesia, KHI art. 209 uses the name wasiat wajibah for a bequest to adopted children and adoptive parents. Mawareeth uses it, as the direct form of the Obligatory bequest, for the descendants of a child who died before or with the deceased. The Indonesian explanatory texts (`bequest.step.eligibility`, `bequest.beneficiary_note`, the About and FAQ text) say who receives it. A native review should decide whether the name is clear enough, or whether the descriptive label "Wasiat wajibah untuk cucu" is better.
  evidence: `i18n/terms/id.json`, `web/src/i18n/public-pages.ts`, `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-4-use-mawareeth-in-indonesian-and-malay.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: The existing "every locale has its own interview text" test (`web/src/api/case.test.ts`) required every pair of Locales to differ on every interview string. Indonesian and Malay share short common words ("Ya", "Tidak", "Batal", "Pasangan", "Tutup"), and English, Indonesian and Malay share the proper names Hanafi, Maliki, Hanbali, Sunni and Beta. The test now skips the id/ms pair and the en/id and en/ms matches on those proper names, and asserts that fewer than a quarter of the id and ms interview strings are identical. Distinctness of the confirmed terms is asserted in `web/src/i18n/locale-distinct.test.ts`.
  evidence: `web/src/api/case.test.ts`, `web/src/i18n/locale-distinct.test.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-4-use-mawareeth-in-indonesian-and-malay.md`
  summary: The Indonesian and Malay draft PDFs could not be generated on the dev machine (WeasyPrint native libraries unavailable, no Noto fonts); the PDF-bytes and text-extraction tests and `uv run python -m i18n.glyphs` need a CI run to confirm. The `django.mo` files for `id` and `ms` were written with Babel because GNU gettext is not installed. Deferrals from 18.2 and 18.3 that also touch these Locales stay open: no Arabic term on Interview buttons and rows, no Arabic term in the PDF proof summary, the English DRAFT watermark, and fixed-height tree cards at 200% zoom (these relationship labels are up to 47 characters).
  evidence: `reports/tests.py` (`IndonesianReportTests`, `MalayReportTests`), `locale/id/LC_MESSAGES/django.mo`, `locale/ms/LC_MESSAGES/django.mo`.

## Story 18.5 (Turkish Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: Native Turkish review of all AI-drafted Turkish text: the term catalog, web messages, public pages, the `.po` (server messages, emails, PDF labels). The Turkish `tr` Locale is published with `review: "pending"` and every term `review: "pending"`. Wording outside the owner-confirmed fiqh terms (proof steps, refusals, statute names, Quran references, notices, the legal pages and the `.po` mathematical terms such as Tamathul, Tawafuq, Tabayun and "birleşik payda") is AI-drafted general Turkish with formal address (siz), and the classical ferâiz words (asabe, câmia, ekderiyye, müşterake) were deliberately not used because the owner table does not confirm them.
  evidence: `i18n/terms/tr.json`, `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts`, `locale/tr/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: Owner confirmation of the Turkish fiqh terms was recorded on 2026-12-22 in the build-auto result for Story 18.5 (the Proposed column of both tables: relationship terms, Vacip vasiyet, Redd, Avl, the School names Hanefi, Maliki, Şafii, Hanbeli and Caferi, Mezhep, the agreement line, and the general words mirasçı, miras bırakan, tereke, pay and borçlar). It is deliberately not entered in `i18n/copy-review.json` and no Locale or term is marked reviewed.
  evidence: `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-5-use-mawareeth-in-turkish.md`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: Native wording of the Turkish `basis.beta` pill. "Beta" is kept as the Latin word "Beta" (the same word is used for `countryLawBeta` and `notice.country_beta`). A native speaker should confirm the pill word.
  evidence: `i18n/terms/tr.json` (`basis.beta`), `web/src/i18n/messages.ts` (`countryLawBeta`).
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: "Karı" is the owner-confirmed term for the wife (and "Koca" for the husband). It is the classical pair word (karı-koca) but can sound blunt in modern speech; a native speaker should say whether the neutral alternative (Kadın eş, Erkek eş) reads better on screen and in the PDF. The error texts that name the wife use it, so a change touches `i18n/terms/tr.json`, `web/src/i18n/messages.ts` and the `.po`.
  evidence: `i18n/terms/tr.json` (`relationship.wife`), `web/src/i18n/messages.ts` (`fieldErrors.gender.has_wife`), `locale/tr/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: Turkish civil law has no obligatory bequest, so "Vacip vasiyet" is a fiqh-only term. The Turkish explanatory texts (`bequest.step.eligibility`, `bequest.beneficiary_note`, `bequest.steps_heading`, `notice.obligatory_bequest_prompt`, the About limits text and the FAQ answer on fatwa and legal advice) say it goes to the descendants of a child who died before or with the deceased and that it is a fiqh rule, not part of Turkish civil law. A native speaker, ideally one who knows Turkish inheritance practice, should confirm that wording.
  evidence: `i18n/terms/tr.json`, `web/src/i18n/public-pages.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: The existing "every locale has its own interview text" test (`web/src/api/case.test.ts`) gains one exemption: Turkish shares the proper names "Maliki" and "Beta" with English, Indonesian and Malay (its Hanefi, Hanbeli and Sünni differ). The exemption is checked by pair as a set, so the order of Locales does not matter. Deferrals from 18.2 to 18.4 that also touch Turkish stay open: the Interview add buttons and rows show no Arabic term, the PDF proof summary shows no Arabic term, the PDF watermark is the English word DRAFT, and the tree cards have a fixed height (long Turkish labels such as "Anne-baba bir erkek kardeşin oğlu" make this more likely to matter).
  evidence: `web/src/api/case.test.ts`, `web/src/app/[locale]/interview/relationship-text.tsx`, `reports/templates/reports/draft.html`.
- source_spec: `_bmad-output/implementation-artifacts/spec-18-5-use-mawareeth-in-turkish.md`
  summary: The Turkish draft PDF could not be generated on the dev machine if WeasyPrint native libraries or the Noto fonts are unavailable; the PDF-bytes and text-extraction tests (which check İ ı ğ ş ö ü ç survive) and `uv run python -m i18n.glyphs` then need a CI run to confirm. The `django.mo` for `tr` was written with Babel because GNU gettext is not installed; regenerate it with `compilemessages -l tr` where gettext exists.
  evidence: `reports/tests.py` (`TurkishReportTests`), `locale/tr/LC_MESSAGES/django.mo`.
- source_spec: `_bmad-output/implementation-artifacts/spec-jo-corrected-preset-2019-07-02.md`
  summary: Before a second preset uses `applies_from`: tie the `died_before_law` answer to its date. The stored yes/no survives a change of country or version, so a law with another date would reuse it and could show shares without asking. The interview can also keep the old question on screen until the new preview loads. Consider requiring a citation for `applies_from` in the gate.
  evidence: `engine/facts.py` `valid_answer`, `api/anonymous_case.py` `set_basis`, `web/src/app/[locale]/interview/share-preview.tsx`, `presets/registry.py` `citation_problems`. A test fails when two presets declare different dates.
  resolved: `spec-algeria-date-of-death-tied-to-its-law.md` drops the answer when the date changes, checks the date each answer names, and hides questions kept from another basis; the gate requires a citation for `applies_from`.
- source_spec: `_bmad-output/implementation-artifacts/spec-jo-corrected-preset-2019-07-02.md`
  summary: The interview's blocked labels and placement flags use a country's default School, not its own rules, so they can disagree with the result. In Jordan, a daughter's son beside a wife is not labelled as blocked, though the result gives him nothing. Affects every country.
  evidence: `api/heir_rules.py` `blocked_relationships`, `api/anonymous_case.py` `case_school` and `_describe`.
- source_spec: `_bmad-output/implementation-artifacts/spec-jo-corrected-preset-2019-07-02.md`
  summary: Approved by the owner on 2026-12-24 as a separate change, to do before registering Jordan: a distant relative shut out by a spouse shows the default School as the source. For Jordan that names Hanafi, which would let the relative inherit; the real source is art. 301. A fix changes the sources shown for countries that are already live.
  evidence: `presentation/citations.py` `used_keys` returns no key for `blocked_by = "heirs"`.
  resolved: `spec-distant-kin-source-line-and-sa-version.md` cites the country's `distant_kin` source for `heirs` (shut out by a spouse or by nearer heirs) in every country. `sa@2025-02-21` cites arts. 234-236 and is not registered.
- source_spec: `_bmad-output/implementation-artifacts/spec-jo-corrected-preset-2019-07-02.md`
  summary: The rollback gate compares features, not individual question codes, so it cannot see that an older image rejects a saved case holding a new question.
  evidence: `api/snapshots.py` `FEATURES` and `mawareeth/release_gates.py` `rollback`; the child questions added for Morocco have the same gap.
- source_spec: none
  summary: Algeria step 2 of 4: tie the `died_before_law` answer to its `applies_from` date, so Algeria can ask about 14 June 1984 while Jordan asks about 2 July 2019.
  evidence: Split from the Algeria engine work on 2026-12-24 at the owner's choice. `_bmad-output/implementation-artifacts/dz-go-live-review-sheet.md` item 2; the earlier entry from `spec-jo-corrected-preset-2019-07-02.md` names the files.
  resolved: `spec-algeria-date-of-death-tied-to-its-law.md`. Algeria's date itself is added in step 4.
- source_spec: none
  summary: Algeria step 3 of 4: ask, for each dead child, whether that child's own children already inherited from that parent at least the parent's share (art. 172). Yes means no tanzil; less or nothing means full tanzil.
  evidence: Split from the Algeria engine work on 2026-12-24 at the owner's choice. `_bmad-output/implementation-artifacts/dz-go-live-review-sheet.md` item 16.
  resolved: `spec-algeria-art-172-already-inherited.md` adds the optional rule `bequest_excluded_if_inherited = "at_least_share"`. No version file sets it yet: step 4 does.
- source_spec: none
  summary: Algeria step 4 of 4: add the version file dated 2005-06-22 with the corrected values and citations, rewrite the Algeria tests, and update the notice and `presets/README.md`. Registration is separate and needs the owner's checks. The new version must set `bequest_excluded_if_inherited = "at_least_share"` and cite art. 172 for it, and the step needs a rollback warning: an older release can't read a saved case that holds the `child_already_inherited` answer.
  evidence: Split from the Algeria engine work on 2026-12-24 at the owner's choice. `_bmad-output/implementation-artifacts/dz-go-live-review-sheet.md`, "After your decisions".
  resolved: `spec-algeria-corrected-preset-2005-06-22.md` adds `presets/dz/2005-06-22.toml`, not registered.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-corrected-preset-2005-06-22.md`
  summary: Registering `dz@2005-06-22` still needs: the owner to read arts. 126-183, 221 and 222 in Official Journal no. 24 of 1984 and close `official-journal-text`; an owner check on every cited key and required topic; the capacity check on both server slots; the two "Fix before Algeria launches" items (the "same class" wording and the unnamed dead children); native review of the Arabic notice and the other translations; `registered = true`. Once live, never roll back past #153 (an older release cannot read the art. 172 answer). Epic 14 retro item 58 and Epic 15 retro item 78 are still marked open and need a status update.
  evidence: `presets/dz/2005-06-22.checklist.toml`; review sheet, "After your decisions".
  update: registered on 2026-12-30 after the owner's gazette reading; each deploy runs the capacity check on the candidate slot. The native review is still open; the two "Fix before Algeria launches" items were resolved by `spec-algeria-launch-wording-fixes.md`, and `sprint-status.yaml` already marks both retro items done.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-first-class-distant-kin.md`
  summary: UAE art. 1 also names no School (only Islamic Sharia), but the app shows the sentence saying the article refers gaps to the default School.
  evidence: `presentation/citations.py` `_NO_SCHOOL_STATUTES` has no `ae_personal_status_41_2024`; `presets/ae/2025-04-15.toml` `gap_provision`; `presets/README.md` UAE section.
  resolved: `spec-uae-corrected-preset-2024-10-14.md`: the UAE has its own gap sentence.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-first-class-distant-kin.md`
  summary: Fix before Algeria launches: the proof says "Blocked by a nearer distant relative of the same class" even when the nearer relative is in another class, which is the usual case under the ranked-class rules. Existing text; it also affects the countries that already use those rules.
  evidence: `proof.blocked_by.nearer_distant_kin` in `i18n/terms/*.json`; `engine/single.py` uses the one reason for both cases.
  resolved: `spec-algeria-launch-wording-fixes.md`: the text no longer names a class, in all 8 languages.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-first-class-distant-kin.md`
  summary: `test_matrix_and_determinism` allows 1 second of wall time and fails now and then on a busy machine. Not caused by the Algeria work: the commit before it also failed one of three solo runs (1.017 s).
  evidence: `calc/tests.py` `ManasikhatTests.test_matrix_and_determinism`.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-date-of-death-tied-to-its-law.md`
  summary: After a switch between countries, the old result kept on screen while the new one loads can still offer the previous country's newer version; pressing it would switch the case back to that country.
  evidence: `web/src/app/[locale]/interview/share-preview.tsx` builds `offer` from the kept preview without checking `sameBasis`, unlike the notices beside it. It needs a country with a newer version available.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-art-172-already-inherited.md`
  summary: Fix before Algeria launches: two dead children entered without names are both labelled "Son" (or "Daughter") in the questions about them, so a visitor cannot tell which one a question is about. Morocco and Jordan are affected too.
  evidence: `web/src/interview/bequest.ts` `bequestLabels` falls back to the bare relationship for a person with no row; `rowLabels` numbers them but returns labels for rows only.
  resolved: `spec-algeria-launch-wording-fixes.md`: an unnamed dead child takes the family tree's number.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-art-172-already-inherited.md`
  summary: The Obligatory-bequest prompt can offer a country's law when the grandchild would receive only a voluntary bequest under it, because a gift already covers the obligatory part.
  evidence: `engine/queries.py` `_qualifies` counts any positive `bequest` allocation. The review reproduced it with an estate of 1,200, a gift of 400 and a will of 100.
- source_spec: `_bmad-output/implementation-artifacts/spec-algeria-launch-wording-fixes.md`
  summary: The PDF report shows every unnamed relative by relationship alone, so two unnamed sons are both "Son" there, while the screen shows "Son 1" and "Son 2". It affects every law, not only Algeria.
  evidence: `reports/report.py` `own` and `named` fall back to `relationship.<id>` with no number.

## UAE corrected preset 2024-10-14

- source_spec: `_bmad-output/implementation-artifacts/spec-uae-corrected-preset-2024-10-14.md`
  summary: Registering `ae@2024-10-14` still needs: the capacity check on both server slots; native review of the notice, questions, refusals and reasons (all AI drafts); `registered = true`. Once live, never roll back past the release that added the `religion` and `other_law` questions.
  evidence: `presets/ae/2024-10-14.checklist.toml`; `_bmad-output/implementation-artifacts/ae-go-live-review-sheet.md`.
  update: registered on 2026-12-26 on the owner's instruction; each deploy runs the capacity check on the candidate slot. The native review is still open.
- source_spec: `_bmad-output/implementation-artifacts/spec-uae-corrected-preset-2024-10-14.md`
  summary: Under the UAE preset the app cannot enter the mother of the paternal grandfather (art. 216), a sister's children, a brother's daughters, an uncle's daughters, a son's daughter's children, or deeper lines in a bequest. With distant kin sharing by side, one relative left out changes everyone's share; the decided notice only says not every distant relative can be entered.
  evidence: review sheet items 5, 11 and 13; `preset.ae.notice`.

- source_spec: `_bmad-output/implementation-artifacts/spec-uae-corrected-preset-2024-10-14.md`
  summary: The rollback gate cannot tell an image that reads the `religion` and `other_law` questions from one that does not, because `FEATURES` lists only `answers`.
  evidence: `api/snapshots.py` and `mawareeth/release_gates.py` compare feature names. An older image drops an unknown question and then refuses the saved case. The same was true of the art. 172 question (#153). Until this is fixed, the rollback rule in `presets/README.md` is the only guard. The API also stores these questions from a hand-made request before the UAE is registered.

- source_spec: `_bmad-output/implementation-artifacts/spec-uae-corrected-preset-2024-10-14.md`
  summary: A shared or received case sends the recipient's browser the deceased's `religion` answer, although the page does not show it.
  evidence: The share and invitation responses include the case's `answers` and the preview's `country_facts`. Lebanon's `sect` answer already travels this way. Decide whether recipients need them.

- source_spec: `_bmad-output/implementation-artifacts/spec-uae-corrected-preset-2024-10-14.md`
  summary: When two rules cite the same article, an heir's proof shows the same source line twice (art. 239 in the UAE akdariyya).
  evidence: `presentation/citations.py` `sources_of` gives one source per rule key, and the web and PDF print each one. The bequest rules already repeat an article this way in other Countries.

## Lebanon corrected preset 2025-05-01

- source_spec: `_bmad-output/implementation-artifacts/lb-go-live-review-sheet.md`
  summary: Registering `lb@2025-05-01` still needs: the capacity check on both server slots; native review of the notice, questions, refusal and statute name (all AI drafts); `registered = true`. Once live, never roll back past the release that added the `other_law` question.
  evidence: `presets/lb/2025-05-01.checklist.toml`.
  update: registered on 2026-12-26 on the owner's instruction; each deploy runs the capacity check on the candidate slot. The native review is still open.
- source_spec: `_bmad-output/implementation-artifacts/lb-go-live-review-sheet.md`
  summary: The app cannot enter the third class of distant kin (sisters' children, brothers' daughters, maternal brothers' sons). They come before aunts and uncles, so leaving one out gives an aunt or uncle the whole estate wrongly. Only the notice says so.
  evidence: Decision 13/2025 arts. 443 and 446; review sheet item 11. Egypt's `ranked_classes` has the same limit.
- source_spec: `_bmad-output/implementation-artifacts/lb-go-live-review-sheet.md`
  summary: Later improvements the owner did not choose for launch: show a lone spouse's own share and say where the rest goes; leave a barred heir of another religion out and divide the rest; calculate miri land shares.
  evidence: review sheet items 10, 16 and 21.
- source_spec: `_bmad-output/implementation-artifacts/lb-go-live-review-sheet.md`
  summary: Not confirmed by the research: whether Decision 60 L.R./1936 (change of community) applies to Muslims, the text of the 1917 Ottoman law, and any court judgment on a lone spouse or a convert's estate.
  evidence: review sheet items 4, 10 and 15. Ask a Lebanese lawyer first about these and about miri land.

## Epic 14 and 16 retro fixes (items 55, 56, 66 and 82)

- source_spec: `_bmad-output/implementation-artifacts/epic-14-retro-2026-12-10.md`
  summary: Native review wanted for four new reasons that name no School (`father_blocks_his_mother`, `grandfather_blocks_siblings`, `no_mushtaraka`, `grandfather_shares_with_all_siblings`), in all 8 languages. Each is the existing sentence without its School prefix, not a new translation.
  evidence: `proof.school_rule_statute.*` in `i18n/terms/*.json`; `presentation/citations.py` `_STATUTE_REASONS`.
- source_spec: `_bmad-output/implementation-artifacts/spec-20-1-calculate-a-family-through-the-public-endpoint.md`
  summary: A family where one person's relationships contradict each other across estates can be calculated.
  evidence: Medium, unverified. Two sons of the Deceased, one of whom is also listed as the other's son in a later estate, gets shares from the public endpoint. To settle it, enter the same family in the web Interview and decide whether the engine should refuse it.

## Story 20.3: keyless use limit

- source_spec: `_bmad-output/implementation-artifacts/spec-20-3-limit-keyless-use-fairly-and-explain-the-limit.md`
  summary: Native review wanted for the new Contact text `contact.requestApiKey` in the 7 Locales other than English (ar, fr, ur, hi, id, ms, tr).
  evidence: `web/src/i18n/messages.ts`.

## Story 20.4

- source_spec: `_bmad-output/implementation-artifacts/spec-20-4-link-every-result-to-a-prefilled-interview.md`
  summary: Request native review of the new `prefill.*` strings (the confirm page, the replace question and the expired state) in all 8 Locales.
  evidence: The strings in `web/src/i18n/messages.ts` were drafted without native review; the English is the source text.

- source_spec: `_bmad-output/implementation-artifacts/spec-20-4-link-every-result-to-a-prefilled-interview.md`
  summary: Update the privacy text, which still lists prefilled links as planned.
  evidence: Story 20.4 stores a name-free family and Basis for up to 7 days behind a hashed token; the story excluded changes to the privacy text.
  resolution: Done on 2026-12-28: the privacy text describes prefilled links as it works now, in all 8 Locales. Native and owner review of the new text is still open.

## Story 20.6

- source_spec: `_bmad-output/implementation-artifacts/spec-20-6-issue-meter-and-revoke-billable-api-keys.md`
  summary: Native review wanted for the new server text "API key revoked." in the 7 Locales other than English (ar, fr, ur, hi, id, ms, tr).
  evidence: ar "تم إلغاء مفتاح API."; fr "Clé API révoquée."; ur "API کلید منسوخ کر دی گئی ہے۔"; hi "API कुंजी रद्द कर दी गई है।"; id "Kunci API telah dicabut."; ms "Kunci API telah dibatalkan."; tr "API anahtarı iptal edildi." (`locale/*/LC_MESSAGES/django.po`), drafted without native review.

## Story 20.7

- source_spec: `_bmad-output/implementation-artifacts/spec-20-7-explain-the-api-mcp-setup-and-terms-on-one-page.md`
  summary: Native review wanted for the new API page text (`api.*` in `public-pages.ts`), the footer link (`footer.api`) and `contact.apiPageLink` in the 7 Locales other than English (ar, fr, ur, hi, id, ms, tr).
  evidence: `web/src/i18n/public-pages.ts` and `web/src/i18n/messages.ts`, drafted without native review; the English is the source text and the page's terms of use are part of it.
- source_spec: `_bmad-output/implementation-artifacts/spec-20-7-explain-the-api-mcp-setup-and-terms-on-one-page.md`
  summary: Owner choice whether `/{locale}/api/` should be indexable and listed in `sitemap.xml` and `llms.txt`.
  evidence: The page is `noindex`, as every page outside the landing, about, terms and privacy pages; assistants and developers cannot find it through search.
- source_spec: `_bmad-output/implementation-artifacts/spec-20-7-explain-the-api-mcp-setup-and-terms-on-one-page.md`
  summary: Update the privacy text, which still lists an API as planned.
  evidence: The `privacy` blocks of `web/src/i18n/public-pages.ts` ("Planned features"); the story excluded changes to existing translated strings.
  resolution: Done on 2026-12-28: the privacy text describes the API as it works now, in all 8 Locales. Native and owner review of the new text is still open.

## Story 20.5 follow-up: older MCP clients

- source_spec: `_bmad-output/implementation-artifacts/spec-20-5-serve-older-mcp-clients.md`
  summary: Native review wanted for the changed API page sentence that names the MCP protocol revisions (`api.mcpProtocol` in `public-pages.ts`) in the 7 Locales other than English (ar, fr, ur, hi, id, ms, tr).
  evidence: `web/src/i18n/public-pages.ts`, drafted without native review; the English is "Transport: Streamable HTTP. Protocol revisions: {revisions}."

## Story 19.1 (German Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-19-1-publish-mawareeth-in-german.md`
  summary: Native German review of all AI-drafted German text: the term catalog, web messages, public pages and the `.po` (server messages, emails, PDF labels). The `de` Locale is published with `review: "pending"` and every term `review: "pending"`. The owner confirmed only the fiqh terms (2026-12-29); all other wording is AI-drafted general German with formal address (Sie).
  evidence: `i18n/terms/de.json`, `web/src/i18n/locales/de.messages.ts`, `web/src/i18n/locales/de.public.ts`, `locale/de/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-1-publish-mawareeth-in-german.md`
  summary: The German draft PDF's real-render tests (text extraction, widest table) and `uv run python -m i18n.glyphs` need a CI run, because WeasyPrint's native libraries and the Noto fonts are not installed on the dev machine. The `django.mo` for `de` was written with Babel because GNU gettext is not installed.
  evidence: `reports/tests.py` (`GermanReportTests`), `locale/de/LC_MESSAGES/django.mo`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-1-publish-mawareeth-in-german.md`
  summary: The browser test for rounding serves the English presented result under every Locale, so a wrong rounding text in another language would pass. Add a rounding case to the per-Locale fixtures and their drift tests.
  evidence: `web/e2e/results.spec.ts` (rounding loop), `api/contracts/preview-presented-fixtures.json`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-1-publish-mawareeth-in-german.md`
  summary: No test compares each public page's title, description and Open Graph text with the catalog of its own Locale.
  evidence: `web/src/app/[locale]/landing.test.tsx`, `web/src/seo/seo.test.ts`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-1-publish-mawareeth-in-german.md`
  summary: Owner text decision: the About and Terms pages still say that Mawareeth is in Arabic, English and French. This was already outdated before Epic 19.
  evidence: `web/src/i18n/locales/*.public.ts`.
  resolution: Resolved 2026-12-30 at the owner's request. Both sentences now speak of the site's languages without naming them, in all 12 Locales. The new wording is AI-drafted and part of the pending native review.

## Story 19.2 (Spanish Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-19-2-publish-mawareeth-in-spanish.md`
  summary: Native Spanish review of all AI-drafted Spanish text: the term catalog, web messages, public pages and the `.po` (server messages, emails, PDF labels). The `es` Locale is published with `review: "pending"` and every term `review: "pending"`. The owner confirmed only the fiqh terms (2026-12-29); all other wording is AI-drafted neutral Spanish with formal address (usted).
  evidence: `i18n/terms/es.json`, `web/src/i18n/locales/es.messages.ts`, `web/src/i18n/locales/es.public.ts`, `locale/es/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-2-publish-mawareeth-in-spanish.md`
  summary: The Spanish draft PDF's real-render tests (text extraction, widest table) and `uv run python -m i18n.glyphs` need a CI run, because WeasyPrint's native libraries and the Noto fonts are not installed on the dev machine. The `django.mo` for `es` was written with Babel because GNU gettext is not installed.
  evidence: `reports/tests.py` (`SpanishReportTests`), `i18n/glyphs.py` (`TYPED_CHARACTERS`), `locale/es/LC_MESSAGES/django.mo`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-2-publish-mawareeth-in-spanish.md`
  summary: The heading of the arithmetic relation between two deaths in the draft PDF ("Relation": equality, common factor, coprime) is translated as kinship in Arabic, Urdu, Hindi and Turkish, and with the same word as kinship in Indonesian and Malay. Corrected for German and Spanish in 19.2; the older translations need a native decision.
  evidence: `reports/templates/reports/draft.html` (`<dl class="combination">`), msgid "Relation" in `locale/{ar,ur,hi,tr,id,ms}/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-2-publish-mawareeth-in-spanish.md`
  summary: The planning text expects Spanish to leave four-digit amounts ungrouped (1234,50 €). Babel prints 1.234,50 €, and the tests follow Babel.
  evidence: `reports/tests.py` (`SpanishReportTests.test_a_four_digit_amount_is_printed_as_babel_writes_it`).

## Story 19.3 (Italian Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-19-3-publish-mawareeth-in-italian.md`
  summary: Native Italian review of all AI-drafted Italian text: the term catalog, web messages, public pages and the `.po` (server messages, emails, PDF labels). The `it` Locale is published with `review: "pending"` and every term `review: "pending"`. The owner confirmed only the fiqh terms (2026-12-29); all other wording is AI-drafted Italian with formal address (Lei). Check in particular the three obligatory-bequest texts that say "nipote in linea discendente" for grandchild.
  evidence: `i18n/terms/it.json`, `web/src/i18n/locales/it.messages.ts`, `web/src/i18n/locales/it.public.ts`, `locale/it/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-3-publish-mawareeth-in-italian.md`
  summary: The Italian draft PDF's real-render tests (text extraction, widest table) and `uv run python -m i18n.glyphs` need a CI run, because WeasyPrint's native libraries and the Noto fonts are not installed on the dev machine. The `django.mo` for `it` was written with Babel because GNU gettext is not installed.
  evidence: `reports/tests.py` (`ItalianReportTests`), `i18n/glyphs.py` (`TYPED_CHARACTERS`), `locale/it/LC_MESSAGES/django.mo`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-3-publish-mawareeth-in-italian.md`
  summary: `check-export` reports the wrong version for every page when its git lookup takes more than 5 seconds, because the timeout is treated as "no tags". The same rule in Django's settings can show the wrong version in development. Tell a timeout apart from a repository without tags.
  evidence: `web/scripts/app-version.mjs` (`gitReleaseTags`), `mawareeth/settings.py`; seen twice on 2026-12-30 right after a build.

## Story 19.4 (Simplified Chinese Locale)

- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: Native Simplified Chinese review of all AI-drafted Chinese text: the term catalog, web messages, public pages and the `.po` files (server messages, emails, PDF labels). The `zh` Locale is published with `review: "pending"` and every term `review: "pending"`. The owner confirmed only the fiqh terms (2026-12-29); all other wording is AI-drafted, with formal address (您).
  evidence: `i18n/terms/zh.json`, `web/src/i18n/locales/zh.messages.ts`, `web/src/i18n/locales/zh.public.ts`, `locale/zh/LC_MESSAGES/django.po`, `locale/zh_Hans/LC_MESSAGES/django.po`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: The Chinese draft PDF's real-render tests (text extraction, widest table) and `uv run python -m i18n.glyphs` need a CI run, because WeasyPrint's native libraries and the Noto fonts are not installed on the dev machine.
  evidence: `reports/tests.py` (`ChineseReportTests`), `i18n/glyphs.py` (`TYPED_CHARACTERS`), `.github/workflows/django.yml`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: Django's `zh_Hans` catalog does not translate the current minimum-password-length message, so `locale/zh_Hans` supplies it. Remove it when Django ships the translation. A Django upgrade can also leave other new messages in English under `zh`.
  evidence: `locale/zh_Hans/LC_MESSAGES/django.po`, `mawareeth/django_messages.py` (patches Django's private `DjangoTranslation._new_gnu_trans`; `i18n/tests.py` `test_djangos_own_messages_are_served_in_chinese` catches a break).
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: Owner decision. The privacy page of every Locale says My cases does not offer deleting a Saved case, but it does. It also names only the session and CSRF cookies, not the one-year `django_language` cookie. Correct both statements in all Locales.
  evidence: `web/src/i18n/locales/en.public.ts` lines 306 and 338 and the same paragraphs in the other Locales; `web/src/app/[locale]/cases/cases-view.tsx` (delete button), `api/views.py` (deletes the case), `web/src/i18n/remember.ts` (cookie).
  resolution: Resolved 2026-12-30 at the owner's request. Both statements are corrected in all 12 Locales. The new wording is AI-drafted and part of the pending native review.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: Sign-up, login, account and password-reset answers use an old `django_language` cookie before the page's `Accept-Language`. A reader with an English cookie who opens `/zh/signup/` directly gets English errors, and the reset email links to `/en/`. True in every Locale.
  evidence: `api/auth_views.py` (`AuthView`, `AccountView`) does not use `AskedLanguageMixin` from `api/views.py`.
  resolution: Resolved 2026-12-30 at the owner's request. `AuthView` uses `AskedLanguageMixin`; `api/tests.py` `test_the_page_language_wins_over_an_old_language_cookie`.
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: The legacy `POST /i18n/setlang/` stores a variant such as `zh-Hans` or `de-AT` as sent and can redirect to a prefix that does not exist. The web switcher does not use it. Reduce the value to a published code, or remove the route.
  evidence: `mawareeth/urls.py` (`set_language`).
- source_spec: `_bmad-output/implementation-artifacts/spec-19-4-publish-mawareeth-in-simplified-chinese.md`
  summary: The widest-table PDF test looks for headers and amounts anywhere in the text, so a wrapped or overflowing header could be missed. Check positions instead.
  evidence: `reports/tests.py`; `pdftotext -bbox` gives the positions.
