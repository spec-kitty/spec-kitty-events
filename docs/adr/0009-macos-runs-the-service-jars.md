---
title: 'ADR-0009: macOS runs the service jars; no native macOS distribution'
description: 'Accepted: no macos-arm64 natives of the services. macOS stays supported through the jar on Java 25, qualified on macOS in CI and at release. Operator decision, wayfinder#81.'
doc_status: active
updated: 2026-12-19T00:00:00Z
type: ADR
kind: ADR
authors:
  - human:stijn
related:
  - adr/0003-gradle-build-and-service-release-line
---

# ADR-0009: macOS runs the service jars; no native macOS distribution

**Status:** Accepted. Amends [ADR-0003](./0003-gradle-build-and-service-release-line.md)
decision 2 and its asset table.

**Date:** 2026-12-18

**Deciders:** the Operator, 2026-12-18, on the native-distribution research
[open-kitty/wayfinder#81](https://github.com/open-kitty/wayfinder/pull/81). The decision was
"Option C for now, we can add it in once the ecosystem advances". The operator then clarified
it the same day, as summarised under Decision Outcome.

**Technical Story:** [#352](https://github.com/open-kitty/spec-kitty-events/issues/352).

**Ecosystem rule (proposed).** The rule this record applies to Events is stated for the whole
ecosystem in Wayfinder
[ADR-0010](https://github.com/open-kitty/wayfinder/blob/42373c1/docs/adr/0010-a-qualified-jvm-journey-on-every-supported-os-native-distribution-optional.md):
a qualified JVM journey on every supported OS, with native distribution optional. That ADR is
proposed, in draft [wayfinder#86](https://github.com/open-kitty/wayfinder/pull/86), and is not yet
accepted. The Operator's words are in its
[source record](https://github.com/open-kitty/wayfinder/blob/42373c1/docs/context/architect-direction-2026-12-18-native-distribution.md):
§3 is the option C answer and §4 its clarification. Both links are pinned at `42373c1`. If
Wayfinder ADR-0010 changes before it is accepted, this record follows it.

**Reader:** a maintainer changing the service native targets, the `service-v*` asset set or
the release gate; a core maintainer pinning a service release for a Mac.

## Context and Problem Statement

ADR-0003 built GraalVM natives of both services, `mission-status-api` and `command-cli`, for
four targets, macos-arm64 among them. That made a macOS native a release requirement.

- The macOS leg ran on the scarcest hosted runner, which is shared org-wide.
- It blocked a release through its own variance.
- A macOS native cannot be built off macOS hardware.
- Wayfinder #81 found that no user depends on the macOS native today: core pins the read service
  for CI only and does not pin the write service yet.

The ecosystem is in the middle of replacing substantial parts of its implementation. Its
priorities are correct domain allocation, functional capability, integration and consumer
usability, not symmetry between distribution formats.

ADR-0003 decision 3 says that removing an asset needs a new ADR. This is that record.

**A changed premise in ADR-0003.** ADR-0003 rejected a jlink JVM-only distribution only by
citing core ADR 2026-10-22-1 D-5 ("native first"). That D-5 is being amended under Wayfinder
ADR-0010, so the premise of the rejection no longer holds as written. This record does not
reopen the jlink option, and ADR-0003 is left unedited. Whether that rejection is revisited is
for ADR-0003's owner once D-5's amendment lands.

## Decision Outcome

1. **A native macOS executable is not a release requirement.** `service.yml` builds the natives
   of both services for linux-x64, linux-arm64 and windows-x64. A `service-v*` release ships no
   `mission-status-api-<ver>-macos-arm64` or `command-cli-<ver>-macos-arm64`.
2. **macOS stays a supported platform.** On a Mac, each service is supported as its jar,
   `<deployable>-<ver>.jar`, on a supported Java 25 installation. Dropping a distribution format
   does not drop the platform. The same holds for the Charter service, by the same operator
   decision; that is recorded in its own repository.
3. **The jar journey is qualified on macOS, and a release proceeds on it.** Two CI jobs run on
   `macos-15`:
   - `jar-journey (macos)` runs on stock Temurin 25, not GraalVM. It runs on pull requests that
     touch the macOS-sensitive surface, on a manual dispatch and in every release run, but not on
     pushes to `main` (amended 2026-12-19, #359). Two checks run there:
     - `command-cli`'s `processTest` starts the boot jar as core's launcher does. It drives the
       launcher contract (start, readiness, shutdown, idle, signal) and real locked writes.
     - The read service's golden replay (`nativeSmoke`) runs against `java -jar` of its boot jar.
   - `lock-interop (macos)` runs on pull requests that touch the build and on `main`, but not in
     release runs, because it executes core's code. It runs the production lock,
     `LedgerLocks.forThisOs()` (`FlockLedgerLock` with the Darwin constants), on the JVM against
     core's `fcntl.flock` writers.

   `service-gate` needs both jobs. A release run includes `jar-journey`, so a release is gated
   on the macOS jar journey.
4. **No native macOS work only for symmetry.** Do not spend engineering effort on native macOS
   runners, signing, notarisation or native-build timeout tuning merely to keep distribution
   formats symmetric. Useful existing material stays where it costs little. Examples are the
   Darwin constants, which the JVM path uses, and the OS tokens in the smoke harness.
5. **When to revisit.** Revisit native macOS distribution when actual consumer demand,
   deployment constraints, operating costs or ecosystem maturity justify the investment. There
   is no fixed milestone or cost threshold. Adding the target back is additive under ADR-0003.

## Consequences

- **What a Mac gets.** The jar needs Java 25 on the machine. It starts in seconds rather than
  about 0.2 s, and uses JVM memory (wayfinder #81, measurements).
- **What is no longer exercised.** No macOS native image is built or run. That covers the
  native-image FFM downcall registration (`NativeSmokeTest`'s locked write), the tagged native
  tests and the native launcher smoke on macOS. None of it is shipped for macOS.
- **What is not run on macOS.** The rest of `verifyAll` (unit, slice and scenario tests) runs on
  Linux only. It tests JVM code that runs on every OS, while the jobs above cover what is
  platform-specific in the jar journey: process lifecycle, sockets, signals and the file lock.
- **When the macOS checks run** (amended 2026-12-19, #359; Operator decision, option B):
  - **Per change.** `jar-journey` runs on a pull request that touches the macOS-sensitive surface:
    the services' main code, the jar-journey tests, the dependency and toolchain files, and
    `service.yml` (`MACOS_PATHS` in `service.yml`'s `detect` job). A macOS regression from a
    code change or a dependency bump (#354 came from Spring Boot 4's default) is caught before
    the merge. `lock-interop (macos)` keeps running on every pull request that touches the build.
  - **At release.** `jar-journey` stays in every release run as the gate. It costs about 5 minutes
    of one macOS runner and catches runner and JDK drift since the change.
  - **Not per main push.** A change that can break the journey has already run it on its pull
    request.
  - **Why Events gates while Charter reports.** The write service holds the Mission ledger lock,
    shared with core's Python writer, and the launcher's stop contract. Both behave differently on
    macOS, and #354 showed it. Wayfinder #89 records this against Wayfinder ADR-0010's open
    question 5.
- **Core.** No code change. A pin with no `macos-arm64` sends an Apple Silicon Mac to the pinned
  jar (core `select_build`), and `spec-kitty service vendor` reports the target as absent
  instead of failing. Core's user documentation and remedies for a Mac are core's to update.
- **Durability on a Mac.** The ledger's sync is `fsync` (Java's `force`, as core's `os.fsync`).
  On macOS that does not flush the drive cache, so an acknowledged row may not survive power loss.
  This is a known limitation at parity with core, documented in the
  [event-log lock and append](../architecture/services/event-log-lock-and-append.md) page (#359).
- **Case-insensitive APFS.** On the default macOS volume, two spellings of a Mission directory name
  one status lock file. A `process` test, run by `jar-journey (macos)`, checks that a lock held
  under another spelling excludes the service's write (#359).
- **Earlier releases** keep their macOS assets; only releases cut after this record lack them.

## Considered Options

The options are those of wayfinder #81:

- A: keep native on all four targets.
- B: build the macOS native at release only.
- C: drop the macOS native (chosen).
- D: a jlink image for macOS.
- F: a better macOS runner.
- G: a best-effort macOS release.

C keeps a fully supported Mac at the lowest cost while the services are being re-allocated. The
research has the trade-offs.
