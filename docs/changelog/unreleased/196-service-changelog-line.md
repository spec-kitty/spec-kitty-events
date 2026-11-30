---
section: Changed
---

- The two release lines keep separate changelogs (#196, ADR 0004 amended 2026-11-29). Service
  (`service-v*`) entries are fragments in `docs/changelog/unreleased-service/` and fold into
  `service/CHANGELOG.md`; package (`v*`) entries stay in `docs/changelog/unreleased/` and fold
  into `CHANGELOG.md`. A package release no longer collects service entries.
  - `scripts/changelog.py collect --version X.Y.Z` reads only the package folder;
    `collect --service-version service-vX.Y.Z` reads only the service folder and cuts the
    service section; `preview --line service` and `release-check --service-version` do the same
    for the service line. `check` and `guard` (`make lint`) cover both folders and both changelogs.
  - `guard` also allows a filing correction: whole `[Unreleased]` entries moved out, each found
    verbatim in the other line's changelog. The service entries recorded under `CHANGELOG.md`'s
    `[Unreleased]` since the cutover moved this way into `service/CHANGELOG.md`, under the
    `service-v0.1.0-rc.1` and backfilled `service-v0.1.0-rc.2` sections.
  - The docs site and its local gates leave `docs/changelog/unreleased-service/` out, as they do
    `docs/changelog/unreleased/`.
