---
section: Changed
---

- The whole-suite `ci` workflow runs `make test-full` from its own checkout on a GitHub-hosted
  runner. It no longer depends on a Blacksmith runner (none had been acquired since 2026-12-03),
  the former org's `spec-kitty-factory-ci` App, or a clone of `spec-kitty-planning`, so it posts
  no `[ci]` verdict comment: the run's result is the verdict. The PR-lane canary
  (`ci-pr-lane-canary.yml`), which only checked that verdict lane, is retired (#341).
