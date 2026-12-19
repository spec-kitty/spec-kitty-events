# Agent Guide: open-kitty/spec-kitty-events

This repo is `open-kitty/spec-kitty-events` (formerly `spec-kitty/spec-kitty-events`), the only development line for the package.
The former `EXPERIMENTAL-spec-kitty-events` fork is fully merged here and archived
read-only; its issue and PR numbers cited in the changelog, docs, and docstrings still
refer to that archive. The repo also hosts the events-domain Java services
(`service/` and `contracts/`, from cutover), released on a `service-v*` line separate
from the package `v*` line ([ADR-0002](./docs/adr/0002-events-domain-owns-its-services.md)).
The repo follows the `EXPERIMENTAL-spec-kitty-*` programme
process. There is no pre-programme
branch ladder here: **`main` IS the integration branch** — every PR targets `main`,
nothing deploys on merge except the docs site (`docs-site.yml` publishes GitHub Pages on
a push to `main` that touches `docs/**`, `site/**`, `contracts/**`,
`src/spec_kitty_events/schemas/**`, `src/spec_kitty_events/producer_contract/**`,
`scripts/schema_pages.py`, `scripts/schema_pages_map.json`, `scripts/docs/requirements.txt`,
`scripts/docs_index.py` or the workflow itself; changelog fragments never count), and nothing on GitHub enforces
anything beyond the operator's ruleset on `main`: required checks only (`acceptance`,
`service-gate`, `docs-build`), "up to date before merging" off,
no merge queue. `ci.yml`'s `suite` is not required, and a `pr:pause-ci` label pauses a PR's CI
(`pr-pause-ci.yml`; ADR 0005 D3, amended 2026-11-02, #177). The `cross-repo-harness-tests`
check, and with it the fork-PR harness re-run of #95, was retired on 2026-12-15: its harness
repository stays outside open-kitty
([contributing guide](./docs/guides/contributing.md#pull-requests-from-forks)). The deterministic CI suite is
`.github/workflows/ci.yml` (`make test-full` on a GitHub-hosted runner, #341); the other workflows run the
acceptance check (`acceptance.yml`)
and the daily read-only release-protection audit
(`release-protection-audit.yml`), build and deploy the docs site, and
publish the package as a GitHub release on `v*` tags (`publish-release.yml`; no longer
to PyPI, #339). `service.yml` runs the Gradle build (`./gradlew verifyAll`: the Java
binding with its Cucumber-JVM `@jvm` scenarios, the services under `service/` and the contracts)
on `main` pushes that touch the Java, Gradle, service, contract, producer-contract or
`tests/scenarios/` paths, and on every pull request, where its `detect` job
skips the build unless the change touches those paths; through the same workflow,
`service-release.yml` (`service-v*` tags) builds, attests and publishes the service releases
([ADR-0003](./docs/adr/0003-gradle-build-and-service-release-line.md)).
The binding process is the rules below. They restate, as this repository applies them, the
programme constitution's §5–§9 (`EXPERIMENTAL-spec-kitty-planning/PROGRAM.md`). That repository
is not readable from open-kitty sessions, so treat the `PROGRAM.md` section numbers cited here and
elsewhere in this repository as historical references. Apply the rules as restated here; where
a question turns on a part of `PROGRAM.md` they do not carry, ask a maintainer rather than infer it.

- One issue → one branch (`issue-<n>-<slug>`, cut from `main`) → one PR targeting `main`.
  Never push to `main`; implementers never merge (§9).
- A mission covering several issues may land as one branch and one PR that closes them all
  (a maintainer ruling relaxes the one-issue-one-PR rule; the ruling is recorded in the
  mission's spec or research record).
- Run every test you write or change plus your blast radius, and record in the PR the
  commands, their results, and what they leave unverified (§6, extended by #326). Do **not**
  run a whole-repo suite before opening the PR — that is ci.yml's `suite` job (`make test-full`).
- Record the change as a fragment in the folder of the line it ships on:
  `docs/changelog/unreleased/<issue>-<slug>.md` for the package (`v*`: `src/`, schemas, fixtures,
  `java/`), `docs/changelog/unreleased-service/<issue>-<slug>.md` for the services (`service-v*`:
  `service/`, `contracts/`, the service release); a change on both lines adds one to each. Never add
  entries to `[Unreleased]` in `CHANGELOG.md` or `service/CHANGELOG.md` by hand — only the release
  PR's `scripts/changelog.py collect` (`--version` or `--service-version`) writes their subsections
  ([ADR 0005](./docs/adr/0005-parallel-landing.md), [ADR 0004](./docs/adr/0004-dual-artifact-line.md)
  amendment of 2026-11-29, `docs/changelog/unreleased/README.md`).
- Review in proportion to the change's risk. The charter's deliberate compatibility review of
  any change to envelopes, payload fields, schema versioning or conformance fixtures stays
  mandatory (`.kittify/charter/charter.md`). The adversarial squad is a recommended way to
  carry out a review, not a mandated gate (catalog `DIRECTIVE_046`, which this charter does
  not select). Use it where the change carries risk: a contract, schema, fixture,
  compatibility, release or security change. A smaller change may get a lighter review. The
  implementer states the change's risk in the PR; the merging maintainer may ask for a fuller
  review. In the PR, describe the review actually performed and the limitations that
  materially affect confidence in its conclusions. Sharing a model, session or briefing with
  the author does not by itself make a review not independent, and differing in them does not
  by itself make it independent. Fix blocking findings (those the reviewer marks must-fix,
  conventionally `[MAJOR]`) before merge and file the rest as issues. This departs from
  PROGRAM §7's "exactly one adversarial-squad review per PR", by operator ruling of
  2026-12-08 (#326). Merging stays as §9 sets it (implementers never merge); no approving
  review is enforced on GitHub (`.github/CODEOWNERS`). `ci.yml`'s optional `suite` job runs
  on a PR only once it carries `squad:passed` or `squad:exhausted`; a PR reviewed without the
  squad may add the label by hand or rely on the required checks.
- On exe.dev VMs use `gh api repos/<owner>/<repo>/...`, not `gh pr` / `gh issue`
  (the planning repo's `bin/GH-API.md` gave the details; it is not readable from open-kitty sessions).

## Engineering directive: Purpose before proxy

Binding by operator instruction of 2026-12-08 (#326). Where other guidance in this repository
conflicts with it, the directive wins. These stay in force regardless: the required checks,
the conformance gate, and the release gates and protections. The foundation pack is getting the
directive's authoritative text. Once it lands there, this section shrinks to a pointer. Until
then, the text is held here verbatim:

> Engineering practices exist to realise benefits. Observable adherence is not a substitute for those benefits.
>
> **Verification**
> - Verify meaningful behaviour, contracts, architectural boundaries and operational guarantees.
> - Prefer verification that remains valid under behaviour-preserving implementation changes.
> - Do not introduce tests solely to increase coverage, mutation scores, test counts or other quantitative indicators.
> - Do not assert incidental implementation names, private structure or interaction sequences unless they represent an intentional guarantee.
> - Preserve meaningful negative cases and evidence that verification can detect relevant failures.
>
> **Engineering practices**
> - Use test-first development where it provides useful feedback, design discovery or defect reproduction.
> - Do not retrospectively manufacture procedural compliance.
> - Report the actual development sequence and evidence honestly.
> - Treat recommendations as recommendations unless their applicable governance explicitly establishes an obligation.
>
> **Enforcement**
> - Distinguish the importance of an expectation from the appropriate consequence of deviation.
> - Exercise explicitly permitted discretion.
> - Do not introduce additional enforcement merely because an expectation exists.
> - Establish whether an existing actor, mechanism or boundary already provides the necessary protection.
> - Escalate consequential ambiguity rather than inventing additional obligations.
>
> **Complexity**
> - Before introducing a compensating mechanism, investigate whether the generating constraint can be removed, simplified or relocated.
> - Prefer a single authoritative representation of a rule where practical.
> - Consider the maintenance burden introduced by implementation and verification together.
> - Do not undertake unrelated historical cleanup merely to demonstrate compliance with this directive.
>
> **Evidence and authority**
> - State what verification establishes and what remains unverified.
> - Do not describe delegated review as independent without describing the review actually performed and its limitations; a different actor, session or model does not by itself establish independence.
> - Technical permission does not establish delegated decision authority.
> - Existing integrity protections, mandatory checks and release requirements remain in force.
>
> The objective is improved engineering outcomes, not additional compliance artefacts.
> No separate attestation, checklist, test suite or recurring report is required merely to demonstrate adherence to this directive.

## Commands

| Purpose | Command |
|---|---|
| Implementer blast-radius baseline | `make test-fast` |
| Whole suite with coverage — ci.yml's `suite` runs it | `make test-full` |
| Packaged conformance gate — every PR | `uv run pytest --pyargs spec_kitty_events.conformance` |
| Lint (whole repo, part of "Tests run") | `ruff check . && ruff format --check .` |
| Changelog fragments of both lines well formed, neither `[Unreleased]` hand-edited (both in `make lint`) | `uv run python scripts/changelog.py check && uv run python scripts/changelog.py guard` |
| Java build and tests, every Gradle module (binding, services, contracts), with the contract bundle — part of `make test-full` | `make test-gradle` |
| The same by hand: export `CONTRACT_BUNDLE` and `CONTRACT_BUNDLE_SHA256` first ([runbook §5](./docs/guides/service-cutover-runbook.md#5-verification)) | `./gradlew verifyAll` |
| Java binding check alone, through the JDK 25 helper | `make test-java` |
| Docs frontmatter and source links (doc-toolkit 0.8.2, natively excluding the changelog fragments) | `cd site && npm run validate` |

The conformance gate is the packaged contract other repos consume; the in-repo suite does
not collect it, so run it explicitly on every PR.

## Documentation

`docs/` follows the DocKitty convention; start at [`docs/README.md`](./docs/README.md).
Each section's `README.md` is its index and carries frontmatter (`title`, `description`
≤ 180 chars, `doc_status`, `updated`, plus `type`/`kind`). Validate locally from `site/`
with `npm run validate`, which runs the published doc-toolkit 0.8.2's
`validate-frontmatter` and `check-links` against `../docs` with
`--exclude ../docs/changelog/unreleased --exclude ../docs/changelog/unreleased-service`; the site
build excludes the same folders through `exclude:` in `site/astro.config.mjs`. Both hold changelog
fragments, not pages, so no docs gate flags them (ADR 0005, amended 2026-11-03;
toolkit ADR-0070's native `exclude`).


<!-- spec-kitty:orientation -->
**Spec Kitty v4.0.0rc8** — project: spec-kitty-events (healthy)

Two usage patterns:
- **Full mission** (spec → plan → tasks → implement → review → merge):
  trigger: "spec out", "create a mission", "write a spec", "plan this"
  → run `/spec-kitty.specify`
- **Lightweight dispatch** (ad-hoc fix, question, or advice — no mission created):
  trigger: "hey spec kitty", "use spec kitty to", "spec kitty <anything>"
  → **ALWAYS run `spec-kitty dispatch "<request verbatim>"` — do NOT answer directly.**
  If you know the right profile, pass it to skip routing:
  `spec-kitty dispatch "<request verbatim>" --profile <profile-id>`
  Reason: `spec-kitty dispatch` loads governance context, routes the request,
  and opens the Op. Skipping it produces ungoverned, untracked responses.
  After finishing the work, close the Op with the command printed in the capsule
  (`spec-kitty profile-invocation complete --invocation-id <id> --outcome <done|failed|abandoned>`).
<!-- /spec-kitty:orientation -->
