---
section: Changed
---

- The release and verification commands in the service guides name `open-kitty/spec-kitty-events`,
  including the `gh attestation verify --signer-workflow` identity that releases built after the
  move are signed with (#341).
- Known limitation: the attestations of the `service-v0.1.0-rc.1` to `rc.4` prereleases, built
  before the move, are not found under `open-kitty/spec-kitty-events`. Check those downloads by
  their sha256 only; this cannot be repaired retroactively (#341).
