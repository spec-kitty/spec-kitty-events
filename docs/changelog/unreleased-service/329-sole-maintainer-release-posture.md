---
section: Security
---

- The daily release-protection audit now expects the `service-release` environment's single-maintainer posture: administrators may bypass the approval, and the maintainer who pushes a `service-v*` tag may approve its own release. It had failed every day since 2026-12-02 on these two settings alone, so a real drift would have been hidden in a check that was always red. The live settings are unchanged. The audit still reports any other drift and either setting being changed back. The guide records this as accepted risk D9, to revisit when a second maintainer joins (#329).
