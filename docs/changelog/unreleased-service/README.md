# Service changelog fragments

Fragments for the **service line** (`service-v*`: the services under `service/`, the contracts
under `contracts/`, their release workflow and release protection). They fold into
`service/CHANGELOG.md` when a service release is cut
(`scripts/changelog.py collect --service-version service-vX.Y.Z`). Package-line entries (PyPI
`v*`, the Java binding) go in [`../unreleased/`](../unreleased/README.md) instead; which line a
change belongs to is decided in [ADR 0004](../../adr/0004-dual-artifact-line.md) (amendment of
2026-11-29).

The format, the naming and the rules are those of
[`../unreleased/README.md`](../unreleased/README.md). This folder holds entries, not pages: the
docs site and its local gates leave it out.
