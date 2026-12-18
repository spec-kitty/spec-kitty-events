---
title: 'ADR-0009: no macOS native service builds, for now'
description: 'Accepted, interim: the service-v* line drops the macos-arm64 natives of both services; a Mac runs the jar on Java 25. Operator decision of 2026-12-18 (wayfinder#81, option C).'
doc_status: active
updated: 2026-12-18T00:00:00Z
type: ADR
kind: ADR
authors:
  - human:stijn
related:
  - adr/0003-gradle-build-and-service-release-line
---

# ADR-0009: no macOS native service builds, for now

**Status:** Accepted (interim). Amends [ADR-0003](./0003-gradle-build-and-service-release-line.md)
decision 2 and its asset table.

**Date:** 2026-12-18

**Deciders:** the operator (the Captain), 2026-12-18, on the native-distribution research
[open-kitty/wayfinder#81](https://github.com/open-kitty/wayfinder/pull/81): "Option C for now,
we can add it in once the ecosystem advances."

**Technical Story:** [#352](https://github.com/open-kitty/spec-kitty-events/issues/352).

**Reader:** a maintainer changing the service native targets or the `service-v*` asset set; a
core maintainer pinning a service release for a Mac.

## Context and Problem Statement

ADR-0003 built GraalVM natives of both services, `mission-status-api` and `command-cli`, for
four targets, macos-arm64 among them. The macOS leg runs on the scarcest hosted runner (shared
org-wide) and has blocked a release through its own variance. A macOS native cannot be built off
macOS hardware. Wayfinder #81 found that no user depends on the macOS native today: core pins the
read service for CI only and does not pin the write service yet.

ADR-0003 decision 3 says removing an asset needs a new ADR. This is that record.

## Decision Outcome

1. **No macos-arm64 native.** `service.yml` builds the natives of both services for linux-x64,
   linux-arm64 and windows-x64 only, and a `service-v*` release ships no
   `mission-status-api-<ver>-macos-arm64` or `command-cli-<ver>-macos-arm64`.
2. **macOS stays supported, through the jar.** A Mac runs `<deployable>-<ver>.jar` on its own
   Java 25. This gives up "no Java on the user's machine" on macOS, and the native start time
   and memory there.
3. **macOS stays in CI.** The `lock-interop (macos)` leg of `service.yml` (`macos-15`, on pull
   requests that touch the build and on `main`) keeps running. Its `StatusLogInteropTest`
   drives the production lock, `LedgerLocks.forThisOs()` (`FlockLedgerLock`: `open` with a
   variadic mode, `flock`, the Darwin constants), on the JVM against core's `fcntl.flock`
   writers. That is the lock path a Mac runs with the jar.
4. **Interim.** Revisit native macOS once the ecosystem advances (a runner that builds it
   reliably, or a core need for it). Adding the target back is additive under ADR-0003.

## Consequences

- **Lost.** No macOS native image is built or run: `NativeSmokeTest`'s FFM-locked write, the
  tagged native tests, the golden replay and the launcher-contract smoke no longer run on macOS.
  The macOS native downcall path is no longer shipped.
- **Kept.** The macOS lock path on the JVM, against Python, on every service PR leg and `main`
  push (not in release runs, which execute no core code).
- **Not covered on macOS.** The jar, now the only thing a Mac runs, is tested there for its lock
  path only. Its launch, readiness and shutdown on macOS are untested, as are its other tests
  (`verifyAll` runs on Linux). No job on any OS drives the `command-cli` jar through the launcher
  contract; that contract was checked against the natives only. Before this record the Mac jar
  was a fallback, so this is no loss against the previous state, but it is now the Mac product.
  Whether a jar launcher smoke on the `macos-15` leg is wanted is an open question for the owner
  of the macOS decision (wayfinder#81).
- **Core.** No code change. A pin with no `macos-arm64` sends an Apple Silicon Mac to the pinned
  jar (core `select_build`), and `spec-kitty service vendor` reports the target as absent
  instead of failing. Core's documentation of what a Mac gets is core's to update.
- **Earlier releases** keep their macOS assets; only releases cut after this record lack them.

## Considered Options

The options are those of wayfinder #81: keep native ×4 (A), macOS native at release only (B),
drop macOS native (C, chosen), a jlink image for macOS (D), a better macOS runner (F), and a
best-effort macOS release (G). See the research for the trade-offs.
