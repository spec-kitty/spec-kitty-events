---
section: Fixed
---

- The `pr:pause-ci` label works again: `.github/workflows/pr-pause-ci.yml` runs on `pull_request`
  instead of `pull_request_target`, whose every run had ended in a startup failure since
  2026-12-06 (#341). On a PR from a fork the pause cannot cancel runs or post the failing gates,
  because the token is read-only there.
- Removing the label no longer leaves the PR blocked. GitHub posts the pause's failing checks into
  one of the gates' own check suites, and re-running that suite copied them in after its jobs, so
  they outranked the real results. Resume now renames each of them (`pr:pause-ci (resumed): <gate>`,
  neutral) before it re-runs the gates (#341).
