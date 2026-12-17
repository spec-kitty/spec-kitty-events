---
section: Changed
---

- The required `acceptance` check installs its test, lint and build tools from `uv.lock`
  (`uv sync --frozen`), not unpinned from the package index. A new upstream release, such as
  mypy 2.5.0 on 2026-12-16, can no longer change what the check runs (#337, #341). The unused
  `candidate_*` and `verification_profile` inputs of `.github/workflows/acceptance.yml`, left
  over from the retired cross-repo harness, are removed.
