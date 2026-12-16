# Changelog fragments

One file per change, so parallel pull requests never edit the same lines of
`CHANGELOG.md` ([ADR 0005](../../adr/0005-parallel-landing.md), issue #175). The layout
matches core and doc-kitty (doc-kitty ADR-0072).

This folder holds **entries, not pages**. It is outside the docs site: the site build and
the local gates exclude it natively (toolkit 0.6.0's `exclude`, in `site/astro.config.mjs`
and in `--exclude` on `npm run validate`; #181), a change here alone does not trigger the
docs build, and no index lists it.

## Which folder

The repository ships two release lines, each with its own changelog
([ADR 0004](../../adr/0004-dual-artifact-line.md), amendment of 2026-11-29; #196):

| Line | Folder | Folds into |
|---|---|---|
| Package: PyPI `v*`, the Java binding (`src/`, schemas, fixtures, `java/`) | `docs/changelog/unreleased/` (this one) | `CHANGELOG.md` |
| Service: `service-v*` (`service/`, `contracts/`, the service release and its protection) | [`docs/changelog/unreleased-service/`](../unreleased-service/README.md) | `service/CHANGELOG.md` |

File an entry under the line whose artifact the change ships in. A repository-only change
(CI, docs, tooling) goes under the service line when it is about the services or their
release, and here otherwise. A change that ships in both lines adds one fragment to each
folder, each describing its own side; the two may share a name.

## Writing one

Name it `<issue>-<slug>.md`: the issue number the branch is cut for, then a
lowercase kebab-case slug (`175-changelog-fragments.md`). Two pull requests for
one issue use two slugs.

```markdown
---
section: Added
---

- What changed and why it matters to a consumer (#175).
  - Nested detail is kept as written.
```

- `section` is one of `Breaking`, `Migration`, `Added`, `Changed`, `Deprecated`,
  `Removed`, `Fixed`, `Security`, `Compatibility`. One fragment, one section; a change
  with entries in two sections adds two fragments (`175-x.md`, `175-x-fix.md`).
- The body is one or more `- ` bullets, written as they will read in the changelog.
  No headings. Name repository files in backticks (`docs/adr/…`). A Markdown link must work
  from where the entry is read: `CHANGELOG.md` sits at the repository root, but
  `service/CHANGELOG.md` does not, so a service fragment links with a full
  `https://github.com/spec-kitty/spec-kitty-events/blob/main/…` URL, never a relative path.
- Do **not** add entries to `## [Unreleased]` in `CHANGELOG.md` or `service/CHANGELOG.md`:
  `make lint` fails a pull request that changes either one's `###` subsections by hand
  (`scripts/changelog.py guard`, compared with the branch's merge-base, so a branch that is
  merely behind `main` passes) and checks every fragment of both folders
  (`scripts/changelog.py check`). The opening paragraph of `[Unreleased]` is free text: a pull
  request that bumps the version may correct it.
- A misfiled fragment is corrected by moving the file to the other folder before it is
  collected. An entry already collected under the wrong line's `[Unreleased]` may be moved,
  whole and unchanged, into a released section of the other line's changelog (the one-time
  move of #196 did this); `guard` allows the removal only when this change adds the entry
  there verbatim, outside a code fence or comment. Moving it into the other `[Unreleased]`
  is a hand edit there and fails.

## Releasing

The release pull request folds one line's fragments into that line's changelog and deletes
them; the other line's fragments stay where they are:

```bash
uv run python scripts/changelog.py preview                         # package [Unreleased]
uv run python scripts/changelog.py collect --version 11.5.0 --date 2026-12-01            # PyPI v*
uv run python scripts/changelog.py preview --line service          # service [Unreleased]
uv run python scripts/changelog.py collect --service-version service-v0.1.0-rc.3 --date 2026-12-01
```

`collect` appends each fragment to its `###` subsection of `[Unreleased]` (creating the
subsection in the order above if it is missing), ordered by issue number. With `--version`
(or `--service-version`) it renames that section `## [X.Y.Z] - DATE` (or
`## [service-vX.Y.Z] - DATE`) under a fresh, empty `[Unreleased]`; it refuses
to cut an empty section unless you pass `--allow-empty`. Write or adjust the section's
opening paragraph in the same pull request; a service section names the package version it was
built and tested against (ADR 0004, decision 2) and links its dated notes page.

Tag the release pull request's **merge commit**, not a later `main`: `publish-release.yml` runs
`scripts/changelog.py release-check --version X.Y.Z` before it builds, which refuses a
pending fragment (one that merged after the release pull request belongs to the next
release) and a version without its section. A `workflow_dispatch` run checks pyproject's
version the same way. For a service release, run
`scripts/changelog.py release-check --service-version service-vX.Y.Z` on the commit before you
tag it.
