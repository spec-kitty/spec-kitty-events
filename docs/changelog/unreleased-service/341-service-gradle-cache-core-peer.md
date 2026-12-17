---
section: Fixed
---

- `service.yml`'s `native` and `native-command-cli` legs restore the Gradle cache as the `gradle`
  job does. Before this, every leg resolved its dependencies cold from Maven Central and failed
  on its 429 responses (#337, #341). A release run still neither restores nor saves the cache.
- The CI-only core peer is checked out from the repository named in `service/core-pin.json`,
  now `open-kitty/spec-kitty` at the same SHA. It is no longer hard-coded as `spec-kitty/spec-kitty`
  in three jobs, which worked only through GitHub's transfer redirect (#341).
