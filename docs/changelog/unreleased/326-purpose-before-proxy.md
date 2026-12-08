---
section: Changed
---

- The agent guidance (`AGENTS.md`, which `CLAUDE.md` links to) adopts the binding
  "Purpose before proxy" engineering directive. The directive's text is held there until
  the foundation pack carries it. The local review rule changes from "exactly one
  adversarial-squad review per PR" to a review proportionate to risk, and a PR must now say
  how independent its review was. `docs/guides/contributing.md` follows. Required checks,
  the conformance gate and release gates are unchanged. Repository process only, with no
  effect on the package (#326).
