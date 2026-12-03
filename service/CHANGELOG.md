# Service changelog

All notable changes to the events-domain services (`service/`) and their contracts
(`contracts/`), released on the `service-v*` line, are documented in this file
([ADR-0002](../docs/adr/0002-events-domain-owns-its-services.md),
[ADR-0003](../docs/adr/0003-gradle-build-and-service-release-line.md)). The package line (PyPI
`v*`, with the Java binding) is versioned independently and has its own changelog,
[`CHANGELOG.md`](../CHANGELOG.md) ([ADR-0004](../docs/adr/0004-dual-artifact-line.md)).

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Versions
follow the service SemVer rules of ADR-0004, decision 4. Each release section names the package
version whose schemas and fixtures the release was built and tested against (ADR-0004,
decision 2), and links its dated notes page under `docs/changelog/`, which lists the assets.

Entries arrive as fragments in `docs/changelog/unreleased-service/` and are folded in by the
release pull request with `scripts/changelog.py collect --service-version service-vX.Y.Z`
(`docs/changelog/unreleased/README.md`). Do not edit `[Unreleased]` by hand.

## [Unreleased]

## [service-v0.1.0-rc.4] - 2026-12-03

Fourth pre-release, a conformance fix for rc.3 (#323). rc.3 was built against package `11.5.0`,
but its conformance manifest and the read reducer's port pin still named `11.3.0`, so core's
conformance gate failed against an `11.5.0` install. rc.4 regenerates the conformance goldens
under `11.5.0`, ports `11.5.0`'s `profile_source` actor key to the read codec, and adds a
release gate that refuses a tag whose versions disagree. No contract changes. Built and tested
against package `11.5.0`. Notes: `docs/changelog/2026-12-03-service-v0-1-0-rc-4.md`.

### Added

- The service release gate refuses a `service-v*` tag whose conformance manifest (`specKittyEventsVersion`) or reducer port pin (`StatusReducer.PORTED_EVENTS_VERSION`) names a package version other than `pyproject.toml`'s ([#323](https://github.com/spec-kitty/spec-kitty-events/issues/323), [ADR-0004](https://github.com/spec-kitty/spec-kitty-events/blob/main/docs/adr/0004-dual-artifact-line.md) decision 2). Nothing is built or published. The check is `scripts/release/check_service_events_version.py`, and a rehearsal run (`workflow_dispatch`) runs it too.

### Fixed

- The Mission Status API's conformance artifacts name the package version the service is built against, `11.5.0` ([#323](https://github.com/spec-kitty/spec-kitty-events/issues/323)). `service-v0.1.0-rc.3` was built against `11.5.0` but shipped `conformance/manifest.json` with `specKittyEventsVersion` `11.3.0`, and `StatusReducer.PORTED_EVENTS_VERSION` also said `11.3.0`, so core's conformance gate failed against an `11.5.0` install.
  - The manifest is regenerated under `11.5.0` with core's golden generator. Every golden that existed under `11.3.0` is byte-identical.
  - Port review: `11.5.0`'s `decode_actor` accepts a structured actor with the optional fifth key `profile_source` ([#263](https://github.com/spec-kitty/spec-kitty-events/issues/263)), which `11.3.0` refused. The ledger codec now serves such a Mission instead of refusing it, and still refuses an unknown `profile_source`, or one that is null while `profile` is not (or the reverse). The `11.5.0` annotation claim fold ([#297](https://github.com/spec-kitty/spec-kitty-events/issues/297)) changes only claim slots, which the service does not serve, so it is not ported.
  - Four new conformance fixtures pin both results: `malformed-rows/profile-source-actor`, `malformed-rows/profile-source-unknown`, `malformed-rows/profile-source-null-mismatch` and `interleaved/release-before-reclaim`.

## [service-v0.1.0-rc.3] - 2026-11-30

Third pre-release. The write service gains its write core: durable, byte-exact status appends
under core's Mission lock, and the lane authority (#160, #161, #155). It also carries:
- the cut-over hardening and the explicit status-log repair (#236);
- the M2 parity work (#237);
- the `wp_window` relay (#229);
- the claim-fold fixes (spec-kitty/spec-kitty#7794, #297).

`contracts/mission-write` moves to `1.0.1-SNAPSHOT` with a breaking coordination-ref change
(see Breaking). Built and tested against package `11.5.0`. Notes:
`docs/changelog/2026-11-30-service-v0-1-0-rc-3.md`.

### Breaking

- `contracts/mission-write` moves to `1.0.1-SNAPSHOT`: the coordination write commits onto the
  coordination branch ref, with no coordination worktree (spec-kitty/spec-kitty#7284,
  `docs/adr/0007-write-service-commits-coordination-status-by-ref.md`).
  - `WriteSurface` `coordination_transaction_append` is replaced by `coordination_ref_commit`;
    `checkout_append` names the repository root checkout only.
  - Removed the refusal codes `COORD_STATUS_SURFACE_DIVERGED`, `COORD_STATUS_SURFACE_UNREADABLE`,
    `BOOKKEEPING_WORKTREE_MISSING`, `FALLBACK_COORD_WORKTREE_UNRESOLVED` and
    `COORDINATION_WORKTREE_UNMATERIALIZED`; added `COORDINATION_REF_MOVED`,
    `COORDINATION_REF_CHECKED_OUT` and `COORDINATION_LEDGER_UNREADABLE`.
  - `command-cli` accepts `coordination_ref_commit` as a well-formed surface and refuses the
    retired value as malformed; `coordination_ref_commit` stays refused until migration step 4.
  - Core follows when it moves its pin past `service-v0.1.0-rc.2`.
  - `contracts/README.md` records the pre-final-release line `1.0.Z`, and
    `contracts/tools/breaking_check.py` accepts `1.0.Z[-SNAPSHOT]` with its CHANGELOG heading
    while no release exists (operator ruling of 2026-11-06).

### Added

- The write core of the events domain is built in the `command-cli` service (#160, #161, #155):
  a Mission's `status.events.jsonl` is now written durably and byte-exactly under the same
  per-Mission lock core's Python writer takes.
  - `checkout_append` serves the three write operations — one transition unit, a batch of 1 to
    64 units, and a standalone annotation — in one `O_APPEND` write of complete JSON lines plus
    `fsync`, rolled back on a failed write, with a torn tail refused and never repaired.
    `coordination_ref_commit` still answers `422 WRITE_LOCATION_UNVERIFIED` until migration
    step 4, so `statusCommit` is null in the acknowledgements.
  - A row is acknowledged only when core can read it back on both of its read paths: the
    service refuses, as `400 REQUEST_MALFORMED` naming the field and (in a batch) the unit,
    every row shape that `read_events` or `materialize` (the `status.json` path through the
    package's `parse_diary`) raises on at the pinned core SHA, and every row core would skip
    as a non-lane event. So one accepted row never makes a Mission's log unreadable to the
    CLI, to its status snapshot or to the service's own next write. Core's own sort is
    reproduced exactly: a log whose event ids core would compare as a string with a
    non-string is unreducible (`500 STATUS_EVENT_PERSISTENCE_VERIFICATION_FAILED`, or
    `400` when the new row causes it). A log that already holds a row core's `materialize`
    refuses on the only guarded shape, the five-key `profile_source` actor, is still written
    to, as core writes to it.
  - The lane authority ports the lane machine, the guards, dependency gating, the lifecycle
    claim and start rules, and replay/conflict classification. The optional
    `TransitionUnit.operation` selects core's `transition`, `start_implementation` or
    `start_review` path. Lifecycle-start dependency gating, append-order implementer claims,
    operator-note handling and the refusal messages match pinned core, with transition-parity
    coverage.
  - The deliberate divergences from core are documented with their rulings (R15–R31) in
    [`service/command-cli/README.md`](https://github.com/spec-kitty/spec-kitty-events/blob/main/service/command-cli/README.md)
    and linked to the core follow-ups spec-kitty/spec-kitty#7439, #7440, #7441, #7442, #7443,
    #7444 and #7445, and to the events follow-ups #222 (torn-tail repair), #223 and #224
    (wire-unreachable guard reasons).
- API reference pages for the two service contracts, rendered on the docs site from the
  release-shaped single-file bundles: `/reference/api/mission-status/` for the read
  contract and `/reference/api/mission-write/` for the write contract (#194). Each page
  offers its raw bundle and the matching `.sha256` for download, and is marked
  unreleased until the first final `service-v*` tag; the flip rule lives in the new
  service reference hub, `docs/api/services.md` (`/api/services/`).
- The write service relays `policy_metadata.wp_window`, the
  window-opening record of core's `status-event-wp-window` contract (`schema_version` 1; core
  #7403, #7490), and the `mission-write` contract types it (#229). The CLI stamps the key from the
  same lane-head reading as `lane_head`; the service appends it as the same JSON value (subject only
  to the row-wide sanitizing and refusals every field obeys) and never refuses, delays or retries a
  unit because of its value, even a malformed one, which readers read as not recorded. `EventRow.policy_metadata.wp_window` refers to
  the closed `_shared` schemas `WpWindow`, `WpWindowGap`, `WpWindowGapReason` and `WpWindowGapCause`;
  the rest of `policy_metadata` stays untyped. The service refuses no request it accepted before;
  the contract type documents the shape and is not to be enforced on requests. Eight
  `oracle: protocol` parity cases with their appended bytes (the corpus now has 266 cases) and
  contract tests pin it. The package's event schemas are unchanged.
- An optional `TransitionUnit.implementationEvidencePresent` (boolean or null, #236; #224). For an
  unforced `in_progress` to `for_review` transition, a boolean is used as given, and the guard infers
  only when the field is absent or null. The field is request-only and is never persisted. It does not
  change the subtask half of the guard. See `contracts/mission-write/CHANGELOG.md`.
- Rolling upgrade: `TransitionUnit` is closed, so a service that predates this field answers
  `400 REQUEST_MALFORMED` to a unit that carries it. A client should send the field only to a service
  that serves it (#236; #224; D3).
- An explicit status-log repair for one Mission, `POST /api/v1/missions/{missionId}/status-log-repairs`
  (#222; #236). It is operator-invoked and never part of a write. It takes the write path's turn and
  Mission status lock under the same budget, and it answers `none` (a healthy, missing or empty log is
  not touched), `completed` (one foldable row gets its missing LF) or `quarantined` (any other tail is
  moved to `status.events.jsonl.torn` beside the log, and the log is cut back to its last LF). The
  answer reports `readableAfterRepair`. Every write still refuses a torn tail. The contract is
  `contracts/mission-write/paths/missions_missionId_status-log-repairs.yaml`, and the operator steps
  are in `docs/guides/service-cutover-runbook.md` (section 10).
- ADR-0007 (Accepted): the write service commits coordination status onto the branch ref by
  compare-and-swap, from git objects, with no coordination worktree; and ADR-0008 (Accepted): the
  read service reads a coordination ledger from git objects, in process
  (`docs/adr/0007-write-service-commits-coordination-status-by-ref.md`,
  `docs/adr/0008-read-service-reads-coordination-ledger-from-git-objects.md`;
  spec-kitty/spec-kitty#7284, epic spec-kitty/spec-kitty#7276).

### Changed

- `contracts/mission-write` `1.0.1-SNAPSHOT` gains `WriteOperation` and the optional
  `TransitionUnit.operation`, adds the events-side `WriteRefusalReason.stale_from_lane` reason
  for a unit whose `from_lane` is not the work package's current lane, and widens the
  descriptions of `TRANSITION_REJECTED`, `DEPENDENCIES_NOT_SATISFIED`, `REQUEST_MALFORMED`,
  `STATUS_EVENT_PERSISTENCE_VERIFICATION_FAILED`, `WRITE_LOCATION_UNVERIFIED`, `SERVICE_BUSY`
  and the refusal-reason vocabulary (spec-kitty/spec-kitty-events#160, #161 and #155).
- The documentation describes the repository as it actually is: home of the Python
  package *and* of the events-domain services under `service/` and `contracts/` (#193,
  ADR 0002). No page calls the repo package-only or the services pending cutover.
  - The README, the docs entry pages, the context pages and the services architecture
    docs state the two release lines — PyPI `v*` for the package, `service-v*` for the
    services — and route readers to the read service (`mission-status-api`) and the
    write service (`command-cli`), whose writes refuse fail-closed while the write core
    lands in #160 and #161.
  - The glossary defines the service vocabulary: read service, write service,
    `service-v*` line, launcher, `endpoint.json` and the fail-closed write gate.
  - `contracts/README.md` and both module changelogs state the ADR-0003 release rule,
    and the retired `contract-<module>-v*` tag line is gone from the operative text.
  - The cutover runbook is marked executed and kept as the record; the command-cli
    research page is marked historical.
- The service cutover records now match what happened (#207). `docs/guides/service-cutover-runbook.md`
  §7 records that the core issues were re-filed here with the operator's approval, not transferred,
  with the core-to-events issue map, and `service/core-pin.json` names only the peers the pinned core
  SHA actually serves (lock interop and the nightly corpus oracle); no golden regeneration uses it.
- The lock-interop spike report now lives in this repository, at
  `docs/architecture/services/lock-interop-spike.md`, copied from core (#207). The service
  docs and the Java comments that cited a path missing from this repository now point at it.
- `service.yml` pins the tools of the service build, so a `service-v*` release no longer
  takes whatever is newest (#208). `setup-uv` installs uv `0.13.6`, the version the
  `service-v0.1.0-rc.1` run fell back to, for the job that builds
  `contract-bundles-<ver>.tar.gz` and for the jobs that run core's peers. `setup-java` installs
  Temurin `25.0.5`, the release `scripts/ensure_jdk25.sh` pins for local builds, instead of the
  floating `25`.
- `contracts/tools/breaking_check.py` no longer deletes a stable property that only references a
  provisional schema (maintainer ruling D11, 2026-11-10; #236). The bundler inlines the schema, marker
  included, so marking `WriteOperation` `x-provisional` made `TransitionUnit.operation` look provisional
  and reported `removed the request property operation` twice, with no real break. The check now tells
  the two cases apart by comparing the property's `x-provisional` and `title` with the schema file's
  own; such a property keeps its presence and its requiredness under comparison, and only the schema's
  own type and enum are replaced by the same neutral stub on both sides. A property carrying its own
  `x-provisional` is still dropped. Four negative cases cover it
  (`breaking-provisional-ref-*` in `contracts/tools/negative_cases.json`). The stub is used only where
  both sides reference the same schema at that path. A property re-pointed to a different provisional
  schema is compared with its real bodies, so a narrowing is still `BREAKING_WITHOUT_MAJOR`
  (`breaking-provisional-ref-repointed-property`).
- `contracts/tools/breaking_check.py` treats a `--baseline-root` that carries the same unreleased
  `-SNAPSHOT` as the candidate as work in progress, as it already does for tag baselines. A change
  inside it is no longer `BUNDLE_CHANGED_VERSION_SAME`; a breaking change against it is still reported
  (negative case `breaking-snapshot-baseline-same-version`; #236, D11).
- The write service's guard context carries its real verified root, not a placeholder (#236; #223).
  `workspace_context_required` is documented as unreachable over the wire: core keeps that guard as a
  fail-closed batch-API check (operator decision 2026-09-07, #946, DRIFT-3).
- The evidence half of `implementation_evidence_required` is reachable now, through
  `implementationEvidencePresent: false` (#236; #224).
- A write or repair still waiting for the in-process turn or the Mission lock answers
  `503 SERVICE_DRAINING` and writes nothing once draining starts. A request already holding the lock
  finishes. The 5 s drain and the launcher's 10 s stop are unchanged (#236; #231 item 4.7; D10).
- An unexpected failure on the write or repair path logs one `WARNING` record with the operation, the
  refusal code and the exception class names only, never a message, a path or row content (#236;
  #231 item 4.14).
- `WriteOperation` is provisional: its three values are settled, but whether the vocabulary stays closed
  as core adds operation doors is not (#236; #231 item 4.12).
- Before anything is appended, each new row is read back with the log's codec and the log is folded
  with the next write's fold. A row that cannot be read back, nests JSON beyond 256, carries an integer
  beyond 4300 digits, or has an actor object the fold cannot decode, is refused as
  `400 REQUEST_MALFORMED`, with `instance` naming the unit of a batch (#236; #231 item 4.15).
- Every ack case of the status-transition parity corpus now runs over HTTP and asserts the bytes
  appended to the log against a committed test resource (#237; #231 item 4.9). 89 of the 91 ack
  cases run (the two others are asserted as refused, with their reasons, in `ProtocolCorpusTest`).
  The resource, `service/command-cli/src/test/resources/conformance/ack-bytes.json`, is extracted
  from core by `scripts/conformance/extract_ack_bytes.py` (operator ruling M2-R2: no hard coupling to
  core; the tests read only the committed file). The committed file was bootstrapped in the tool's
  `--serializer encoder` mode, because the authoring session could not execute core; CI's
  `write-core-parity` job runs the tool in core mode with `--check` and proves it equals core's output.
- The write-core-parity workflow test now asserts that core's own virtualenv and pack sync use core's `.python-version` interpreter, and
  that the ack-bytes oracle runs in that job (#237; #231 item 4.10).
- A command-cli ArchUnit rule confines process creation (`ProcessBuilder`, `Process`, `Runtime.exec`) to `adapter.out.mission`, with planted
  violating and passing classes proving it bites (#237; #231 item 4.11).
- The core pin's `purpose` names every CI-only peer it drives: lock interop, the nightly corpus oracle and the write-core-parity oracles
  (#237; #231 item 4.13).
- The write and repair paths now compute the Mission lock's wait from the same clock as the write budget's deadline. Production
  behaviour is unchanged; a test with a fake clock now gets the right wait (#237; #231 item 4.8).

### Fixed

- Mission Status Read API: the Java `StatusReducer` now ports the 10.5.1 approved-departure lift of `diary._order_transitions` (#170, which took over spec-kitty/spec-kitty#6268). A reviewer's rejection, or an `approved -> done`, recorded on a clock behind the approval it followed was sorted before that approval and dropped as causally stale, so the read service served the approval's lane. The departure is now bound to the latest still-unbound approval at or before it, else lifted to sort after the earliest still-unbound later one, and the rework stamped below it is carried behind it, as `spec_kitty_events.diary.reduce_parsed` does. Only the sort key moves: stored `at` values, the precedence arms and the projections are unchanged, and a log where no clock ran ahead reduces as before. `StatusReducer.PORTED_EVENTS_VERSION` stays `11.3.0` (operator ruling: `diary.py` is unchanged since that release).
- Corrects two `### Added` entries of `service-v0.1.0-rc.1`, stale since the cutover import (#208).
  `service-release.yml` no longer refuses every tag: it releases a `service-v*` tag on a
  commit of `main` and refuses one when the checkout has no `service/`. And
  `service/core-pin.json` serves two CI-only peers, lock interop and the corpus oracle: no
  job regenerates goldens from core, and the native legs' golden replay does not use core.
- The write service no longer treats a transition with no `event_id` as a work package's
  current-lane setter. Core's reducer finds no setter for such a row, so on a hand-written log the
  two could disagree on the lane (#237; #231 item 4.16). A non-finite log `event_id` stays a coded
  500 with nothing written, now pinned by a test (#231 item 4.17).
- The write service's core-parity fold (`command-cli`, `AnnotationFold`) no longer lets an earlier annotation's `agent`, `shell_pid` or `shell_pid_created_at` replant override a later claim's triple, matching `spec_kitty_events.diary.reduce_parsed` (#297). `FoldDifferentialTest` now compares each work package's claim slots with the package reducer's as well as its lane.
- A connect to the Mission Status stream that creates a watch no longer reads that Mission's whole
  event log (spec-kitty/spec-kitty#6236). A new watch starts from the ledger end, read backward from
  the last terminated line, so the cost of a connect to a cold feed no longer grows with history: on
  the 588-Mission corpus, best of four cold connects, 163 ms at 4 MiB of history, 118 ms at 32 MiB
  and 109 ms at 128 MiB, against 153 ms, 639 ms and 2251 ms before.
  - This does not make a connect cheap: it still does per-Mission file I/O (resolving the read
    directory, a stat and a backward scan) under the feed's single lock. A connect onto existing
    watches costs what it did, so the many-connections case that #6236 measured is not expected to
    improve and that issue stays open.
  - A new connection still delivers none of the history, and a fault from before the connect still
    reaches only the subscribers that were already there.
  - One difference a consumer can observe: a ledger that opens but then cannot be read is no longer
    found by the connect that creates its watch. The next poll tick reports it, once, with the same
    diagnostic. An unscoped stream then drops that Mission for the rest of the connection, where a
    connect that skipped it used to retry it at the next listing.
- The write service's core-parity fold (`command-cli`, `AnnotationFold`) no longer erases a
  re-claim's `agent`, `shell_pid` and `shell_pid_created_at` when an earlier
  `release_runtime_claim` annotation folds (spec-kitty/spec-kitty#7794): claim, release, then a
  re-claim by another agent keeps the later claim's triple, as `spec_kitty_events.diary.reduce_parsed`
  does from package `11.5.0`. A release ordered after the claim by `(at, event_id)`, or with no
  later claim, clears as before.

### Security

- The `service-v*` release's `publish` job, the only job with a write token, now runs in the
  `service-release` environment, so `publish` waits for a required reviewer and only a
  `service-v*` tag can enter it (#152). The environment, the `service-v*` tag ruleset and the
  `main` ruleset are repository settings, applied on 2026-11-07; they are described in
  `docs/guides/service-protocol-and-releases.md`, "Release protection".
- A daily, read-only release-protection audit (`.github/workflows/release-protection-audit.yml`, #239, closes #221) compares the live `service-release` environment and rulesets with `scripts/release/release-protection-expected.json`. It checks that every `service-v*` release was authored by `github-actions[bot]` and that each asset's provenance attestation was signed by `service-release.yml` at its own tag. A final release that fails turns the run red; a prerelease only warns.
  - The release guide (`docs/guides/service-protocol-and-releases.md`, "Release-protection posture") maps each release vector to its control or to an accepted risk signed off by the maintainer: the `main` ruleset's approval and bypass policy (D5), the rulesets' bypass lists the read-only token cannot see (D6), and the PR-lane canary's org-wide App token (D7).

## [service-v0.1.0-rc.2] - 2026-11-01

Second pre-release. It adds the write service, `command-cli`, next to the read service. Built
and tested against package `11.3.0`. Notes: `docs/changelog/2026-11-01-service-v0-1-0-rc-2.md`.
This section was backfilled when the service line got its own changelog (#196).

### Added

- The second service release, `service-v0.1.0-rc.2` (#174): the first on the line to carry the
  write service. It adds the `command-cli` natives (linux-x64, linux-arm64, macos-arm64,
  windows-x64) and its JVM jar next to the `mission-status-api` assets, the contract bundles,
  the contract tools and the conformance fixtures. Each asset has a `.sha256` file and build
  provenance, and `SHA256SUMS` lists them all. Every `command-cli` write still refuses
  fail-closed until #160 and #161 land. It is on the `service-v*` line (ADR 0004) and changes
  nothing on the package line. Notes: `docs/changelog/2026-11-01-service-v0-1-0-rc-2.md`.
- `command-cli`, the events write service (#156), on the `service-v*` line beside the read
  service: `service/command-cli`, a Spring Boot 4 service built as a jar and a GraalVM native
  image for linux-x64, linux-arm64, macos-arm64 and windows-x64.
  - It implements the launcher contract (`contracts/mission-write/LAUNCHER.md`): `serve
    --git-common-dir <abs> [--idle-timeout <s>]`, the single-instance `service.lock`,
    `endpoint.json` published by rename, readiness, `/shutdown`, idle exit and signal exit.
  - It serves the protocol surface of `contracts/mission-write` under `/api/v1`: the read
    service's Host/Origin guard, the bearer token, the protocol header, the 1 MiB cap,
    handshake and health.
  - Every write refuses fail-closed (`500 STATUS_EVENT_PERSISTENCE_VERIFICATION_FAILED`, nothing
    written) until the canonical writer (#160) and the lane authority (#161) land.
  - `service.yml` gains a `native-command-cli` job to build and smoke the native binary on the
    four targets, and builds `command-cli-<ver>.jar`. The native legs run in CI only (no local
    native-image); the binary is verified once they pass on the pull request. The release asset script and ADR 0003's asset table add
    `command-cli-<ver>-<target>[.exe]` and `command-cli-<ver>.jar`. The first release after this
    change carries them; `service-v0.1.0-rc.1` does not.
- `contracts/mission-write` (still `1.0.0-SNAPSHOT`): `/shutdown` and `HealthStatus` `draining`
  are settled, no longer provisional. `HealthStatus` names `SERVICE_DRAINING`. `LAUNCHER.md`
  records the `/api/v1` prefix and the 1800 s idle default.

## [service-v0.1.0-rc.1] - 2026-10-31

First pre-release: the Mission Status Read API, imported from core with its history, and the
contracts. Built and tested against package `11.3.0`. Notes:
`docs/changelog/2026-10-31-service-v0-1-0-rc-1.md`. These entries were recorded under the
package changelog's `[Unreleased]` until the service line got its own changelog (#196); they
moved here unchanged.

### Added

- ADR 0002 (this repository is canonical for the events domain and its services: the
  Mission Status Read API, the Mission Write API write core and their OpenAPI contracts),
  ADR 0003 (one Gradle build, GraalVM native images and the `service-v*` release line with
  fixed asset names) and ADR 0004 (the PyPI `v*` line and the `service-v*` line are
  versioned independently; the Java binding stays on the package line), all Accepted.
- A charter amendment: the Services and Documentation sections, and a test-only,
  SHA-pinned core checkout for service CI as a scoped Package Boundary exception.
- `service.yml` (the Gradle build; its native, lock-interop and nightly-corpus jobs stay
  inert until `service/` exists), `service-release.yml` (`service-v*` tags; it refuses every
  tag until the cutover import) and `scripts/release/service-release-assets.sh`, with
  `tests/test_service_workflows.py`, static checks of both workflows and of the asset
  script against the ADR 0003 asset table.
- Service architecture docs under `docs/architecture/services/`, the guides
  `docs/guides/running-the-service.md` and `docs/guides/service-protocol-and-releases.md`,
  and the maintainer cutover runbook `docs/guides/service-cutover-runbook.md`.
- The events-domain services, imported from core (`spec-kitty/spec-kitty`) with their git
  history: 141 commits filtered from the frozen core SHA
  `512567eee71e31bb39f580c4f7acf8b865e9d1b2` and merged unchanged. Core's
  `services/mission-status-api/` (with `domain-model/` and `event-log/`) is `service/`;
  `contracts/mission-status`, `contracts/mission-write`, `contracts/_shared`, `tools`, `lint`
  and their Gradle build are under `contracts/`; the writers-and-readers page is
  `docs/architecture/services/event-ledger-writers-and-readers.md`.
- `service/core-pin.json` pins core at that SHA for the CI-only peers (lock interop, the
  corpus oracle, golden regeneration; ADR 0002 D4), which turns on `service.yml`'s guarded
  jobs. The lock-interop test reads its peer from `SPEC_KITTY_LOCK_INTEROP_PEER`.
- The launcher contract (start, single instance, ready, stop; `/shutdown` provisional), as
  the operator accepted it on 2026-10-29, is recorded in
  `contracts/mission-write/LAUNCHER.md` and the module's CHANGELOG.
- `make test-gradle` builds the contract bundle outside the repository and runs
  `./gradlew verifyAll` (`scripts/verify_all.sh`); `make test-full` runs it, so the CI
  agent's suite covers the services and the contracts.
- `service.yml`'s `native` job uploads the reachability metadata of each target for review.
- The first service release, `service-v0.1.0-rc.1`, approved by the operator on
  2026-10-31: the Mission Status API natives (linux-x64, linux-arm64, macos-arm64,
  windows-x64), its JVM jar, the contract bundles, the contract tools and the conformance
  fixtures, with one `.sha256` per asset, `SHA256SUMS` and build provenance. It is on the
  `service-v*` line (ADR 0004) and changes nothing on the package line. Notes:
  `docs/changelog/2026-10-31-service-v0-1-0-rc-1.md`.
- ADR 0002, ADR 0003 and ADR 0004 carry a dated status note (2026-10-31): the services are
  imported (#150) and the first service release is approved. The decisions are unchanged.

### Changed

- The root Gradle build now covers the services and the contracts: `:mission-status-api`
  (`service/`), `:domain-model`, `:event-log` and `:contracts` join `:java-binding`, with one
  version catalog and one `gradle/verification-metadata.xml`, so `./gradlew verifyAll`
  checks every module. The contract tools' Gradle pin moves to the root wrapper's 9.8.1.
- The service architecture pages and the service guides are active, and cite the imported
  files here instead of core; `service/README.md` names the `service-v*` release line.
- `AGENTS.md` describes the services this repository hosts, the `service-v*` line, every
  workflow (not only `ci.yml`) and the `./gradlew verifyAll` and `make test-java` commands.

### Fixed

- The Mission Status API no longer leaves an event stream open across shutdown when the stream
  opens while the context closes. `EventsController` flushed the response before it registered
  the subscription, so a shutdown in that window missed the stream and the container's graceful
  shutdown waited out its whole grace period (30 s). This failed the linux-x64 native job of a
  `service-release` rehearsal (`StreamLifecycleTest`, 32 s). The subscription is now registered
  first, and a `closing` flag ends any stream that registers after the sweep
  (`EventsControllerShutdownTest`).
