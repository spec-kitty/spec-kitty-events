---
section: Changed
---

- `jar-journey (macos)` now runs on pull requests that touch the macOS-sensitive surface, and
  in every release run, where it still gates the release. It no longer runs on pushes to `main`.
  The surface is the services' main code, the jar-journey tests, the dependency and toolchain
  files, and `service.yml`. A macOS regression from a change or a dependency bump is now caught
  before the merge (#354 came from Spring Boot 4's default). Operator decision of 2026-12-19,
  option B, recorded in
  [ADR-0009](https://github.com/open-kitty/spec-kitty-events/blob/main/docs/adr/0009-macos-runs-the-service-jars.md)
  (#359).
  - A new process test checks that, on a case-insensitive volume (macOS's default APFS), the
    Mission status lock held under another spelling of the directory name excludes the service's
    write. `jar-journey` requires it to run on macOS.
  - The power-loss durability limitation on macOS is documented: `fsync` without
    `F_FULLFSYNC`, at parity with core.
