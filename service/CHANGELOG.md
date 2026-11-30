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
