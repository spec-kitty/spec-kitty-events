---
section: Removed
---

- The `service-v*` release no longer ships `mission-status-api-<ver>-macos-arm64` or
  `command-cli-<ver>-macos-arm64`, and `service.yml` builds the `native` and `native-command-cli`
  legs on linux-x64, linux-arm64 and windows-x64 only. macOS stays supported: on a Mac, each
  service runs as its jar on Java 25. Core's pin resolves a Mac to the jar, and
  `spec-kitty service vendor` reports `macos-arm64` as absent. This is the operator decision of
  2026-12-18 ([open-kitty/wayfinder#81](https://github.com/open-kitty/wayfinder/pull/81), option C),
  recorded with its rationale in
  [ADR-0009](https://github.com/open-kitty/spec-kitty-events/blob/main/docs/adr/0009-macos-runs-the-service-jars.md),
  which amends ADR-0003 (#352).
  - A new `jar-journey (macos)` job qualifies the macOS journey on `macos-15` with a stock
    Temurin 25. It runs on `main`, on a dispatch and in every release run, and `service-gate`
    needs it. The write service's `processTest` drives the launcher contract and real locked
    writes against its jar, and the read service's golden replay runs against `java -jar`.
  - `lock-interop (macos)` keeps running the write service's production `flock` lock with the
    Darwin constants on the JVM, against core's `fcntl.flock` writers.
  - Releases already published keep their macOS assets.
