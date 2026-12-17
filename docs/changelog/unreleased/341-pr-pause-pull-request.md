---
section: Fixed
---

- The `pr:pause-ci` label works again: `.github/workflows/pr-pause-ci.yml` runs on `pull_request`
  instead of `pull_request_target`, whose every run had ended in a startup failure since
  2026-12-06 (#341). On a PR from a fork the pause cannot cancel runs or post the failing gates,
  because the token is read-only there.
