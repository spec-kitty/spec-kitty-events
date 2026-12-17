---
section: Fixed
---

- `service.yml`'s `native` and `native-command-cli` legs restore the Gradle cache as the `gradle`
  job does. Before this, every leg resolved its dependencies cold from Maven Central and failed
  on its 429 responses (#337, #341). A release run still neither restores nor saves the cache.
- The CI-only core peer is checked out from the repository named in `service/core-pin.json`,
  now `open-kitty/spec-kitty` at the same SHA. It is no longer hard-coded as `spec-kitty/spec-kitty`
  in three jobs, which worked only through GitHub's transfer redirect (#341).
- On a pull request, `native` and `native-command-cli` run on linux-x64 only; a push to `main`,
  a dispatch and the `service-release` build (tag push or rehearsal) run all four targets, so
  every release stays gated on every platform. A regression specific to linux-arm64,
  macos-arm64 or windows-x64 is now caught on `main` after the merge instead of on the PR
  (Captain's ruling of 2026-12-17, #341). `lock-interop` keeps its three operating systems on
  every PR.
