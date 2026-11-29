---
section: Added
---

- An architecture page for the BDD scenario suite, `docs/architecture/bdd-scenario-suite.md`
  (#122, epic #121). It covers what the suite proves, its layout, the closed tag vocabulary, the
  pytest-bdd and Cucumber-JVM bindings (`jvm-runners.json`, the `events.scenarios` plugin), where
  the required `acceptance` and `service-gate` checks run it, and how to add an area or a JVM
  runner. The architecture index, the section registry and the contributing guide link to it.
  Docs only: nothing changes in the package or its contract.
