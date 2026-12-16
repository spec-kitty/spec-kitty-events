---
section: Removed
---

- **The `cross-repo-harness-tests` required check is retired** (#333). Its harness repository
  stays outside the open-kitty organisation, so the check can no longer run. Pull requests,
  forks included, now need `acceptance`, `service-gate` and `docs-build`, and the fork-PR
  harness re-run of #95 is gone. ADR-0005 carries the amendment.
