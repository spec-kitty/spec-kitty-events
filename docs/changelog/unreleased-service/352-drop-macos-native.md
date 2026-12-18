---
section: Removed
---

- The `service-v*` release no longer ships `mission-status-api-<ver>-macos-arm64` or
  `command-cli-<ver>-macos-arm64`, and `service.yml` builds the `native` and `native-command-cli`
  legs on linux-x64, linux-arm64 and windows-x64 only. On a Mac, run the jar on Java 25. Core's
  pin then resolves a Mac to the jar, and `spec-kitty service vendor` reports `macos-arm64` as
  absent. This is an interim operator decision of 2026-12-18
  ([open-kitty/wayfinder#81](https://github.com/open-kitty/wayfinder/pull/81), option C), recorded in
  [ADR-0009](https://github.com/open-kitty/spec-kitty-events/blob/main/docs/adr/0009-no-macos-native-service-builds-for-now.md),
  which amends ADR-0003 (#352).
  - macOS stays in CI through `lock-interop (macos)` on `macos-15`. Its `StatusLogInteropTest` runs
    the write service's production `flock` lock with the Darwin constants on the JVM, against
    core's `fcntl.flock` writers.
  - Releases already published keep their macOS assets.
