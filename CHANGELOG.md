# Changelog

All notable changes to spec-kitty-events will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

This is the package line's changelog (`v*`, released as GitHub releases, with the Java binding). The services'
`service-v*` line has its own, [`service/CHANGELOG.md`](service/CHANGELOG.md) (ADR 0004).

## [Unreleased]

## [12.0.0] - 2026-12-16

Major release. It ships:
- the move of the CloudEvents identifiers to `org.open-kitty`: event `type`s, the `dataschema`
  base and the registry's `type_prefix`, with no alias for the old values (see Breaking; #334);
- `diary.reduce`'s refusal of rows the contract does not type (`wp_id`, `release_runtime_claim`,
  JSON floats), set on `main` as `11.5.1` (#298);
- the organisational move to Open Kitty: the copyright holder, the Java binding's Gradle group
  and the docs toolkit (#332, #335), and repository process changes (#326, #333);
- distribution as a **GitHub release only**: from this version the package is no longer published
  to PyPI. The release `v12.0.0` carries the wheel, the sdist, a `SHA256SUMS` and build
  provenance; install it by the wheel's URL (README) or pin a git SHA. Earlier versions stay on
  PyPI (#339).

`11.5.1` was set on `main` (#298) but never tagged, so its changes first ship here.
`COMPATIBILITY.md` keeps the `11.5.1` and `12.0.0` entries apart, and a consumer moving from
`11.5.0` reads both. The envelope `schema_version` stays `3.0.0`. No `service-v*` release is
built against this version yet; the services carry no event identifiers. Notes:
`docs/changelog/2026-12-16-12-0-0-open-kitty-event-identifiers.md`.

### Breaking

- **Event `type`s and the `dataschema` base move to `org.open-kitty`** (#334). Every
  CloudEvents `type` `ai.spec-kitty.<name>.v<N>` is now `org.open-kitty.<name>.v<N>`, the
  `dataschema` base `urn:ai.spec-kitty:schema:` is now `urn:org.open-kitty:schema:`, and the
  registry's `type_prefix` is `org.open-kitty`. There is no alias for the old values: an event
  carrying an `ai.spec-kitty.*` type no longer decodes. Producers, core included, and consumers
  move in the same release. ADR-0001 records the amendment. This is a contract break, so it
  ships in a major release: core's `spec-kitty-events>=11.5.0,<12` range must not pick it up in
  an 11.x. Event logs persisted with the old prefix fail closed and need rewriting before this
  version reads them.

### Added

- An architecture page for the BDD scenario suite, `docs/architecture/bdd-scenario-suite.md`
  (#122, epic #121). It covers what the suite proves, its layout, the closed tag vocabulary, the
  pytest-bdd and Cucumber-JVM bindings (`jvm-runners.json`, the `events.scenarios` plugin), where
  the required `acceptance` and `service-gate` checks run it, and how to add an area or a JVM
  runner. The architecture index, the section registry and the contributing guide link to it.
  Docs only: nothing changes in the package or its contract.

### Changed

- `spec_kitty_events.diary.reduce` refuses a JSON float in a transition's `event_id`, `wp_id` or `at`, or an annotation's `wp_id` or `at`, with `DiaryError` (#298, operator ruling 2026-11-29). Python's `str(float)` (`1e+16`, `1e-05`, `10000000.0`) has no spelling the write service's fold reproduces, so neither reads such a log. Before, a float transition `event_id`, `wp_id` or `at` reduced (a lone row), and a float annotation `wp_id` or `at` was keyed or sorted by its `str`. No conformance fixture carried one; the fold-differential corpus now holds a refused case for each field.
- `spec_kitty_events.diary.reduce` follows the Events contract for `wp_id` and `release_runtime_claim` (#298, operator re-ruling 2026-12-01). Core's decoder coerces both; the package reader no longer does.
  - A transition or annotation whose `wp_id` is not a string (a number, boolean, `null`, list or object) raises `DiaryError`. Before, a transition kept the raw value as its key and an annotation was keyed by `str(wp_id)`, so `wp_id: 1` on both kinds reduced to two work packages, `1` and `'1'`.
  - An annotation whose `delta.release_runtime_claim` is not a boolean (`1`, `"yes"`, `0`, `""`) raises `DiaryError` instead of being read with `bool()`. `true` releases the claim; `false`, and `null` (read as absent), do not.
  - A writer that emits such rows breaks the contract and fixes its writer. No conformance fixture carries one.
- The agent guidance (`AGENTS.md`, which `CLAUDE.md` links to) adopts the binding
  "Purpose before proxy" engineering directive. The directive's text is held there until
  the foundation pack carries it. The local review rule changes from "exactly one
  adversarial-squad review per PR" to a review proportionate to risk, and a PR must now say
  how independent its review was. `docs/guides/contributing.md` follows. Required checks,
  the conformance gate and release gates are unchanged. Repository process only, with no
  effect on the package (#326).
- **The copyright holder is now Open Kitty Community** (#332). Spec Kitty, Inc. is shutting
  down and the Open Kitty community takes the project over. `LICENSE` and the package's
  `authors` name Open Kitty Community. The licence stays MIT, and contributors keep their own
  copyright.
- **The Java binding's Gradle group is `org.open-kitty`** (#332), so its coordinates are
  `org.open-kitty:spec-kitty-events-java`, previously `ai.spec-kitty`. The binding is not
  published to a registry, so nothing resolves the old coordinates. Its Java package names
  are unchanged.
- **The docs site builds on `@open-kitty/doc-toolkit` 0.8.2** (#335), previously `@spec-kitty/doc-toolkit`
  0.6.0. doc-kitty moved to the `open-kitty` organization, and GitHub Packages ties an npm scope to
  its owner, so `site/package.json`, `site/.npmrc`, the site's imports and the docs-site workflow use
  `@open-kitty`. The toolkit moves two minors as well: the 0.7.0 and 0.8.x behavior (sidebar child
  cap, paged hub listings, print mode, PlantUML rendered by the toolkit) applies to the site.

### Removed

- **The `cross-repo-harness-tests` required check is retired** (#333). Its harness repository
  stays outside the open-kitty organisation, so the check can no longer run. Pull requests,
  forks included, now need `acceptance`, `service-gate` and `docs-build`, and the fork-PR
  harness re-run of #95 is gone. ADR-0005 carries the amendment.

## [11.5.0] - 2026-11-30

Minor release. It ships:
- the events-side write core: the `status_log` encoder and the status-transition parity
  corpus (#160, #161, #155);
- the M2 parity work, including core's unforced edge graph, a narrowing that ships as a minor
  by ruling D4 (see Breaking; #237);
- the optional `profile_source` actor key (#263);
- the claim-fold fixes for spec-kitty/spec-kitty#7794 (#299) and #297;
- the BDD scenario suite (#121).

`11.4.0` was set on `main` by the write core but never tagged, so its changes first ship here.
`COMPATIBILITY.md` keeps the `11.4.0` and `11.5.0` entries apart, and a consumer moving from
`11.3.0` reads both. The envelope `schema_version` stays `3.0.0`. The `service-v*` line records
its releases in `service/CHANGELOG.md` (ADR 0004); `service-v0.1.0-rc.3` is built and tested
against this version. Notes: `docs/changelog/2026-11-30-11-5-0-write-core-edge-graph-claim-fold.md`.

### Breaking

- `validate_transition()` and `reduce_status_events()` now admit exactly core's unforced edge graph (`wp_state.py` at spec-kitty `512567ee`) plus `None -> planned`, in a minor release, `11.5.0` (#237; #231 item 4.6; ruling D4). Unforced edges removed: `for_review -> approved`, `for_review -> done`, `for_review -> in_progress`, `for_review -> planned`, `in_review -> for_review`, `genesis -> blocked` and `blocked -> blocked`. Producers must force those moves with a reason (and a `review_ref` where required), as core does. Force semantics and guards are unchanged. The fixtures `wp-status-changed-unforced-for-review-to-in-progress-with-review-ref-valid` and `lifecycle-wp-status-changed-summary-done-valid` are now forced events (their unforced forms are new invalid fixtures), and `zeitgeist_attrs/valid/wp_status_changed_done_drops_evidence.json` is rerouted from `for_review` to `in_review` in `payload.from_lane` and `expected_attrs.from_lane` (same id, still valid and unforced; Zeitgeist consumers' golden `expected_attrs` change). Three packaged fixtures changed in all. The package docstring now lists `spec_kitty_events.status_log` (#231 item 4.3).

  This narrows the accept/reject boundary (`contracts/versioning-and-compatibility.md` classifies that as breaking); it ships as a minor by ruling D4 (maintainer, 2026-11-09; operator DM-01M758AR, "Full D4"), a recorded exception, because the package mirrors core's write authority. Consequences for consumers: `spec_kitty_events.conformance.validate_event("WPStatusChanged", ...)` now rejects these unforced moves; `reduce_lifecycle_events` (which delegates to `reduce_status_events`) is affected too; historical append-only logs that already hold such unforced moves now reduce differently in `reduce_status_events` (the event becomes a `TransitionAnomaly` and the WP keeps its earlier lane), while `diary.reduce` / `spec_kitty_events.status.reduce`, the reducer core uses, applies no edge check and is unchanged, so the two package reducers can disagree on such history (`force=True` applies to new events only; existing history cannot be rewritten). Whether spec-kitty-saas ingress validates with `validate_event` or reduces with `reduce_status_events` is not verifiable from this repo: consumers must pin `11.5.0` deliberately, and the central CLI-SaaS contract must record the narrowed acceptance (follow-up: #258).

### Added

- The public `spec_kitty_events.status_log` module on the package line — `sanitize_status_row`,
  `encode_status_row` and their refusals — together with the `status_append` conformance
  family, so any binding can produce and check the exact status-row bytes (#160).
- The status-transition parity corpus,
  `src/spec_kitty_events/conformance/status_transition_parity/`: a language-neutral
  `(prior log, tasks files, request) -> outcome` set generated from core's real entry points,
  with the `write-core-parity` CI job keeping it free of drift against the pinned core SHA
  (#155).
- 168 generated schema reference pages on the docs site (#195): one page per payload
  schema under the event families, the shared schemas, the normative envelope and the
  producer-row pages; the three envelope pages label the normative envelope against its
  CloudEvents profile. Each payload page names its registered event type. `scripts/schema_pages.py --check` guards them against drift from the source
  schemas and runs in `make lint` and in the docs build, which now also triggers on
  `contracts/`, `schemas/` and producer-contract changes.
  - Diagrams render at build time in CI from digest-pinned images (ADR-0006) — Mermaid
    through Playwright Chromium and PlantUML through a pinned server container — so the
    published pages carry rendered `.dk-diagram` figures with no client-side drawing.
- A black-box BDD suite for the event contract, first slice (#197, epic #121): Gherkin
  scenarios under `tests/scenarios/<area>/<behaviour>/<behaviour>.feature`, bound by
  pytest-bdd (new in the `dev` dependency group) and run on every PR in `make test-fast` and
  the CI suite. The `envelope/` area (Python binding only) describes the
  `conformance/fixtures/class_taxonomy/` fixtures without copying them: canonical envelopes
  are accepted, invalid ones are refused with the code their fixture pins, an unregistered
  event type is refused, and legacy lanes resolve as pinned. Nothing changes in the package
  or its public API.
  - `scripts/ci/scenario_contract.py` (stdlib only, no JDK) checks the layout, the closed tag
    vocabulary (`@promise:PR-EVENTS-<AREA>-NNN`, unique across the suite; `@wip` with owner
    and start date; the `@jvm` binding tag), that every step binds exactly once, each area's
    `README.md` steps table and its `PROMISES.md` binding declarations. Step definitions are
    read through a registry keyed by binding name; until D3 (#199) or D4 (#270) adds a `jvm`
    source, any `jvm` claim is a `BAD_BINDING_DECLARATION`. Every rule has a broken fixture
    under `tests/fixtures/scenario_contract/`.
  - The required `acceptance` check runs the contract check and the scenarios as named steps
    on every PR, since `ci.yml`'s `suite` is label-gated and not required.
  - The class-taxonomy fixture lister and the eight-class envelope verdict are now shared,
    test-only helpers in `tests/support/`, used by the conformance class, determinism and
    strict-journal tests as well as the scenarios.
- The BDD suite's second slice (#198, epic #121): two new Python-bound scenario areas under
  `tests/scenarios/`, run by the required `acceptance` check with no workflow change. They
  describe the packaged fixtures without copying them, and reuse the `envelope/` step wording
  where it fits. Nothing changes in the package or its public API.
  - `ledger/` holds `persistence.append_event` to the `conformance/fixtures/ledger_append/`
    write contract (#118, #120): an accepted append adds exactly the pinned `expected_line`, a
    refused append leaves the ledger byte-identical (or absent), a torn tail is refused, and
    NaN is refused.
  - `replay/` folds every `lifecycle/replay` and `decisionpoint/replay` stream to the
    `<stem>_output.json` it pins (#119, #120), in file order and with its rows reversed or
    shuffled.
  - The append runner and the stream-to-output pairing are test-only helpers in
    `tests/support/`.
- BDD scenarios for two more contract areas, and the first Cucumber-JVM binding of them (#199,
  scope D3 of #117). `tests/scenarios/upcast/` states how a legacy log row is read into a
  CloudEvent (mapped to the exact golden bytes its corpus case pins, passed through with its
  pinned codes, idempotent, refused in strict use with the first pinned code), driven by the
  upcast corpus groups `cli`, `conformance` and `diary`. `tests/scenarios/compatibility/` states
  the 8.0.0 cutover boundary: `validate_event` accepts what the removed gate refused, and the
  strict journal profile refuses it with the codes each `cutover_boundary` fixture pins.
  - Every `upcast/` scenario is tagged `@jvm` and runs twice on the same feature files: under
    pytest-bdd and under Cucumber-JVM 7.20.1 (the version core's `acceptance-jvm/` uses) against
    the Java `Upcaster`. The new `:java-binding:scenarios` task runs it through Cucumber's CLI as
    part of `check`, so of `verifyAll` and the required `service-gate`; `service.yml` now also
    builds when `tests/scenarios/` changes.
  - `scripts/ci/scenario_contract.py` registers a `jvm` step source: it reads Cucumber-JVM step
    annotations from Java source as text (no JDK), so an `@jvm` step without exactly one Java
    definition fails the required `acceptance` check. A binding may now take several step
    folders (`--steps jvm=DIR` repeated), for D4 (#270).
  - The step helpers stay test-only (`tests/support/upcast_corpus.py`,
    `tests/support/cutover_boundary.py`, C-007); no package API changes.
- A nightly, informational SonarCloud scan for the Python package and the JVM modules
  (#232). `.github/workflows/sonar.yml` runs on `schedule` and `workflow_dispatch` only, never
  on `pull_request`, so it adds no required check: it generates its own Python and JaCoCo
  coverage in the same job from the scanned revision, skips green when `SONAR_TOKEN` is absent,
  and reports the quality gate in the run summary. See `docs/guides/contributing.md`.
- `diary.decode_actor` accepts an optional fifth key `profile_source` on the structured
  status actor: `{role, profile, tool, model}` or those four plus `profile_source` ∈
  {`invocation`, `flag`, `agent_string`, `wp_frontmatter`, `null`}, `null` exactly when
  `profile` is `null` (core's rule). Unknown keys and sources still fail closed. The producer
  contract's `actorbinding` (`lane.transitioned.v1`, `wp.innerstate.changed.v1`) and the
  registry's lifted `actor` schema gain the same optional member, so the Python and Java
  CloudEvents validators accept it too. New valid and invalid producer-row fixtures, a
  status-diary replay golden, eleven upcast corpus cases and the packaged decoder/schema parity
  gate `conformance/test_status_actor.py`. Unblocks core spec-kitty/spec-kitty#6721 (#263).
- BDD suite D4: the `tests/scenarios/status/` area, 16 promises driven by the committed fixtures and corpus, never copying them (#270).
  - `append/`: every `status_append` fixture is appended as its pinned bytes, or refused with its pinned refusal class.
  - `replay/`: every `status_diary/replay` stream reduces to its recorded output, in its recorded, reversed and a shuffled order.
  - `transition/`: the parity corpus is well formed, names its refusals from the closed vocabularies, and reaches every reason or explains it in `unreachable.json`. `validate_transition`'s edge check admits exactly the edges the corpus accepts unforced (of those, only the review-rejection family still needs force, as documented), refuses every illegal twin unless forced, and refuses every one-request case the corpus refuses as `illegal_transition`.
  - `actor/`: the 4-key and 5-key structured status actor decode to themselves, and the `profile_source` null-ness and unknown-value fixtures are refused, by the decoder and the `actorbinding` schema alike.
  - Cucumber-JVM binds two promises against the services, through `verifyAll` and `service-gate`: `APPEND-003` (`@jvm`) against `service/event-log`'s `StatusRowEncoder`, and `TRANSITION-007` (`@jvm-only`: there is no Python write fold) against `service/command-cli`'s authority over every domain-layer parity case.
- BDD suite: JVM runners are scoped (#284). `tests/scenarios/jvm-runners.json` names each Cucumber-JVM runner's Gradle project, glue package and areas. The new build-logic plugin `events.scenarios` registers each project's `scenarios` task from it (`:java-binding`, `:event-log`, `:command-cli`), and the contract check reads it too: a runner's Java steps serve only its areas, a JVM-claiming scenario outside every runner is `JVM_SCENARIO_NOT_RUN`, and a malformed registry, a missing glue folder or overlapping areas is `BAD_RUNNER`. The `acceptance` contract step passes the registry.
- BDD suite: the `@jvm-only` tag and the `jvm` promise Binding, for a promise only the JVM services implement, the mirror of an area bound in Python only. The contract check binds such a scenario against the `jvm` step source alone, pytest-bdd skips it, and it never combines with `@jvm` (operator ruling on #289).
- BDD suite: the `@manual` tag, with a required non-empty `@manual-reason:<text>`, for a specified promise this repository's CI cannot run (a host, OS, peer or operator-run step it lacks). It does not gate, pytest-bdd skips it with its reason (only when both tags are present), it never combines with `@wip`, a reason never appears without it, neither tags an `Examples:` block, and its promise keeps Binding `manual` in `PROMISES.md` (#276).

### Changed

- `java/` now builds with Gradle: a root Kotlin DSL build (Gradle 9.8.1, `build-logic/`
  conventions, a version catalog, strict dependency verification). Run it with
  `./gradlew verifyAll` or `make test-java`. Maven is removed. The binding's dependencies and
  test count are unchanged.
- `.gitignore` ignores the Gradle build output (`.gradle/`, `build/`, `build-logic/build/`,
  `java/build/`) in place of Maven's `java/target/`.
- The docsite uses `@spec-kitty/doc-toolkit` 0.5.0 (was 0.4.0).
- `.gitattributes` checks out `*.bat` (`gradlew.bat`) with CRLF line endings.
- `.dockerignore` ignores the Gradle build output (`**/.gradle`, `**/build-logic/build`,
  `**/java/build`) in place of Maven's `**/java/target`.
- BDD suite coverage hardening (#121):
  - `PR-EVENTS-LEDGER-002` is now proven over a non-empty ledger for a validation refusal, and
    the packaged `ledger_append` runner checks each document's keys and that a
    `LedgerValidationError` document over a well-formed ledger exists (#279).
  - Every document pinning `LedgerTornTailError` must carry a non-empty `existing_ledger` that
    does not end in LF, checked in the packaged runner and in the `ledger/` selection step (#280).
  - `tests/support/ledger_append.py` types its built input as `persistence.LedgerInput` instead
    of silencing mypy (#282).
  - Each Cucumber-JVM `scenarios` task fails unless Cucumber ran exactly as many scenarios as the
    `@jvm`/`@jvm-only` tags select, asked of `scripts/ci/scenario_contract.py --jvm-count <project>`
    (outline rows counted one each), and drops every `CUCUMBER_*` environment variable before it
    starts. The task now needs `python3`, or `-Pscenarios.python=<exe>` (#286).
  - The `upcast/` area binds the `edge` and `transport` corpus groups, in Python and on the JVM:
    new promises `PR-EVENTS-UPCAST-008` to `010`, and `edge`/`transport` rows for `006` and `007`,
    so the strict-use `ALREADY_CLOUDEVENT` exemption runs; a guard fails if a corpus group goes
    unbound or no strict-use case pins that code (#287).
- The BDD scenario contract check (`scripts/ci/scenario_contract.py`) refuses more and checks
  more (#302, #304, #305, #306): any tag on an `Examples:` block, a `jvm-runners.json` entry the
  Gradle build would not run, and a Java regex step that `java.util.regex` would refuse; and it
  now checks the set of JVM scenarios that ran, not only their number.
  - No tag may sit on an `Examples:` block (`EXAMPLES_TAG`). pytest-bdd 9 turns such tags into
    raw pytest marks, so none works there: `@promise:` and `@defect:` raised
    `PytestUnknownMarkWarning`, and a promise on Examples alone satisfied `MISSING_PROMISE`.
    The tag reaches no row (#302).
  - Each Cucumber-JVM `scenarios` task compares the set of scenarios that ran, not only their
    number. A new `scenarioPickles` task writes `scenario_contract.py --jvm-pickles <project>`:
    each selected scenario as the JUnit XML names it (Feature name, plus the long pickle name
    with `#<block>.<row>` for an outline row). The `scenarios` task declares that file as an
    input and fails on any scenario missing from the report or not expected in it. The check
    refuses two selected scenarios of one runner under one name (`DUPLICATE_JVM_PICKLE`). The
    count check stays, and no counter is kept in the registry (#304).
  - Runner entries are refused (`BAD_RUNNER`) in these cases (#305):
    - a second entry names the same project;
    - `testSources` is not the project's own `src/test/java`, which also refuses a folder that
      belongs to a nested project;
    - the plugin is only declared (`apply false`, `.apply(false)`, `version "…" apply false`);
    - a `projectDir` is set in a form the check cannot read, for a project a runner names.
    The settings reader also reads Kotlin's nested block comments and a Groovy `include` that
    continues onto the next line.
  - Regex-mode Java step expressions are refused (`UNSUPPORTED_EXPRESSION`) where
    `java.util.regex` refuses them and Python does not. That covers a `{` that does not start a
    quantifier, so `^I have {int} cukes$` and `{,n}`; an illegal repetition range; an unclosed
    nested class; `(?P`, `(?#` and `(?(`; and Python's inline flags `a` and `L`. Both modes
    compile with `re.ASCII`, as Java's `\d`, `\w` and `\s` are ASCII, so `{int}` and `{word}`
    match as in Cucumber; an inline `(?u)`, which ASCII mode cannot express, is refused too.
    The Java/Python gaps that remain are listed in `tests/scenarios/README.md` (#306).
- The BDD scenario contract check (`scripts/ci/scenario_contract.py`) is stricter, closing six
  review minors of #121 in one pull request (#281, #285, #288, #290, #291, #295).
  - Java step expressions are read by a port of cucumber-expressions 17.1.0 (the version the
    Gradle build pins), so the check accepts and refuses what Cucumber does: the `{float}`
    regex is Cucumber's (`2.` and `1e5` no longer match; `1,000.5` does), only whitespace and
    `\ / { } ( )` can be escaped, an alternative made only of optionals is refused, and
    whitespace may stand inside an optional (#285).
  - `check_tree()` called without step sources reads what the CLI reads: `python`, plus the
    JVM runners of `tests/scenarios/jvm-runners.json` for the real tree only. The CLI no longer
    loads the real registry for a `--features` fixture tree. The acceptance no-JDK workflow
    test also forbids `java ` and `sdk` (#288).
  - `@wip`, `@wip-owner:` and `@wip-since:` on an `Examples:` block are refused (`EXAMPLES_TAG`):
    pytest-bdd turns them into raw marks, so the row failed instead of running as an xfail
    (#290). `@manual` with `@jvm` or `@jvm-only` is refused
    (`MANUAL_WITH_JVM`) instead of silently dropping the JVM claim (#291).
  - Each `jvm-runners.json` entry is checked against the Gradle build: its project is included
    in `settings.gradle.kts`, its `testSources` lie in that project's directory, and the
    project's build file applies `id("events.scenarios")` (#295).
  - `tests/scenarios/README.md` states that a shared step wording may be bound per area, with
    the area README saying what it means there (#281).
- Pull requests record their changelog entry as a fragment,
  `docs/changelog/unreleased/<issue>-<slug>.md`, instead of editing `CHANGELOG.md` (#175,
  ADR 0005), so parallel pull requests stop colliding on `[Unreleased]`. The folder holds
  entries, not pages: the docs build leaves it out.
  - `scripts/changelog.py` checks the fragments, previews `[Unreleased]`, and `collect`s
    them into `CHANGELOG.md` at release time in the existing shape; the released history is
    untouched.
  - `make lint` runs `check` and `guard`; `guard` fails a pull request that edits
    `[Unreleased]` by hand.
  - `publish-pypi.yml` runs `release-check` before it builds (no pending fragment, a section
    for the tagged version) and pins its actions by commit SHA, per the charter's Quality Gates.
- The page lists in `docs/changelog/README.md` and `docs/adr/README.md` are generated from
  the pages when the docsite builds (`scripts/docs_index.py`, #176, ADR 0005), so a pull
  request that adds a changelog page or an ADR no longer edits either index. `make lint`
  runs `--check`, which keeps the committed index free of a hand list.
- The required-check workflows report on every pull request (#177, ADR 0005 D3).
  - `service.yml` and `docs-site.yml` drop their pull-request path filters so `service-gate`
    and `docs-build` always report; an in-job diff of the PR's SHAs skips the heavy work when
    the change misses their paths.
  - A `pr:pause-ci` label pauses a PR's CI (`pr-pause-ci.yml`, as in core).
  - Every action in the changed workflows is pinned by commit SHA.
- The repository does not use a GitHub merge queue (#177, ADR 0005 D3, amended 2026-11-02): in
  core a queue duplicated CI runs instead of avoiding reruns. No workflow runs on `merge_group`.
  The ruleset on `main` requires the checks `acceptance`, `cross-repo-harness-tests`,
  `service-gate` and `docs-build`, with "up to date before merging" off. `ci.yml`'s `suite`
  keeps its squad-label gate and is no longer a required check, so it no longer runs on
  `opened` and `ready_for_review`.
- The docs site now runs on doc-kitty 0.6.0 (#181), whose native exclusion keeps
  `docs/changelog/unreleased/` out of the site: the loader `exclude:` in
  `site/astro.config.mjs` drops the folder from routes, sidebar, search, sitemap, rss,
  llms.txt and the ADR hub, and the local gates skip it through `--exclude` in
  `npm run validate` (toolkit ADR-0070). The docs-site workflow's stopgap that removed
  the folder from its checkout is gone; fragments are now excluded natively everywhere.
  - ADR 0005 carries a dated amendment recording that the fragments folder holds entries,
    not pages, and that no docs gate flags it any more.
- Changelog fragments may use `section: Compatibility` (#186). `collect` writes it last
  under `[Unreleased]`, where every released section that has one already carries it.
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
- The packaged status-transition parity corpus
  (`spec_kitty_events.conformance`, `status_transition_parity/`) gains eight `oracle: protocol`
  cases for `policy_metadata.wp_window` (#229), so it has 266. No event schema, payload model or
  accept/reject boundary changes; the write service that relays the key ships on the `service-v*`
  line (`service/CHANGELOG.md`).
- The packaged `spec_kitty_events.conformance` `status_transition_parity` corpus gains an
  optional `implementationEvidencePresent` key (boolean or null) on a request unit, in
  `case.schema.json`, `status_transition_parity/README.md` and `conformance/README.md`. It is
  core's request-only `implementation_evidence_present`: it is never part of a unit's rows.
  `scripts/conformance/generate_transition_parity.py` passes it to core's `emit_status_transition`
  and names it on the wire unit only when a case sets it. Five oracle-backed cases are added,
  generated by running core at the pinned SHA: `guard-evidence-explicit-false` (refused with
  `implementation_evidence_required`), `guard-evidence-explicit-true`,
  `guard-evidence-explicit-true-subtasks-incomplete` (refused for subtasks, so the field never
  affects that half), `guard-evidence-explicit-false-forced` and
  `guard-evidence-explicit-false-other-transition` (both accepted). `unreachable.json` drops its
  `partial` entry for `implementation_evidence_required`, because both halves are now reached, and
  restates why no wire request can produce `workspace_context_required`. Consumers that validate
  units against their own copy of the schema must allow the new key (#236; #224).
- `spec_kitty_events.status_log` now sanitises tuples recursively, as core's sanitiser does, so a PII key inside a tuple-held object is dropped (#237; #231 item 4.1).
- `encode_status_row` and `sanitize_status_row` refuse unencodable input with typed errors: new `IntegerTooLarge` (an integer past the interpreter's int-to-str digit limit, no longer misreported as `NonFiniteNumber`), `NonStringKey` and `UnsupportedValue`, all `StatusRowRefused` subclasses. `NonFiniteNumber` is raised only for non-finite floats. Core leaks a bare `ValueError`/`TypeError` for oversized integers and non-JSON values, but for non-string keys (`int`/`float`/`bool`/`None`) core's `serialize_event_line` coerces them through `json.dumps` and writes the row, as the `11.4.0` encoder did; `NonStringKey` is a deliberate narrowing, and none of these inputs is reachable from `json.loads` (#237; #231 item 4.2). Oversized integers now raise `IntegerTooLarge` instead of `NonFiniteNumber`.
- Session timestamps are parsed with the CPython 3.11 `fromisoformat` port on every interpreter, instead of the interpreter's own `fromisoformat` on 3.11+. Output on 3.11+ is now core-exact for malformed or edge-case session timestamps (for example `+00:00:00.000001`), and bytes no longer differ between 3.10, 3.11 and 3.13; on 3.11+ the `session_duration_s` bytes for some malformed timestamps change from `11.4.0` (#237; #231 item 4.4).
- **The nightly Sonar scan now sees coverage for every Java module and imports every module's JaCoCo report (#234, #235).**
  - Before: only `service/` and `service/command-cli/` produced JaCoCo XML, so `java/` showed zero coverage; library types came from the whole `modules-2` cache glob; the workflow scanned after a cancel, passed an unused `GITHUB_TOKEN` to the scan, and did not say in its step summary which build steps failed.
  - After: `./gradlew verifyAll` writes one JaCoCo XML per Gradle project with main sources, the collect step warns for each missing report and lists the imported reports, the scan resolves library types from explicit Gradle classpaths (`sonarLibraries`, with a warned fallback to the cache glob), the analysis steps use `!cancelled()`, the scan carries `SONAR_TOKEN` only, and the step summary lists each failed build step. `tests/test_sonar_workflow.py` pins these properties. The scan stays informational and no coverage gate changed.

### Fixed

- A pull request from a fork no longer fails the required `cross-repo-harness-tests` check: GitHub
  withholds the secrets the harness needs from fork runs, so the gate job is skipped there (a pass
  to the required check) and a `cross-repo-harness-tests deferred (fork PR)` job reports it. A
  maintainer reviews the fork diff, then runs the harness on an upstream branch at the same head
  before merge (`docs/guides/contributing.md`, "Pull requests from forks"); no workflow hands a
  secret to fork code on its own (#95).
- The agent guide (`AGENTS.md`) no longer says `service.yml` runs on a merge group, a leftover
  of the merge queue that #177 removed (#191).
- `spec_kitty_events.diary.reduce_parsed` no longer lets an earlier annotation's `agent`, `shell_pid` or `shell_pid_created_at` replant override a later claim's triple (#297). An `{agent: stale}` annotation, then a re-claim by codex with pid 222, used to reduce to `agent=stale, shell_pid=222`. It now reduces to `agent=codex, shell_pid=222`. A later real claim, ordered after the annotation by `(at, event_id)`, now owns the whole triple over any earlier annotation, released or not, as the spec-kitty/spec-kitty#7794 fix did for `release_runtime_claim`: the annotation's triple replants are skipped, and a slot the later claim did not write keeps its transition-fold value. An annotation ordered after the claim, or with no later claim, replants as before, and the annotation's other slots always fold. The fold-differential corpus (`scripts/conformance/generate_fold_differential.py`) now records each work package's claim triple beside its lane, and adds eight `claim-*` cases, so Python and the write service's Java fold are compared on claim slots. The packaged replay fixture `status_diary_claim_release_order` gains a WP03 that replants an agent before a later claim, and its golden output and upcast cases are regenerated.
- `spec_kitty_events.diary.reduce_parsed` no longer erases a re-claim's `agent`, `shell_pid` and `shell_pid_created_at` when an earlier `release_runtime_claim` annotation folds (spec-kitty/spec-kitty#7794): claim, release, then a re-claim by another agent used to reduce to `agent=None`, `shell_pid=None`, and now keeps the later claim's triple. A release ordered after the claim by `(at, event_id)`, or with no later claim, clears as before.

### Compatibility

- `ledger_append` gains one invalid document, `ledger_append/invalid/invalid_payload_existing_ledger.json`
  (manifest id `ledger-append-invalid-payload-existing-ledger`, `min_version` `11.5.0`): the
  `invalid_payload` input appended over the well-formed ledger `{"prior": 1}\n` is refused with
  `LedgerValidationError`, and the ledger is left byte-identical. Additive: no validator, schema
  or accept/reject boundary moves, and the Python reference already behaves this way. A second
  binding that opens, truncates or rewrites the ledger before it validates now fails this
  document; before, every validation refusal started from an absent file. See `COMPATIBILITY.md` (#279).
- The status-transition parity corpus now has 266 cases, and a unit may carry the optional
  `implementationEvidencePresent` key. The packaged `case.schema.json` is closed on the unit
  (`additionalProperties: false`), so a consumer validating against its own copy of the schema
  from an earlier release rejects the five cases that use the key: refresh that copy. `unreachable.json`
  no longer carries a `partial` entry for `implementation_evidence_required`; its `partial` object may
  be empty or absent (#248).
- A status log row whose actor carries `profile_source` is refused by every reader before
  `11.5.0`, which fails the whole reduction. Writers must not emit the fifth key until every
  reader of the log has `11.5.0` as its floor (core raises its floor in
  spec-kitty/spec-kitty#6721). See `COMPATIBILITY.md` (#263).

## [11.3.0] - 2026-10-27

Minor release. It adds the CloudEvents envelope profiles, the full type registry, a
read-time upcaster for legacy log rows, its corpus and a Java binding (#92, step 2 of
spec-kitty/spec-kitty#6117). No 3.0.0 accept or reject boundary changes. The envelope
`schema_version` stays `3.0.0`, and the status-diary reducer is unchanged.

### Added

- `spec_kitty_events.cloudevents`, which provides:
  - `upcast()` and `upcast_line()`, which read a legacy row (the 3.0.0 envelope, diary
    lane and annotation rows, and CLI lifecycle, decision, journal and retrospective rows)
    as a CloudEvent. They never rewrite it. In strict use they raise `UpcastError`; in
    permissive use they pass the row through with a named issue.
  - `canonical_bytes()`.
  - `validate_cloudevent()` (non-normative; needs the `conformance` extra).
  - `diary_row()`.
- Registry entries for the eight strict types that had none (`mission.started.v1`,
  `mission.completed.v1`, `mission.cancelled.v1`, `mission.closed.v1`,
  `mission.phase.entered.v1`, `wp.review.rolledback.v1`, `harness.observed.v1`,
  `work.observed.v1`), with their data schemas and fixtures. Every entry gains a `transport`
  mapping from the 3.0.0 envelope.
- The read envelope profile (`envelope.read.schema.json`, `composed/read/`, and
  `row_schema(..., profile="read")`).
- The upcast corpus (`producer_contract/fixtures/upcast/`, 363 cases) and its packaged gate,
  including equal reduced state on every status-diary replay fixture. It is regenerated and
  checked by `scripts/generate_upcast_corpus.py`.
- A Java 25 binding (`java/`, Maven, not published) that runs the same corpus, and
  `make test-java`, which is part of `make test-full`. `scripts/ensure_jdk25.sh` provisions
  Temurin 25 when no JDK 25 is present.

### Changed

- **The `LICENSE` copyright holder now reads `Spec Kitty, Inc.`** It briefly read
  `Spec Kitty, Inc. and contributors` (#47). The Repo Licensing Policy settles the
  holder line as the legal entity alone and rules out contributor-style holders, so
  this repo no longer differs from the rest of the org. The MIT grant and warranty
  disclaimer are byte-for-byte unchanged, and contributor copyright is unaffected:
  the holder line never conveyed it, and git history remains the record.
- ADR 0001 is Accepted with every question decided: writers switch on the 4.0 GA critical
  path (3a), a later major retires `3.0.0` (3b), the further choices are confirmed, and the
  reducer's switch to Lamport ordering is post-GA.
- The non-normative producer contract's `dataschema` base is now
  `urn:ai.spec-kitty:schema:`, replacing the placeholder `https://schemas.example.invalid/`.
  The existing envelope schema is the write profile, and the `INTERIM` markers are lifted.
- The lane data schema gains an optional `summary` member, taken from the 3.0.0 payload.

## [11.2.1] - 2026-10-19

Patch release. No model or schema changes its accept or reject boundary, and the envelope
`schema_version` is unchanged.

### Changed

- `strict._REQUIRED_SCHEMA_VERSION` is bound to `lifecycle.SCHEMA_VERSION`, one source for
  the value, pinned by a unit test.
  ([#130](https://github.com/spec-kitty/spec-kitty-events/issues/130))

### Added

- Invalid conformance fixtures for `GatePassed`, `BuildRegistered` and `BuildHeartbeat`.
  ([#132](https://github.com/spec-kitty/spec-kitty-events/issues/132))

## [11.2.0] - 2026-10-19

Minor release, additive. One new producer-row kind and two exported RACI actor-id sentinel
constants; no existing schema, fixture or model changes its accept or reject boundary, and
the envelope `schema_version` is unchanged.

### Added

- **Producer row `run.decision.timeoutexpired.v1`** (type
  `ai.spec-kitty.run.decision.timeoutexpired.v1`, legacy discriminator
  `DecisionTimeoutExpired`). Its `data` schema mirrors core's `TimeoutExpiredPayload`, with
  valid, invalid and legacy-invalid row fixtures and generated composed schemas. The
  registry now holds 28 row kinds. The name drops the underscore because the registry's
  name grammar is `[a-z0-9]` segments (as in `capturefailed`).
  ([#134](https://github.com/spec-kitty/spec-kitty-events/issues/134))
- **Cross-anchor test** `tests/test_decision_timeout_producer_row.py`: the row and the
  `DecisionTimeoutExpired` payload schema must agree on property names, required members,
  enums and bounds, and the two deliberate differences are pinned (row `actor_id` nullable,
  operator ruling R2; row `raci_snapshot` an open object).
- **RACI actor-id sentinels.** `HUMAN_IN_CHARGE_ACTOR_ID` (`"human-in-charge"`) and
  `UNKNOWN_ACTOR_ID` (`"UNKNOWN"`), exported from `spec_kitty_events` and
  `spec_kitty_events.decision_significance`. A producer that resolves a RACI binding with no
  `actor_id` maps an inferred human binding to `human-in-charge` and any other unattributable
  binding (llm/service with no id) to `UNKNOWN`. `actor_id` stays any non-empty string.
  Two valid `decision_significance` fixtures use the sentinels.
  ([#136](https://github.com/spec-kitty/spec-kitty-events/issues/136))

## [11.1.0] - 2026-10-19

Minor release, additive. No existing schema, fixture or model changes its accept or reject
boundary, and the envelope `schema_version` is unchanged.

### Added

- **Decision-significance events.** New `decision_significance` module with the event types
  `SignificanceEvaluated` and `DecisionTimeoutExpired`, mirroring core's payload models. `SignificanceEvaluated` matches what core persists; `DecisionTimeoutExpired` has no core producer yet and its name is this package's. Also adds the
  `RaciRoleBinding` and `ResolvedRaciSnapshot` models, generated JSON Schemas, and validator
  dispatch. `actor_id` is required and non-empty, which is narrower than core
  (`str | None`); a core follow-up is filed. `RuntimeActorIdentity` is unchanged.
- **Conformance fixtures.** New categories `decision_significance` and `lifecycle`; invalid
  fixtures for 18 lifecycle event types that had none; a lifecycle replay stream with a golden
  snapshot and a packaged runner; valid `WPStatusChanged` fixtures for the genesis, in_review,
  approved, blocked and canceled lanes.
- **`WPStatusChanged` `summary` coverage** on rework and `done` transitions.
  ([#62](https://github.com/spec-kitty/spec-kitty-events/issues/62))
- **Reconciliation record** `docs/architecture/lifecycle-reconciliation.md` covering
  `lifecycle`, `project_lifecycle`, `mission_audit` and `mission_next` against core's use, and
  correcting the stale core pin (`>=11.0.0,<12`, not `>=10.5.1,<11`).
  ([#119](https://github.com/spec-kitty/spec-kitty-events/issues/119))

## [11.0.0] - 2026-10-18

### Breaking

- **Glossary payloads now carry the shapes core emits.** All seven existing glossary payload
  models renamed, retyped or reshaped fields (for example `term_surface` -> `term`,
  `conflicts` -> `findings`, `actor` as an object). Old names are rejected, with no aliases;
  see the field map in `COMPATIBILITY.md`. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **`SemanticConflictEntry` and `semantic_conflict_entry.schema.json` are removed.**
  Use `GlossaryFinding`.
- **`ReducedGlossaryState` and `ClarificationRecord` are reshaped.**
  - `term_candidates` is keyed by `term`; it was `(scope_id, term_surface)`.
  - `term_senses` is keyed by `(scope, term_surface)`; it was `(scope_id, term_surface)`.
  - A new `checkpoints` field holds the latest `StepCheckpointed` per `step_id`.
  - `ClarificationRecord` gains `conflict_id`, which correlates the request and its
    resolution, and its `semantic_check_event_id` becomes optional. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **`LOCAL_ONLY_EVENT_TYPES` is removed**, as 10.8.0 announced. Importing it now raises
  `ImportError`. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **`Event.lamport_clock` is optional.** Code that reads it as an `int` must handle `None`.
  - `event.schema.json` no longer requires it. The strict profile still does, so unclocked
    envelopes are for local ledgers only.
  - Unclocked envelopes sort **before every clocked one**, by `(timestamp, event_id)`,
    the same rule as ADR 0001's total order (`total_order.order_key`).
  - Unclocked envelopes are never concurrent, so each forms a singleton group in the
    conflict, lifecycle and status-rollback grouping.
  - `merge` raises on unclocked input, and `work_replay` refuses it (LW-10).
  - The envelope `schema_version` stays `3.0.0`.
  ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **`status_event_sort_key` returns a 4-tuple.** It now returns
  `(1 if clocked else 0, lamport_clock or 0, utc_timestamp_iso, event_id)`, where the time part is the instant in UTC, instead of
  `(lamport_clock, timestamp_iso, event_id)`. Callers that unpack the tuple or compare it
  with stored 3-tuples must update. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **A deferred decision can now be reopened by a resolve.** Streams that reduced to
  `invalid_transition` now reduce to RESOLVED, and every reduced state carries
  `reopened_from_deferred`. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))

Existing reducer goldens changed only by the added `reopened_from_deferred: false` key. No
committed replay behaviour changed.

### Added

- **`StepCheckpointed` is registered** with a payload model, committed schema and
  conformance entries. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **One canonical ordering key for mixed clocked and unclocked streams**
  (`ordering.canonical_order_key`), used by every in-package ordering site. Unclocked
  envelopes are never concurrent. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **`reduce_decision_point_records`, `DECISION_POINT_TERMINAL_REOPEN` and
  `DecisionPointFoldError`**: decisions written with `append_event` now fold back, and the
  anomaly kind `unfoldable_terminal_combination` reports impossible terminal sets.
  ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))
- **New 11.0.0 conformance fixtures** for glossary, reopen, ordering, unclocked envelopes
  and `ledger_append`. ([#120](https://github.com/spec-kitty/spec-kitty-events/issues/120))

### Removed

- `LOCAL_ONLY_EVENT_TYPES`, `SemanticConflictEntry` and `semantic_conflict_entry.schema.json`.

### Fixed

- **The wheel now ships every conformance fixture.** `ordering/`, `timestamp_semantics/`,
  `dossier/replay/canonical_output_snapshot.json` and `zeitgeist_attrs/README.md` were
  missing from built wheels, so the packaged gate could fail from a clean install.
  `tests/test_wheel_contents.py` now guards the globs.

## [10.8.0] - 2026-10-18

### Added

- **Core's guarded ledger write path now has something to import.** Core imports
  `from spec_kitty_events.persistence import append_event` behind a fail-closed guard,
  but the module did not exist, so every write took core's local fallback. This release
  adds `append_event(event, path)`, the reference write path for a local JSONL ledger.
  - It accepts an `Event`, a flat dict carrying `event_type`, or a registered payload model.
  - It validates strictly and refuses unknown or invalid input before touching the file.
  - It appends exactly one LF-terminated line with a single `O_APPEND` write, and refuses
    a ledger with a torn tail.
  - The new packaged `ledger_append` fixtures pin the line bytes so a second binding can
    be held to them. For JSON-native records the bytes equal core's fallback.

  ([#118](https://github.com/spec-kitty/spec-kitty-events/issues/118))

### Deprecated

- **`LOCAL_ONLY_EVENT_TYPES` is retired as a concept.** `MissionReopened` and
  `FollowUpRecorded` are canonical events and were not added to it. The empty set stays
  exported, with no runtime warning, through 10.x and is removed in 11.0.
  ([#118](https://github.com/spec-kitty/spec-kitty-events/issues/118))

## [10.7.0] - 2026-10-18

### Added

- **Three mission-lifecycle events core emits are now validatable against the packaged
  contract.** `MissionReopened` and `FollowUpRecorded` were modelled in Python but had no
  committed JSON Schema or conformance fixtures (they were "model-layer only"), so a
  consumer could not validate them against the shipped corpus; and `ReviewerSelfApproval`
  was modelled only in the `producer_contract` subsystem, not the lifecycle layer. This
  release adds committed schemas and valid/invalid fixtures for all three plus a
  `ReviewerSelfApproval` payload in `project_lifecycle` (mirroring the committed producer
  row), so the core ledger read-side, SaaS projectors and future bindings validate them
  from one source of truth. Additive and fail-closed; no existing contract changed.
  (mission-lifecycle-reconciliation; [#119](https://github.com/spec-kitty/spec-kitty-events/issues/119))

## [10.6.0] - 2026-10-17

### Added

- **Readers no longer crash on a `skipped` subtask.** A CLI can mark a work-package
  subtask `skipped`, and the shipped `wp.innerstate.changed.v1` schema already allowed
  it, but the Python binding typed subtask values as `Lane`, so `parse_diary` and
  `WPInnerStateDelta.from_dict` raised `ValueError: 'skipped' is not a valid Lane`.
  The new `SubtaskStatus` enum (the ten active `Lane` values plus `skipped`) is now the
  subtask vocabulary; `Status` and the new `SubtaskValue` alias point at it. The input
  alias `not_applicable` is accepted on parse and normalized to `skipped`; it is never
  serialized. Any other unknown value still raises.
- `is_terminal_subtask()` and `TERMINAL_SUBTASK_STATUSES` report `done` and `skipped`
  as terminal. A `status_diary` replay fixture pins a `skipped` subtask.

## [10.5.3] - 2026-10-17

### Fixed

- **The total-order contract shipped inside the package again matches its canonical
  source (`#110`).** The wheel ships a copy of `contracts/total-order.md` at
  `spec_kitty_events/producer_contract/total-order.md`, and the package guarantees the
  two are byte-identical. A documentation fold (`#108`) updated the canonical file's
  ADR-0001 back-reference from "still Proposed" to "Accepted" but left the packaged copy
  stale, so the copy-equality contract test went red on `main`. The packaged copy is
  re-synced. Packaging only — no validator, schema, fixture or behaviour change.

## [10.5.2] - 2026-10-15

### Changed

- **The status contract now says which backward review moves need `force` and which
  need a review reference (spec-kitty-events#48).** Before, the contract described
  only the review-rejection family (`* -> planned`, which requires `force=True` and a
  `reason`), so consumers could not tell how the `-> in_progress` rewinds from
  `for_review`, `in_review` and `approved` were gated. After, the `status` module
  docstring names them as a second, force-exempt family that requires a non-empty
  `review_ref` (forced or not), nine conformance fixtures pin it, and the status-diary
  reducer documents how it treats each edge: `in_review -> in_progress` and
  `for_review -> in_progress` with a `review_ref` are rejection rollbacks, while
  `approved -> in_progress` is an approved departure judged by `from_lane`
  continuity, which is why consumers must not force it.

### Compatibility

- No validator change and no behaviour change: documentation, contract clarification
  and conformance fixtures only. Envelope schema stays `3.0.0`; patch release. See
  `COMPATIBILITY.md`.

## [10.5.1] - 2026-10-15

### Fixed

- **A real departure from `approved` is no longer lost to a clock-ahead approval
  (spec-kitty-events#101, for spec-kitty/spec-kitty#4941).** `diary._order_transitions`
  sorted lane transitions by `(at, event_id)`, so a non-seed `approved -> …`
  departure (a reviewer's `approved -> in_progress` rejection, or an
  `approved -> done`) that carried an earlier `at` than the `in_review -> approved`
  approval it left — a reviewer whose clock ran ahead, or a teammate's approval
  arriving through `git pull` and the status-log union merge driver, which also
  orders by `at` — sorted before its own approval and was dropped by arm-(ii)
  `from_lane` continuity as causally stale, so a rejection recorded after an
  approval was silently lost and the WP stayed `approved`. A non-seed departure
  from `approved` now has its **sort** `at` lifted to the `at` of the approval it
  followed (`_approved_departure_sort_at`), so it sorts after its approval and
  applies. Each departure first binds to the latest approval stamped at or before
  it; only a departure with no such approval is lifted, so a clock-ahead first
  approval cannot capture a later rework cycle's departure. Rework stamped below a
  lifted departure is carried after it rather than dropped as stale.
  The stored `at` is untouched; the equal-`at` behaviour (spec-kitty-events#87)
  and every un-skewed log are unchanged.

### Compatibility

- Patch-level behaviour change to `diary.reduce` / `reduce_parsed`: only lane and
  verdict values on clock-skewed logs differ. The snapshot shape, the `3.0.0`
  envelope, `validate_strict_envelope`, `spec_kitty_events.Lane`, the
  `#69`/`#81`/`#6061` rulings and the Lamport `reduce_status_events` path are
  unchanged. See `COMPATIBILITY.md`.

## [10.5.0] - 2026-10-14

### Added

- **Producer row schemas and registry (spec-kitty-events#92, for
  spec-kitty/spec-kitty#6185).** New `spec_kitty_events.producer_contract`: a registry of the
  27 row kinds the Spec Kitty producer emits (`ai.spec-kitty.<name>.v1`), one
  self-contained JSON Schema per kind for the CloudEvents `data` member, a minimal envelope
  schema, and loaders; `row_schema()` and `legacy_row_form_schema()` compose the schema of a
  whole CloudEvents line and of the persisted legacy line from those pieces. Producer
  conformance fixtures (valid, invalid, legacy-invalid) ship in the wheel and run under
  `pytest --pyargs spec_kitty_events.conformance`. Non-normative until the ADR 0001 cutover
  release; names, prefix, `dataschema` base and lifted members are interim and await
  maintainer confirmation.
- **Total order over event-log rows.** New `spec_kitty_events.total_order` and
  `contracts/total-order.md`: Lamport clock, then time, then id, then source, with every
  clockless row first, error rows set aside rather than dropped, and deterministic dedupe
  on `(source, id)`; thirteen packaged fixtures (the nine worked examples of
  spec-kitty#6185 and four edge cases). No reducer uses it yet.

### Compatibility

- Minor release: additive modules, data files and fixtures. No existing accept/reject
  boundary moves; the `3.0.0` envelope, `validate_strict_envelope`, the diary reducer and
  `spec_kitty_events.Lane` are unchanged. See `COMPATIBILITY.md`.

## [10.4.6] - 2026-10-13

### Fixed

- **A migrated `done` work package no longer reopens at an equal timestamp
  (spec-kitty-events#87).** When a mission's real `in_review -> approved` and
  `approved -> done` events carried the same `at` timestamp and the `done`
  sorted before its approval by `event_id`, reducing the log dropped the `done`
  and treated the approval as never built upon, so a later rollback-shaped
  `migration:` seed reopened the WP (`done` → `in_progress`, verdict reverting
  to `changes_requested`). `reduce()` / `reduce_parsed()` now order a real
  `approved -> …` after its same-`at` approval, so the equal-`at`
  `approved -> done` applies and settles the approval and the WP stays
  `done`/`approved`. The sort tie-break is the whole fix; `_is_bare_sibling` is
  unchanged.
  Ordering changes only when a same-WP, same-`at` real approval exists; the
  spec-kitty-events#81, spec-kitty#6061 and spec-kitty#6058 outcomes, the
  snapshot shape, the `3.0.0` envelope schema and the Lamport reducer are
  unchanged.

## [10.4.5] - 2026-10-13

### Fixed

- **A rollback-shaped reconstruction seed never takes a lane against the real
  lifecycle (spec-kitty#6061).** A `migration:` seed restating a rejection
  (`in_review -> in_progress|planned|claimed` with a verdict) took the lane
  through the rollback exemption whatever the WP had done since, so a `done` WP
  could be reopened and a compatibility repair back to `planned` overridden.
  `reduce()` / `reduce_parsed()` now apply a rollback seed only when it continues
  the lane in force, or against its bare sibling approval
  (spec-kitty-events#81), or an earlier rollback seed; a seed that loses still
  folds its payload. An applied rollback seed yields to a later real event, and a
  seed never uses the forward-seed-setter exemption. Equal-`at` outcomes no
  longer depend on `event_id` order. Real-against-real arbitration, `force` and
  seedless logs are unchanged, as is the snapshot shape. One verdict change: a
  losing rejection seed followed by a losing approval seed records `approved`
  (it was `changes_requested`). New golden replay
  `status-diary-replay-seed-lane-authority`.

## [10.4.4] - 2026-10-12

### Fixed

- **Migrated missions keep their claim attribution and backfilled verdicts when a
  reconstruction seed loses the lane contest (spec-kitty#6058).** A
  `migration:` seed (`backfill_runtime_state`, `verdict_provenance_backfill`) is
  minted to preserve a work package's historical agent, shell pid, process-start
  baseline and review verdict. When a real event already holds the lane and the
  seed fails the `from_lane` continuity rule, `reduce()` / `reduce_parsed()`
  dropped it whole, so the preserved payload vanished from the snapshot and the
  mission-state audit reported it as drift. The reducer now folds the seed's
  payload even though the seed does not win the lane, per slot and only where no
  real event has written that slot: `agent`, `shell_pid` and
  `shell_pid_created_at` (with the same value acceptance as an applied
  `planned -> claimed`, through one shared helper) and `review_result`. Lanes are
  unchanged and real events always win: a real claim, a real verdict or a real
  verdict-less `in_review` exit keeps its slot whether the seed sorts before or
  after it, a real write of `shell_pid` voids a seed-supplied
  `shell_pid_created_at`, a seed that loses to a same-timestamp rollback folds
  nothing, and no losing seed touches `lane`, `actor`, `last_event_id`,
  `last_transition_at` or `force_count`. Two seeds that share an `event_id` now
  resolve by content (the canonical-minimum row), not by file order. New golden
  replay `status-diary-replay-seed-payload-fold`.

## [10.4.3] - 2026-10-12

### Fixed

- **A backfilled rejection is no longer buried by a bare concurrent approval
  (spec-kitty#4941).** This closes the `approval after rejection` sibling of the
  `10.4.0` (#69) `rejection after approval` mirror. `10.4.1`'s reconstruction-seed
  exemption (a `migration:` seed as current setter must not reject a WP's real
  later lifecycle) was unconditional, so it also lifted arm (ii)'s
  `from_lane`-continuity drop when the seed was itself a committed **rejection**.
  The hazard: a backfilled rejection cycle leaves the WP in `in_progress` (the
  rejection branched off `in_review`), then a bare `in_review -> approved`
  approval carrying no rework between it and the rejection branches off that same
  `in_review` state — it is causally concurrent with the rejection, not a rework
  following it — yet the seed exemption let it win, resolving the WP to verdict
  `approved` when it should stay `changes_requested`. The reducer now narrows the
  seed exemption: it yields to the real lifecycle only for a seed that is a
  forward restatement, never for a seed that is a rollback/rejection, which keeps
  the rejection's authority and drops the concurrent approval regardless of its
  wall-clock `at`. The `10.4.1` #5967 cancel/rework cases are unaffected (their
  seeds are not rollbacks and their real setters are not seeds), and the
  rollback / `force=True` exemptions are untouched. Public API and serialized
  shapes are byte-identical; this is a reduction-decision fix only.

## [10.4.2] - 2026-10-11

### Fixed

- **A migration/backfill reconstruction seed no longer buries a work package's
  real recorded lifecycle (spec-kitty#5967 follow-up).** 10.4.1 generalized
  `from_lane` continuity to every non-rollback current setter. That correctly
  closed the cancel/rework split-brain, but it also let a reconstruction *seed*
  reject a WP's later real transitions: a corpus migration (actor
  `migration:backfill_runtime_state`) seeds e.g. `planned -> claimed` at the
  genesis instant, the real log then records `planned -> blocked -> ... ->
  approved`, and because the seed (applied first by `at`) became the current
  setter every real step carried a `from_lane` that no longer matched the
  seeded lane and was dropped — stranding the WP at the seeded lane. The
  reducer now recognises a reconstruction seed (`_is_reconstruction_seed`: an
  actor identity prefixed `migration:`) and does not let it, as current setter,
  reject a later transition. The seed still sets its own lane when nothing
  supersedes it; it only yields to the WP's recorded live lifecycle when one
  exists. The #5967 cancel/rework fix is unchanged — those setters are real
  decisions, not seeds — and the rollback / `force=True` exemptions are
  untouched.

## [10.4.1] - 2026-10-11

### Fixed

- **The `status.events.jsonl` reducer now enforces `from_lane` continuity for
  every current setter, not only a rollback setter (spec-kitty#5967).** The #69
  precedence fix dropped a causally-stale forward transition (its `from_lane`
  did not match the lane in force) only while the current lane had been set by a
  review *rollback*. Two further split-brain shapes escaped that narrow gate,
  because the current setter was a forward transition: a lead's pushed
  `in_progress -> canceled` was overwritten by a teammate's stale
  `in_progress -> for_review` (current setter = the cancel), and a reviewer's
  pushed `in_review -> planned` rejection that the implementer had already
  reclaimed was overwritten by a second reviewer's stale `in_review -> approved`
  (current setter = the `claimed -> in_progress` rework claim). In both the
  stale event's `from_lane` does not match the lane in force, so enforcing
  `from_lane` continuity for *all* non-rollback setters drops it without
  special-casing cancel or rework. Unchanged: a rollback event is authoritative
  and always applies, `force=True` is the deliberate break-glass override, and a
  genuine forward step whose `from_lane` IS the current lane is unaffected.

## [10.4.0] - 2026-09-24

### Changed

- **The `LICENSE` copyright holder now reads `Spec Kitty, Inc. and
  contributors` (#47).** It previously said `Spec Kitty Contributors`, a
  placeholder that predated the settled legal entity. The line now names the
  legal entity while preserving contributor copyright ownership; the MIT grant
  and warranty disclaimer are byte-for-byte unchanged.

### Fixed

- **The `status.events.jsonl` reducer no longer overwrites a causally-concurrent
  rejection with a later approval (#69).** Before: `reduce()`/`reduce_parsed()`
  arbitrated rollback precedence only when the two competing events shared the
  EXACT SAME wall-clock `at`; a stale `in_review -> approved` approval carrying
  a *later* `at` than an already-committed `in_review -> planned` rejection
  silently won, reverting the WP from `planned` back to `approved`. After: a
  forward transition never overwrites an applied rollback unless its
  `from_lane` matches the lane the rollback left the WP in (i.e. it causally
  followed the rollback rather than branching off the same prior `in_review`
  state) — arbitrated regardless of timestamp ordering. `_is_rollback_event`
  is also widened to recognize `in_review -> planned` (the canonical
  `move-task --to planned` rejection shape), not just the legacy
  `-> in_progress` shape. A genuine rework chain following a rejection is
  unaffected. Every downstream consumer that reduces the diary (the CLI, the
  SaaS repo dossier) inherits the corrected precedence; the new packaged
  conformance fixture pair `status-diary-replay-concurrent-reject-beats-approve
  [-output]` pins it for consumers that verify against the conformance suite.

## [10.3.0] - 2026-09-18

Bounded cross-mission coordination messages (issue #54, design spike
planning#2163, policy decision planning#2188 resolved by the Live Work
ADR's standing team-scoped publish authorization): one new volatile event
type, `CoordinationMessage`, carried through the existing
`zeitgeist_attrs` transport — the smallest shared contract that makes one
published frame a *message* another agent can act on. Payload contract
only; the CLI send wrapper (spec-kitty#4269) is the future producer and
nothing here advertises a runtime tool.

### Added

- **`spec_kitty_events.coordination_message`** —
  `CoordinationMessagePayload` with the closed
  fact/proposal/question/answer/closure `kind` vocabulary; a stable scoped
  `message_id`; an untrusted logical-agent `sender_agent_id` label (the
  authenticated principal is server-derived, never a payload field); a
  required publishing `scope` (the frame ref and the
  `coordination/<scope>` aggregate); a mention-shaped `addressed_to` whose
  bare-ident grammar makes a cross-scope target unexpressible; authored
  `body` prose (one printable line, <=240 UTF-8 bytes, error not
  truncation, per HIC-TEAM-TRUST-BOUNDARY-BOUNDED-PROSE-2026-09-14);
  1-3 comma-free `evidence_refs` joined onto one bounded attr; a closed
  `requested_action` enum (review/answer/unblock/decide); `ttl_s` expiry
  (1 s - 7 d, default one day); `reply_to` thread linkage required for
  answer/closure and never self-referential; `contract_version` gated on
  both codec directions; `FORBIDDEN_COORDINATION_KEYS` (server-owned
  identity, authority, and delivery-outcome claims, plus privacy) enforced
  inside the payload model.
- **`zeitgeist_attrs` wiring** — the family joins `VOLATILE_EVENT_TYPES`,
  `PAYLOAD_MODEL_BY_EVENT_TYPE` (`scope` as the frame ref), and the
  contract-version tables; `_encode_scalar` gains a `tuple[str, ...]`
  comma-join arm (the `evidence_refs` wire form; decode treats the joined
  value as opaque like every payload value).
- **16 conformance fixtures** (8 valid, 8 invalid) in the
  `zeitgeist_attrs` category covering the issue's required list —
  oversized body, false sender, cross-scope target, stale reply, unknown
  version, malicious prose (shape-level and shape-valid-data cases),
  answer/closure matching, duplicate-intent republication, and the
  multibyte 240-byte boundary — plus the unit suite
  `tests/unit/test_coordination_message.py`. The "to"-direction rejection
  runners (in-repo and packaged) now build the payload inside the raises
  block so creation-time payload rejections are nameable fixture outcomes.
- **Contract doc** `contracts/coordination-message.md`: server-derived vs
  untrusted claims, sender-vs-account identity, target semantics (a
  mention is not privacy), outcome semantics (acceptance is not delivery),
  idempotency/expiry/reply matching, and the prose-framing mitigations.

## [10.2.0] - 2026-09-14

Dedicated inline `summary` attr for `WPStatusChanged` moments
(spec-kitty/spec-kitty#4327, resolving its Required 1; issue #60). Robert's
2026-09-14 decision: prose may travel on the relay inside a dedicated,
producer-validated attr; the 240-byte per-attr bound stays. 10.2.0 rather
than an in-place 10.1.0 amendment because `scripts/check_version_not_amended.py`
spends a version once it has been declared on main, adopted or not.

### Added

- **`StatusTransitionPayload.summary`** — an optional, producer-supplied
  one-line gist of a WP transition for the NOW view. `WPStatusChanged`
  joins `SUMMARY_SOURCE_EVENT_TYPES`, so `to_zeitgeist_attrs` projects the
  field as the bounded derived `summary` attr (the same pattern the
  `*Completed` and Ops invocation kinds use), while the raw field is
  `UNBROADCAST_FIELDS`-local alongside `reason`: the full note stays in the
  journal, `review_ref` stays a pointer, and prose reaches the relay only
  through the bounded summary attr. Decode accepts frames with and without
  the key.

## [10.1.0] - 2026-09-13

Durable live-work contracts (spec-kitty/spec-kitty-events#55, planning#2268
"Zeitgeist Live Work"): one versioned typed work-observation contract shared
by CLI, SaaS and Zeitgeist, landing before any producer enablement. Durable
work never rides the lossy volatile codec (`zeitgeist_attrs`); it reuses the
standard `Event` envelope's event_id/correlation/causation/schema semantics
with `event_type="WorkObservation"`, `aggregate_id` from `work_aggregate_id`
(`mission/<id>` when mission-bound, `repo/<id>` for repository-bound work
before any mission), and all identity in the payload. Contract:
`contracts/durable-work-observation.md`.

### Added

- **`spec_kitty_events.work_observation`** — the closed 25-kind
  `WorkKind` vocabulary across six families (lifecycle incl. mission
  review/retrospective captured/failed/skipped; session/delegation/binding;
  tool/file/test actions with a typed lifecycle `ActionState`
  (started/running/result/cancelled — outcome and test counts only at
  `result`, correlated to the live activity through a shared `ActivityRef`);
  the nine narrative kinds; durable peer messages; recorded coverage gaps),
  the identity sub-models (producer/instance/monotonic sequence, stable
  logical session surviving reconnect and credential rotation, actor with
  distinct agent profile and factory attempt — independent dimensions that
  combine, so a factory worker carries profile and attempt together,
  rename-safe canonical mission and repository identity, cross-repo
  programme links), mission binding conditional on semantic kind (required
  for the lifecycle kinds; repository-bound work exists without inventing
  one, and `session.binding_changed` records the later binding),
  metadata-only file capture with a typed `FileOperation`
  (read/edit/create/delete/rename, rename `destination_path`, and a
  repository-relative path grammar that accepts spaces and Unicode while
  failing closed on traversal/absolute/control-character paths), artifact
  references (content hash, byte length, media type, completeness),
  source provenance with honest limitations, `FORBIDDEN_WORK_KEYS`
  (server-owned fields and the privacy set), safe `x-`-namespaced
  extensions, `canonical_work_hash`, `work_aggregate_id`, typed
  `WorkRejectionReason`/`TypedRejection`,
  and `negotiate_work_contract` (same-major semver rule per
  `contracts/versioning-and-compatibility.md`).
- **`spec_kitty_events.work_replay`** — the machine-tested stream semantics
  every consumer agrees on: exact duplicate (idempotent), same event ID with
  a different canonical hash (typed `ID_PAYLOAD_CONFLICT`, first observation
  stands), late/out-of-order arrival (accepted and flagged), sequence gaps
  (recorded as data), and `replay_order_key` — `(lamport_clock, node_id,
  sequence, event_id)`; no client timestamp ever establishes authoritative
  total order.
- Conformance fixtures `work_observation/{valid,invalid,replay}` (40 valid,
  24 invalid, two replay streams with golden classifications) covering the
  acceptance scenarios: one human + two concurrent agents, delegated
  session, credential rotation, retry attempt, same-name missions,
  mission/repo rename, cross-repo programme linkage, full narrative,
  failed/skipped retrospective, redaction, and missing coverage — plus the
  #56 fix-round scenarios: started/running/cancelled tool activity with
  activity correlation, a running test with no invented counts, a
  repository-bound session before any mission and its later binding, a
  factory principal retaining profile and attempt identity, and the full
  file-operation set incl. rename destination and spaces/Unicode paths.
  Registered in the manifest and the `work_observation` loader category.
- 19 new JSON schemas (payload + identity/action/provenance sub-models) —
  the TS/OpenAPI inputs for browser consumers — and 25 durable
  `SupportRow`s in `SUPPORT_MATRIX` (one per kind, `family="work"`,
  `durability="durable"`), published in `support_matrix.json`.
- `WorkObservation` admitted to the strict profile: `STRICT_EVENT_TYPES`
  and `validate_strict_envelope`'s forbidden-key walk now union
  `FORBIDDEN_WORK_KEYS` for the type.
- Contract document `contracts/durable-work-observation.md`, including the
  producer-owner map for LW-01–LW-05, LW-08, LW-10, LW-11.

### Compatibility

- Additive: every existing event contract keeps its accept/reject boundary
  (minor bump per `contracts/versioning-and-compatibility.md`). Producers
  MUST capability-gate `WorkObservation` emission until each intended
  consumer (saas#1814 ingestion, zeitgeist#304 relay, saas#1816
  projections) can validate it — the `10.1.0` `min_consumer_package` on the
  25 new support-matrix rows is that floor.

## [10.0.6] - 2026-09-02

### Fixed

- The Zeitgeist attrs contract now documents that both encode and decode
  reject unknown Ops Invocation contract versions, and a unit test pins
  `CONTRACT_VERSIONED_EVENT_TYPES` to the keys of
  `KNOWN_CONTRACT_VERSIONS_BY_EVENT_TYPE`
  (EXPERIMENTAL-spec-kitty-events#225).

## [10.0.5] - 2026-09-02

### Fixed

- Removed the stale duplicate of the `to_zeitgeist_attrs` control-character
  known-issue text. It survived both as a "known gap, not yet closed" bullet
  under `9.0.2` and as an `8.2.1 > Known issues` section, while the encode-side
  rejection it describes has in fact shipped
  (EXPERIMENTAL-spec-kitty-events#64, closed by #104). The shipped behavior is
  now recorded once, in past tense, under its dated `8.2.1` entry
  (EXPERIMENTAL-spec-kitty-events#203).

## [10.0.4] - 2026-09-01

### Changed

- Removed an unreachable timezone-awareness branch from
  `from_zeitgeist_attrs`: the timestamp shape check already requires a UTC
  offset before `datetime.fromisoformat` is called. The unit tests for naive
  timestamps now pin the shape-check rejection explicitly. No runtime
  behavior changes (EXPERIMENTAL-spec-kitty-events#216).

## [10.0.3] - 2026-09-01

### Fixed

- Corrected `mission_created_mission_id_present`'s conformance floor from
  `9.0.0` to `8.2.0`, matching the earliest released codec that reproduces the
  fixture's derived `summary` attribute, and aligned `COMPATIBILITY.md`'s
  `MissionCreated` history with that floor
  (EXPERIMENTAL-spec-kitty-events#197).

## [10.0.0] - 2026-08-29

### Breaking

- `from_zeitgeist_attrs` now rejects an `occurred_at` timestamp that mixes
  ISO-8601's basic and extended spellings (for example,
  `20260825T09:00:00Z` or `2026-08-25T090000Z`). ISO-8601 requires one
  spelling across the date and time. A positive calendar-date shape check
  also rejects reduced-precision mixes, arbitrary single-character
  separators, and week-date mixes that Python 3.11+ could accept while
  Python 3.10 rejected them. Valid basic and reduced-precision one-spelling
  timestamps now decode consistently on every supported interpreter by
  reshaping only the private parsing candidate. Minute- and seconds-precision
  UTC offsets remain valid in both their colon-separated and basic spellings,
  so `datetime.isoformat()` output from historical `zoneinfo` timestamps still
  round-trips (EXPERIMENTAL-spec-kitty-events#193).
## [9.1.6] - 2026-09-01

### Changed

- No behavior change. Strict-typing fixes so `mypy --strict` (the public
  release acceptance gate) passes: `zeitgeist_attrs` summary helpers now
  read subclass payload fields via `getattr` (matching `_decision_summary`'s
  existing idiom), and the packaged conformance test imports
  `RuntimeActorIdentity` from its defining module with explicit callable
  typing. Packaging: added `[project.urls]`; README license section now
  states MIT (matching LICENSE and the classifier).

## [9.1.5] - 2026-08-31

### Fixed

- Decode now rewrites a noncanonically-spelled derived `detail_ref` to the
  canonical `event_id` spelling, keeping decoded `VolatileMoment` attrs
  self-consistent (follow-up to the `9.1.2` decode guard; see
  COMPATIBILITY.md "decoded detail refs follow canonical event IDs",
  EXPERIMENTAL-spec-kitty-events#223).

### Changed

- Factored the ISO-8601/RFC-3339 timestamp shape-normalization helper
  (previously byte-identical across `strict.py`, `retrospective.py`, and
  `conformance/timestamp_semantics.py`) out into a private `_iso8601`
  module. No behavior change: each module re-exports it under its existing
  local name, so consumer imports are unaffected
  (EXPERIMENTAL-spec-kitty-events#143).

## [9.1.4] - 2026-08-30

### Added

- A packaged `zeitgeist_attrs` conformance fixture now rejects an inbound
  `OpsInvocationStarted` frame missing its required derived `detail_ref`
  attr, covering the decode requirement introduced with the Ops Invocation
  moment contracts (EXPERIMENTAL-spec-kitty-events#192).

## [9.1.3] - 2026-08-30

### Fixed

- `to_zeitgeist_attrs` now checks a contract-versioned payload's
  `contract_version` against `KNOWN_CONTRACT_VERSIONS_BY_EVENT_TYPE` before
  encoding, using the same `UnknownContractVersionError` as decode. A
  producer on this version can no longer emit an Ops Invocation frame that
  this same version refuses to decode
  (EXPERIMENTAL-spec-kitty-events#191).

## [9.1.0] - 2026-08-30

### Added

- Ops/Invocations bounded moment contracts: `OpsInvocationStarted` and
  `OpsInvocationCompleted` join the volatile vocabulary so operations can
  share the Team Kitty timeline with missions without reusing mission event
  kinds (EXPERIMENTAL-spec-kitty-events#78). Each payload carries a stable
  `invocation_id`, `action`, a projected `actor` label, a bounded `scope`,
  an `attempt` counter for retry correlation, an explicit `contract_version`
  (default `1`), and an optional unbroadcast `request_summary` /
  `result_summary` that folds into the derived, bounded `summary` attr;
  `OpsInvocationCompleted` additionally carries a required `outcome`
  (`success`/`failure`). Both kinds derive an opaque `detail_ref` attr
  (`"<event_type>:<event_id>"`) via the new `DETAIL_REF_SOURCE_EVENT_TYPES`
  mechanism, first implementing the previously-reserved `DETAIL_REF_SYNTAX`.
  `invocation_id` + `attempt` together express start/completion/retry
  correlation and idempotency: a stable `invocation_id` ties every attempt
  of the same logical invocation together, while `attempt` disambiguates
  retries of the same invocation.
- `from_zeitgeist_attrs` now validates a decoded kind's `contract_version`
  attr against a new `KNOWN_CONTRACT_VERSIONS_BY_EVENT_TYPE` table (via the
  new, generic `CONTRACT_VERSIONED_EVENT_TYPES` opt-in mechanism) and raises
  the new `UnknownContractVersionError` on a version this package does not
  know how to interpret, rather than silently misinterpreting a future
  payload-shape revision's attrs. Currently opted in by the two Ops
  Invocation kinds only; existing kinds are unaffected.
- Nine new golden `zeitgeist_attrs` conformance fixtures cover the Ops
  Invocation kinds: minimal/with-summary/retry-attempt Started, success/
  failure-with-summary Completed, a multibyte 240-byte truncation boundary,
  an over-bound raw field, an unknown `contract_version`, and a missing
  required `outcome` key.

This is explicitly post-MVP scope only: the CLI emitter, SaaS view, and
detail-read service that would resolve a `detail_ref` are not implemented
here.

## [9.1.1] - 2026-08-30

### Fixed

- `_parse_iso8601` (`strict.py`, backing the packaged/exported
  `validate_strict_envelope`), `_assert_iso8601_timestamp` (`retrospective.py`),
  and `_extract_envelope_timestamp` (the packaged conformance helper
  `timestamp_semantics.py`) now reshape a timestamp's fractional-second
  digit count, basic/extended format, reduced time precision, and numeric
  offset before calling `datetime.fromisoformat`, so those ISO-8601
  spellings parse identically on Python 3.10 and 3.11+ instead of
  splitting by interpreter (EXPERIMENTAL-spec-kitty-events#135, the mirror
  of #122's rejection-split fix at these three sibling call sites).

## [9.0.2] - 2026-08-29

### Fixed

- `strict.validate_strict_envelope`, the retrospective payload validators,
  and the conformance timestamp helper now reject a doubled trailing `Z`
  case-insensitively. A malformed mixed-case value such as
  `...00zZ` can no longer be normalized into a form that some supported
  interpreters accept (EXPERIMENTAL-spec-kitty-events#124).

### Fixed

- `COMPATIBILITY.md`'s `8.0.0` migration recipe for callers outside
  `strict.STRICT_EVENT_TYPES` no longer crashes on a present-but-null (or
  otherwise non-string) `aggregate_id`. The third check used
  `record.get("aggregate_id", "").split("/", 1)[0]`, whose default only
  applies when the key is *absent* — a wire record carrying
  `aggregate_id: null` still raised `AttributeError` instead of mirroring
  `strict.py`'s own `isinstance(aggregate_id, str)` guard, which treats a
  non-string as not-forbidden rather than raising
  (EXPERIMENTAL-spec-kitty-events#93, MINOR from PR #84 pass 2).
- `from_zeitgeist_attrs`'s docstring no longer claims "values are not
  reparsed here" as a blanket statement — `event_id` and `occurred_at` are
  reparsed (via `normalize_event_id` and `datetime.fromisoformat`
  respectively); the opacity claim now scopes to payload values only, with
  the two envelope-sourced exceptions stated. Also dropped the two
  unreachable-false `is not None` presence guards around that reparsing:
  `event_id`/`occurred_at` are unconditionally required for every event
  type (`ENVELOPE_ATTR_KEYS` is unioned into every kind's required keys),
  so the earlier missing-keys check always raises first when either is
  absent (EXPERIMENTAL-spec-kitty-events#67, consolidating the same defect
  class as #61).
- Added a `make test-floor` target (Python 3.10, the version `pyproject.toml`'s
  `requires-python = ">=3.10"` promises) and wired it into `make test-full`, so
  version-sensitive regression guards actually run on the declared support
  floor. GitHub Actions are off programme-wide, so the `.github/workflows/`
  3.10/3.11/3.12 matrix never runs; without this, a guard that only has teeth
  on 3.10 (e.g. a trailing-Z `datetime` normalization that 3.12 accepts
  unaided) could pass on the default interpreter while being dead code on the
  floor, and a later refactor could delete it with the suite staying green
  (EXPERIMENTAL-spec-kitty-events#123). This supersedes the narrower
  `make test-full-310` lane added for #141, which ran only the
  timestamp-parsing test files on 3.10 — `test-floor` runs the whole suite on
  3.10, a strict superset, so that lane and its `TIMESTAMP_PARSING_TESTS` list
  were removed as of this change to avoid running the same tests on 3.10
  twice.
- `test-floor` now runs in its own `UV_PROJECT_ENVIRONMENT` (`.venv-floor`)
  instead of the default `.venv`. `uv run --python 3.10` replaces whatever
  `.venv` it is pointed at, so with `test-full: test-floor` sharing the
  default `.venv`, `test-floor` running first silently downgraded
  `test-full`'s own coverage recipe to 3.10 too — dropping default-interpreter
  coverage from `test-full` entirely, the opposite of the intended "3.10 as
  well as the default interpreter" (squad finding on PR #130).
- `from_zeitgeist_attrs` now enforces the same `event_id`/`occurred_at`
  contract the envelope itself guarantees, instead of the weaker
  emptiness/parses-at-all checks closing #28 left behind
  (EXPERIMENTAL-spec-kitty-events#62). `event_id` must match one of the
  three shapes `normalize_event_id` accepts (26-char Crockford-base32 ULID,
  36-char hyphenated UUID, 32-char bare hex UUID) and is canonicalized to
  its normalized case in the returned `VolatileMoment.attrs`, so two
  spellings of the same id dedupe identically; `occurred_at` must parse as
  ISO-8601 *and* be timezone-aware, since the encoder only ever emits an
  aware `datetime`'s `isoformat()` and every downstream comparison (the
  72-hour feed window, the staleness guard) is against an aware "now".

## [9.0.1] - 2026-08-29

### Fixed

- `zeitgeist_ref_for` now rejects a derived `ref` carrying control
  characters, matching the check the module's decode side
  (`from_zeitgeist_attrs`) already applies to attrs values
  (EXPERIMENTAL-spec-kitty-events#106). The frame's `ref` is derived from
  the same slug/id fields (`mission_slug`, `run_id`, ...) that ride as
  attrs values, so it was the one field this module emits that a producer
  could still smuggle a control character through unchecked.

## [9.0.0] - 2026-08-28

### Breaking

- **`StatusTransitionPayload` (`WPStatusChanged`) and `MissionClosedPayload`
  (`MissionClosed`) now accept a `mission_id` key in their `zeitgeist_attrs`
  projection that every `<9.0.0` decode of these two families rejected as
  unknown.** `from_zeitgeist_attrs`'s closed key vocabulary for a kind is
  derived from its payload model's fields (`_schema_keys_for_model`); before
  this release neither model declared `mission_id`, so a `<9.0.0` consumer's
  decode of an attrs frame carrying that key raised
  `ZeitgeistAttrsError("attrs carry keys outside the ... schema")` instead of
  decoding it. This is exactly the "previously-rejected envelope now
  accepted" case `contracts/versioning-and-compatibility.md` classifies as
  major, regardless of the change being additive at the Pydantic-model
  level — the accept/reject *boundary* moved, and consumers pinned to the
  previous major fail closed on the new key the moment a producer emits it.
  `MissionCreatedPayload` is unaffected by this classification: it already
  declared `mission_id` before this release (prior, unrelated work), so its
  decode boundary already admitted the key — this bump only widens
  `StatusTransitionPayload`/`MissionClosedPayload`.
  `REF_FIELD_BY_EVENT_TYPE` itself is unchanged — `PhaseEntered` keeps
  `mission_id` as its ref and the other three keep `mission_slug` as
  theirs; only the attrs vocabulary widens
  (EXPERIMENTAL-spec-kitty-events#69, resolving
  EXPERIMENTAL-spec-kitty-planning#1012, squad MAJOR on PR #196).

### Added

- `StatusTransitionPayload` (`WPStatusChanged`) and `MissionClosedPayload`
  (`MissionClosed`) now declare an optional `mission_id` field (default
  `None`). When a producer populates it, `mission_id` rides alongside
  `mission_slug` in the `to_zeitgeist_attrs` projection for all three
  mission-scoped families, so a consumer can join one of their moments
  against a `PhaseEntered` moment (whose frame ref is `mission_id`) for the
  same mission aggregate.
- `tests/unit/test_zeitgeist_attrs.py::test_head_encode_rejected_by_previous_major_decode_boundary`
  pins the breaking boundary directly: it encodes `mission_id` onto both
  families with this release's models, then decodes the identical attrs
  against a reconstructed `<9.0.0` closed key set and asserts the decode
  raises — a durable regression guard against re-additivizing this change.

### Required consumer action

Producers (`spec-kitty`, `spec-kitty-saas`) MUST capability-gate rollout of
populating `mission_id` on `WPStatusChanged`/`MissionClosed` exactly like the
`6.0.0` `genesis`-lane precedent: do not populate the field for a broadcast
until every consumer that will read it has upgraded its
`spec-kitty-events` pin to `>=9.0.0`. A producer that populates `mission_id`
while any live consumer is still pinned `<9.0.0` causes that consumer's
`from_zeitgeist_attrs` to raise on decode, silently dropping the moment
(mirrors `contracts/lane-vocabulary.md`'s "Consumers cannot be assumed to be
typed" rollout risk). Bump the `spec-kitty-events` constraint to `>=9.0.0`
before relying on the new key; omitting `mission_id` remains fully
compatible with every prior major.

Per `PROGRAM.md` §2: bump the pinned rev/version in every consumer that adopts
`9.0.0` and name each one in that PR's Blast radius section.

## [8.2.1] - 2026-08-27

### Breaking

- **Attrs keys are rejected when any dot-separated segment is forbidden, on
  both encode and decode.** Before PR #139, `_forbidden_key_hits` checked only
  an exact key or its trailing segment, so a key such as `token.sub`,
  `url.href`, `team.name`, or `a.token.b` passed even though it contained a
  member of `FORBIDDEN_ATTR_KEYS`. Starting at implementation commit
  `d18a67a` (merged as `1e21a29`), every segment is scanned and those shapes
  raise the existing forbidden-key error instead. This security fix is a
  breaking accept/reject-boundary widening under
  `contracts/versioning-and-compatibility.md`: envelopes that previously
  encoded and decoded successfully are now rejected
  (EXPERIMENTAL-spec-kitty-events#133; documentation follow-up #208).

  The package still declared `8.2.1` when this took effect. That version had
  already been declared at earlier trees, so the exact pin is the only
  unambiguous historical boundary; the later `9.0.0` bump belongs to the
  unrelated `mission_id` widening and must not be read as this fix's original
  release. Consumers moving an exact git pin across `1e21a29` must remove or
  rename attrs whose dot segments match `FORBIDDEN_ATTR_KEYS` before rollout.

### Changed

- At the original version-declaration commit, bumped the patch version only —
  no source-code change. PR #139 later changed behavior while the package
  still declared `8.2.1`; the `### Breaking` entry above records that distinct
  exact-commit boundary. `8.2.0` had been
  declared at two distinct trees on `main`: the commit three consumers had
  already adopted (`c93dbfbf`, pinned by `EXPERIMENTAL-spec-kitty`,
  `-saas`, and `-zeitgeist`), and a later repo-wide `ruff format` pass
  (`b67b7e0`) that also carried a real behaviour change to
  `from_zeitgeist_attrs`'s `event_id` handling — validated against the
  three `normalize_event_id` shapes and rewritten in the decoded output,
  instead of only rejected when empty and passed through verbatim. Per
  `PROGRAM.md` §2 ("a shared package's version number is spent once"),
  `8.2.0` keeps its single adopted meaning at `c93dbfbf`; every tree from
  `b67b7e0` onward is `8.2.1` (EXPERIMENTAL-spec-kitty-events#170).

### Fixed

- `to_zeitgeist_attrs` now rejects a value carrying a non-printable
  character (`not str.isprintable()`) on encode — the same check
  `from_zeitgeist_attrs` already enforced on decode
  (EXPERIMENTAL-spec-kitty-events#64, closed by PR #104). Previously only
  decode rejected control characters, so a producer whose
  `actor`/`review_ref`/id field carried a stray control character could
  broadcast successfully while a consumer's decode raised, silently
  dropping the moment; encode now fails closed with the same
  `ZeitgeistAttrsControlCharacterError` before that attrs dict ever
  reaches the relay.

## [8.2.0] - 2026-08-27

### Added

- Bounded moment-attribute projections for `DecisionPointOpened`,
  `DecisionPointResolved`, the `Specify`/`Plan`/`Tasks` `Started`/`Completed`
  lifecycle kinds, and a derived `summary` attr on `MissionCreated` and the
  three artifact-lifecycle `*Completed` kinds (EXPERIMENTAL-spec-kitty-events#77).
  `to_zeitgeist_attrs` now builds this `summary` attr, when the kind has one,
  by joining a fixed, per-kind, deterministic sequence of source fields with
  `"; "`; it is the one attr this module allows to carry short prose, and an
  oversize `summary` is truncated (never rejected) to the 240-UTF-8-byte
  bound with a trailing `"…"` marker, always split on a whole codepoint, and
  omitted entirely rather than emitted empty when every source field is
  blank. Every other attr keeps the module's existing fail-closed,
  identifiers-only contract unchanged. `DecisionPointOpened`/
  `DecisionPointResolved` reuse the existing discriminated-union payload
  models unchanged (ADR vs. interview origin surfaces); `_schema_keys`/
  `_required_schema_keys` now compute the union/intersection of allowed and
  required keys across a kind's variants instead of assuming one payload
  model per event type. 16 new golden fixtures (14 valid, 2 invalid) cover
  max-boundary + multibyte truncation, missing optional prose, multiple
  decision options, and round-trip decode for every newly-added event type.
  `WPStatusChanged` is not given a `summary`: `StatusTransitionPayload` has
  no bounded prose source field today, and adding one is out of scope for a
  contract/projection-only change.

### Fixed

- `from_zeitgeist_attrs` now rejects an empty `event_id` and an
  `occurred_at` that does not parse as ISO-8601, instead of decoding a
  malformed envelope-sourced attr into a `VolatileMoment` a downstream
  renderer would crash on or fail to dedupe
  (EXPERIMENTAL-spec-kitty-events#28).
- Keep E2 mission-run support-matrix `min_consumer_package` aligned with
  `strict_since` and the conformance fixture `min_version` floor.
- `zeitgeist_ref_for` now enforces `ZEITGEIST_ATTRS_MAX_BYTES` on the frame
  `ref` it returns, matching the module's documented bound instead of
  relying on every ref field also riding as a bounded attr value.
- `PhaseEntered`'s frame `ref` now derives from the required `mission_id`
  instead of the optional display/back-compat `mission_slug`, so a valid
  payload without that compat field no longer loses identity on the relay.
- **`zeitgeist_attrs` bounds now match zeitgeist's `EventArgs` schema**
  (spec-kitty-events#16): the relay's schema bounds attrs keys at ≤64
  *characters* and bounds values (and `ref`) at ≤240 characters **and**
  independently at ≤240 UTF-8 bytes (`maxLength` and `maxUtf8Bytes: 240`
  both present since zeitgeist commit `30d3ab4415`, closing zeitgeist#20).
  The byte bound is the one that actually binds, since byte count is
  always ≥ character count; `from_zeitgeist_attrs`'s existing UTF-8-byte
  check on values now cites that schema as its authority. The
  release-visible change is a new `ZEITGEIST_ATTR_KEY_MAX_CHARS = 64`
  bound, now enforced on keys by both `to_zeitgeist_attrs` and
  `from_zeitgeist_attrs`, which was previously unchecked (keys only went
  through the 240-byte value scan).

## [8.1.0] - 2026-08-26

Reducer unification, step 1 of 3
(EXPERIMENTAL-spec-kitty-events#41; milestone "Dossier hardening", Repo
Dossier decision D): the CLI's status reducer moved into this package so the
CLI and Team Kitty's repo dossier reduce `status.events.jsonl` with one
implementation.

### Added

- **`spec_kitty_events.diary`** — the Spec Kitty status diary
  (`status.events.jsonl`) contracts and the deterministic
  diary → kanban-state reducer, moved verbatim from the CLI's
  `specify_cli/status/{models,reducer}.py` (plus the pure halves of its
  store/paths/mission-metadata helpers). Public entry points:
  `reduce(events: Iterable[dict]) -> State` (raw wire rows in, reduced
  state out), `parse_diary(rows) -> EventStream` (row partition), and
  `reduce_parsed(transitions, annotations)` (the typed fold). Also reachable
  as `spec_kitty_events.status.reduce` / `.State`.
- Conformance fixtures `status_diary/replay/*.jsonl` with pinned golden
  outputs (`*_output.json`): fresh mission, a WP through every display lane,
  out-of-order + duplicate rows, and unknown non-lane event kinds ignored.
  Loader helper: `load_reducer_output(fixture_id)`.
- Row-partition contract, unchanged from the CLI store: `kind == "annotation"`
  folds as an off-axis runtime-state annotation; an unknown `kind` fails loud
  (`DiaryError`); rows carrying an `event_type` key or a `retrospective.*`
  `event_name` are ignored in place — never fatal.

### Changed

- `Lane` in the diary module is declared `(str, Enum)` with an explicit
  `__str__` instead of `enum.StrEnum`, because this package still supports
  Python 3.10; the reducer's string snapshot slots are unchanged.
- `State` serializes to exactly the shape the CLI writes as `status.json`,
  minus the CLI-side `retrospective` attachment (computed by the CLI after
  reduction).

## [8.0.0] - 2026-08-25

E2 (EXPERIMENTAL-spec-kitty-planning#3): the offline sync/replay story is
deleted. The CLI→SaaS sync transport it served is no longer part of the
design (see `design/ephemeral-team-status.html` in the planning repo) —
mission/WP status reaches Team Kitty through each team's own Zeitgeist
relay, not through this package's sync contracts.

### Breaking

- **Removed `spec_kitty_events.sync`** — `SYNC_*` constants,
  `SyncIngest*`/`SyncRetryScheduled`/`SyncDeadLettered`/`SyncReplayCompleted`
  and `ExternalReferenceLinked` payloads, `ReducedSyncState`,
  `reduce_sync_events`, and their JSON schemas. It had no production
  consumers.
- **Removed `spec_kitty_events.legacy`** (`legacy_envelope_v1`):
  `LegacyEnvelopeNormalizer`, `NormalizedEnvelope`,
  `UnnormalizableLegacyDiagnostic`, `RECOGNIZED_LEGACY_SHAPES`. Legacy-shape
  promotion was only ever consumed by the offline replay path.
- **Removed `spec_kitty_events.cutover`**: `CUTOVER_ARTIFACT`,
  `assert_canonical_cutover_signal`, and the rest of the artifact API.
  Consequence for consumers of `validate_event`: the envelope-level
  cutover gate (missing/wrong `schema_version`, forbidden legacy keys or
  event/aggregate names) is gone from that function's result — envelopes
  with a missing or non-canonical `schema_version="3.0.0"` signal can now
  pass `validate_event` when their payload shape validates. Fail-closed
  envelope gating still exists as the opt-in strict profile:
  `spec_kitty_events.strict.validate_strict_envelope` enforces
  `schema_version == "3.0.0"`, the recursive forbidden-key walk, and the
  full envelope key set. The forbidden legacy aggregate-name prefixes the
  gate also carried (`feature`, `feature_catalog`) are re-homed onto the
  same profile — `strict.FORBIDDEN_LEGACY_AGGREGATE_NAMES` rejects them with
  the new `FORBIDDEN_AGGREGATE_NAME` error code (issue #10) — so a strictly
  validated live path fails closed on every legacy surface again.
  `validate_event` itself stays lenient. The five conformance fixtures that
  exercised the removed gate were deleted with it; the moved boundary is
  pinned by `conformance/fixtures/cutover_boundary/`.
- Removed fixture categories: `sync`, `legacy`, and the top-level `replay`
  streams; `load_fixtures("sync")` now raises `ValueError`.
- Consumers must pin `>=8.0.0`; there are no compatibility aliases.

### Required consumer action

Bump to `spec-kitty-events==8.0.0` in `spec-kitty` and `spec-kitty-saas`.
Any code importing `spec_kitty_events.sync`, `.legacy`, or `.cutover`
must be deleted or re-homed onto the strict profile / `forbidden_keys`
modules.

E2 (spec-kitty-rearchitecture): volatile mission/WP vocabulary + zeitgeist attrs codecs.

### Changed

- **Breaking:** the support matrix moved `WPStatusChanged`, `MissionCreated`,
  `MissionClosed`, and `PhaseEntered` from `journal` to `volatile`
  durability, and added six volatile rows for the mission-run family
  (`MissionRunStarted`, `NextStepIssued`, `NextStepAutoCompleted`,
  `DecisionInputRequested`, `DecisionInputAnswered`, `MissionRunCompleted`;
  `introduced_in=2.3.0`). `SUPPORT_MATRIX` is now 30 rows (14 journal +
  16 volatile) and `support_matrix_digest()` changed accordingly —
  downstream candidates pinning the digest must re-pin.
- The strict journal profile (`STRICT_EVENT_TYPES`, now 25 types) admits the
  six mission-run types. `NextStepPlanned` stays excluded: its payload
  contract is reserved. `validate_strict_envelope` therefore accepts
  mission-run envelopes with `schema_version="3.0.0"`.
- `RuntimeActorIdentity` and the six `mission_next` payload models now
  reject unknown extra fields (`extra="forbid"`), matching every other
  strict payload family; their generated JSON schemas gained
  `additionalProperties: false`.

### Added

- `spec_kitty_events.zeitgeist_attrs`: the single owner of the mapping
  between the volatile families and zeitgeist's bounded event-frame attrs
  (`{str: str}`, ≤16 keys, ≤240 B per key/value, no forbidden keys).
  `to_zeitgeist_attrs(payload, envelope)` projects a volatile payload onto
  deterministic bounded attrs, leading with two envelope-sourced entries —
  `event_id` (Team Kitty dedupes moments on it) and `occurred_at` (the
  producer-declared occurrence time; relay receipt time carries neither).
  `from_zeitgeist_attrs()` validates inbound attrs against the kind's
  closed key vocabulary and returns a frozen `VolatileMoment`
  (`kind`, `ref`, `attrs`). Encoding never truncates: an oversize value
  raises instead, so that moment does not broadcast.
- Moments are identifiers and transition facts only. Declared unbroadcast —
  they stay in the local journal and are never part of any moment:
  structured shapes (`StatusTransitionPayload.evidence`,
  `DecisionInputRequestedPayload.options`) and free-text prose
  (`friendly_name`, `purpose_tldr`, `purpose_context`, a decision's
  `question` and `answer`, a forced transition's `reason`). Every family
  carries its actor as one canonical label string under `actor`
  (`actor_label`) — never as a field-for-field identity breakdown.
- Conformance fixtures for both codec directions under
  `conformance/fixtures/zeitgeist_attrs/` (13 valid goldens pinning exact
  attrs bytes per volatile type, 4 invalid rejections), registered in
  `manifest.json` under the new `zeitgeist_attrs` category.
- `MissionCreatedPayload` and `MissionClosedPayload` gained an optional
  plain-string `actor` (opaque identifier of who created/closed the
  mission). Optional — not required — because producers built these
  payloads without it before 8.0.0; requiring it would fail every in-flight
  emission at upgrade. It rides under the moment's `actor` key so a
  MissionCreated/Closed moment can say WHO (E2E-MVP §1.1).

### Fixed (PR #11 fix round 3)

- `RuntimeActorIdentity.actor_label` is exactly the required opaque
  `actor_id`; it no longer falls back to `display_name`. The previous
  display-name preference leaked free text onto the relay and made any
  oversize `display_name` raise at the 240-byte bound, dropping the whole
  moment. Goldens that pinned a display name now pin the actor id.
- The six mission-run payloads (`MissionRunStarted`, `NextStepIssued`,
  `NextStepAutoCompleted`, `DecisionInputRequested`,
  `DecisionInputAnswered`, `MissionRunCompleted`) gained optional
  `mission_id` / `mission_slug`. Without them, `extra="forbid"` rejected
  every mission-run event the live CLI producer emits
  (`specify_cli/sync/emitter.py` injects both keys post-hoc), breaking the
  CLI→Teamspace ingress under both strict and lenient validation; both keys
  now also ride/decode as moment identifiers.
- `conformance/test_pyargs_entrypoint.py` excludes the `zeitgeist_attrs`
  codec category from its event-fixture collection (those documents are
  `{payload, expected_attrs}` codec specifications, not envelopes) and pins
  the exclusion with a guard test: without it,
  `pytest --pyargs spec_kitty_events.conformance` failed all 13 codec
  entries while the in-repo suite stayed green.
- Known consumer follow-up: spec-kitty-saas#73 — stray `mission_key` in
  `apps/collaboration/tests/test_mission_next_conformance.py` (:24, :93,
  :113) fails `extra_forbidden` against 8.0.0; drop it when bumping this
  package there.

## [7.0.0] - 2026-08-21

F1-T1 (spec-kitty-rearchitecture, M1): strict journal profile + HarnessObservation.

### Breaking

- `MissionStartedPayload`, `MissionCompletedPayload`, `MissionCancelledPayload`,
  `PhaseEnteredPayload`, and `ReviewRollbackPayload` now reject unknown extra
  fields (`ConfigDict(extra="forbid")`; previously `frozen=True` only, so
  extras were silently ignored). No field was renamed or removed. The
  real spec-kitty producer output for `MissionStarted`/`PhaseEntered`/
  `MissionCompleted` (which already sends `mission_slug`) stays valid,
  because `mission_slug` is added to those three models (see `### Added`)
  *before* this hardening lands.
- `ValidationErrorCode` (closed enum) gains two members:
  `UNKNOWN_EVENT_TYPE`, `UNSUPPORTED_SCHEMA_VERSION`. Any code that
  exhaustively matches on `ValidationErrorCode` values must handle them.

### Added

- `spec_kitty_events.strict`: `STRICT_PROFILE_ID` (`"journal/v1"`),
  `STRICT_ENVELOPE_KEYS` (the 14 `Event` fields, all required present
  under the strict profile — nullable ones as explicit `null`),
  `STRICT_EVENT_TYPES` (19 admitted event types), `STRICT_TIMESTAMP_RULES`,
  and `validate_strict_envelope(record)` — a pure, deterministic,
  collect-all structured validator over a raw envelope dict. `Event`
  itself is unchanged and stays lenient; this is an opt-in profile for
  new producers/readers (the forthcoming F2 journal writer/reader, D1
  projector, Z1 client).
- `spec_kitty_events.harness_observation`: a new, volatile
  `HarnessObservation` event family. `ObservationKind` (closed, six
  members: `presence`, `lane_signal`, `focus_started`, `focus_heartbeat`,
  `focus_paused`, `focus_ended`), `PAYLOAD_ID_BY_KIND` (total map to
  `harness.<kind>.v1`), `HARNESS_OBSERVATION_PAYLOAD_IDS` (exactly six),
  `FORBIDDEN_OBSERVATION_KEYS` (v1), and `HarnessObservationPayload`
  (`extra="forbid"`, per-kind required/optional/forbidden field matrix).
  No time/TTL/user/team identity field exists on the payload by design —
  observations are never reduced into mission/WP state.
- `mission_slug: Optional[str] = None` added to `MissionStartedPayload`,
  `MissionCompletedPayload`, and `PhaseEnteredPayload` (display/back-compat
  field; `mission_id` remains the identity) — matches the shape the live
  spec-kitty producer (`sync/emitter.py` `emit_mission_started` /
  `emit_phase_entered` / `emit_mission_completed`) already emits.
- New JSON schema: `harness_observation_payload.schema.json`. Regenerated
  `mission_started_payload`, `mission_completed_payload`,
  `mission_cancelled_payload`, `phase_entered_payload`, and
  `review_rollback_payload` schemas (`additionalProperties: false`; three
  gain an optional `mission_slug` property).
- `spec_kitty_events.strict.SupportRow` / `SUPPORT_MATRIX` (24 rows: 18
  journal + 6 observation, exactly six payload IDs) and
  `support_matrix_digest()` — the machine-readable support matrix
  described in the F1 contract-freeze draft §3.4, generated to
  `support_matrix.json` (package data) by `schemas/generate.py` and
  covered by its `--check` drift gate. `MissionReopenedPayload` and
  `FollowUpRecordedPayload` (6.1.0) previously had no committed JSON
  schema (see the `[6.1.0]` entry below); both now do
  (`mission_reopened_payload.schema.json`,
  `follow_up_recorded_payload.schema.json`), since every support-matrix
  row must have one.
- Real fixture files for the `harness_observation` category
  (`conformance/fixtures/harness_observation/{valid,invalid}/`, 11
  fixtures) and a ninth conformance class, `envelope_strict_journal`
  (`conformance/fixtures/class_taxonomy/envelope_strict_journal/`, 7
  fixtures pinning the strict-profile-only negatives with an ordered
  `expected_error_codes` list), plus a replay golden proving
  `HarnessObservation` is never reduced into mission/WP state
  (`conformance/fixtures/harness_observation/replay/`) and a built-wheel
  content test (`tests/test_wheel_contents.py`).
- README.md's `**Package Version**` line is now pinned to
  `spec_kitty_events.__version__` by a regression test (same shape as
  the pre-existing `COMPATIBILITY.md` pin).

### Fixed

- `pyproject.toml`'s `harness_observation/{valid,invalid,replay}`
  package-data globs, added ahead of any matching file, now resolve —
  the fixtures named above exist and are verified present in a real
  built wheel by `tests/test_wheel_contents.py`.

### Known gaps carried into this release (see `COMPATIBILITY.md`)

- Replay/property-based reducer-determinism goldens R3 (timestamp
  ordering invariance) and R4 (hypothesis permutation property test) are
  not added; R1, R2, R5, R6 are covered.
  (`tests/integration/test_lifecycle_replay.py`,
  `tests/property/test_lifecycle_determinism.py`.)
- T7 (re-running the timestamp-semantics consumer-substitution fixture
  against a `HarnessObservation` envelope) is not added.
- C5's dedicated mirror test (asserting the exact symbol list
  spec-kitty's `tests/contract/spec_kitty_events_consumer/
  test_consumer_contract.py` imports) is not added; the full suite
  passing and `__init__.py`'s exports being purely additive is indirect,
  not dedicated, evidence.
- `contracts/README.md` table rows for the new module/contract are not
  updated.
- Local-appender canonicalization (the `.kittify/canonical-events.jsonl` /
  `status.events.jsonl` rows written by
  `spec-kitty/src/specify_cli/status/lifecycle_events.py`) is out of scope
  for this package; those rows fail the strict profile today and are left
  untouched (fixture-backed: `class_taxonomy/envelope_strict_journal/
  local_appender_envelope_5_0_0.json`, X10).

## [6.1.0] - 2026-06-14

### Added

- **Canonical contracts for two post-mission lifecycle events** (`MissionReopened`,
  `FollowUpRecorded`) — additive, wire-compatible. Added `MissionReopenedPayload`
  and `FollowUpRecordedPayload` pydantic models (`ConfigDict(frozen=True,
  extra="forbid")`), the `MISSION_REOPENED`/`FOLLOW_UP_RECORDED` type constants,
  membership in `MISSION_EVENT_TYPES`, package-root re-exports, and
  `_EVENT_TYPE_TO_MODEL` registry entries. Field shapes mirror the producer call
  sites in `spec-kitty/src/specify_cli/status/lifecycle_events.py`
  (`emit_mission_reopened` / `emit_follow_up_recorded`) and the mission
  data-model `mission-lifecycle-dispatch-drg-closeout-01KV0S99/data-model.md`.
  `MissionReopened` carries `mission_id`, `mission_slug`, `reason`, `reopened_by`,
  `reopened_at`, and optional `cleared_merge`. `FollowUpRecorded` carries
  `mission_id`, `mission_slug`, a `follow_up_type` discriminator (`"commit"`/`"pr"`),
  conditional `commit_sha`/`pr_number`, `recorded_by`, and `recorded_at`; a
  model-level validator enforces the commit-vs-pr conditional-required rule.
  Consumer: spec-kitty mission `01KV0S99` (PR Priivacy-ai/spec-kitty#1926).
  No JSON-schema entry yet (the schema layer is optional secondary).
- **`reduce_lifecycle_events` post-mission semantics** for the two new events.
  Because `MissionReopened`/`FollowUpRecorded` are members of
  `MISSION_EVENT_TYPES`, they now flow through the lifecycle reducer with
  explicit handlers placed *before* the generic post-terminal guard (which would
  otherwise misfire and flag them as `Event after terminal state` anomalies).
  A `MissionReopened` is valid only when the mission is terminal and transitions
  it to the new actionable `MissionStatus.REOPENED` state (non-terminal, so a
  fresh `MissionCompleted` is processed normally); a `FollowUpRecorded` is valid
  only when terminal and leaves `mission_status` unchanged (a recorded fact).
  Inverse contract: either event arriving before completion (mission not in a
  terminal state) is itself flagged as a `… before completion` anomaly. All
  other event semantics and existing anomaly detection are preserved.
- `MissionStatus.REOPENED = "reopened"` enum member (actionable, NOT in
  `TERMINAL_MISSION_STATUSES`).

## [6.0.0] - 2026-06-07

### Breaking

- **`genesis` added to the canonical `Lane` vocabulary** (major bump per
  `contracts/lane-vocabulary.md`: adding a canonical lane is a contract change).
  `genesis` is the non-display, pre-finalize **origin** lane: a work-package
  with no recorded lane events derives as `genesis` until `finalize-tasks` seeds
  it to `planned`. It is producer-side only — never a display/summary lane.
  Consumers that exhaustively switch over `Lane` (or pin `len(Lane) == 9`) must
  handle the new member. The on-wire envelope `schema_version` is **unchanged**
  at `3.0.0` — this widens the accepted lane value set without changing the
  wire-format shape.

### Added

- `Lane.GENESIS = "genesis"` enum member.
- `(genesis -> planned)` as a first-class allowed transition (the finalize-tasks
  seed; no `force` required). `genesis -> canceled` is allowed via the generic
  non-terminal cancel rule. All other edges into/out of `genesis` are rejected.
- `CANONICAL_TO_SYNC_V1[genesis] = planned` and
  `CANONICAL_TO_SYNC_V2[genesis] = planned` (sync mappings remain total).
- `NON_DISPLAY_LANES = {Lane.GENESIS}` and ordered `DISPLAY_LANES` so consumers
  do not infer board, summary, or UI lanes from every `Lane` member.
- Regenerated `lane.schema.json` / `status_transition_payload.schema.json` to
  include `genesis`.

### Migration

- Downstream consumers (CLI, `spec-kitty-saas`) must update their
  `spec-kitty-events` constraint to `>=6.0.0` and accept `from_lane="genesis"`
  on `WPStatusChanged`. Until they do, a genesis seed cannot fan out as a valid
  payload — producers gate on the installed package's lane capability.
- Consumers that render board columns, lane filters, summary chips, or progress
  rows must derive those surfaces from `DISPLAY_LANES`, not `Lane`, because
  `genesis` is canonical on the wire but not user-displayable.

## [5.2.0] - 2026-05-22

### Added

- **Canonical event-type contracts for seven previously-uncontracted SaaS-bound events** (additive, wire-compatible). Added pydantic payload models and `_EVENT_TYPE_TO_MODEL` entries for `WPAssigned`, `BuildRegistered`, `BuildHeartbeat`, `HistoryAdded`, `ErrorLogged`, `DependencyResolved`, `MissionOriginBound`. Each model uses `ConfigDict(frozen=True, extra="forbid")`. Field shapes are derived from the canonical producer call sites in `spec-kitty/src/specify_cli/sync/emitter.py` (commit `43305c12c`, lines 720–1431). Mission: `canonical-producer-contracts-legacy-envelope-01KS7JM3`. Canonical authority: `kitty-specs/canonical-producer-contracts-legacy-envelope-01KS7JM3/data-model.md`.

- **`LOCAL_ONLY_EVENT_TYPES` machine-readable classification surface** (additive). New `frozenset[str]` exported from the package root. Empty in this release — every CLI-emitted event audited as of `spec-kitty` `43305c12c` routes through `SpecKittyEventEmitter._emit()` (the SaaS-bound central path). The surface is published so downstream consumers (CLI canonical-producer lint, SaaS adapter) can import the set and adjust enforcement without re-shipping a contract.

- **`legacy_envelope_v1` named compatibility contract** (additive). New `spec_kitty_events.legacy` module exporting `LegacyEnvelopeNormalizer`, `NormalizedEnvelope`, `UnnormalizableLegacyDiagnostic`, `NormalizationResult`, `LEGACY_ENVELOPE_CONTRACT_NAME`, and `RECOGNIZED_LEGACY_SHAPES`. Three named legacy shapes are recognized in v1: `pre_3_0_envelope` (pre-3.0 envelopes missing `project_uuid`; minted via deterministic `uuid5(NAMESPACE_URL || 'spec-kitty-events/legacy', f'{node_id}/{build_id}')`), `feature_keys_envelope` (retired `feature_slug` / `feature_number` keys mapped to `mission_slug` / `mission_number`), and `awaiting_review_synonym` (payload `to_lane = "awaiting-review"` mapped to canonical `"in_review"`). Un-normalizable rows surface as structured `UnnormalizableLegacyDiagnostic` rather than silent passes. Audit-preserving: both result variants carry the original `raw` dict. Phase 3 (`spec-kitty-saas#274`) consumes this contract to replace the implicit `_should_validate_strict_envelope()` carve-out. Canonical authority: `kitty-specs/canonical-producer-contracts-legacy-envelope-01KS7JM3/contracts/legacy-envelope-v1.md`.

- **Legacy-envelope conformance fixtures**. Added `conformance/fixtures/legacy/pre_3_0_envelope_normalizes.json` (normalization-success) and `conformance/fixtures/legacy/unrecognized_legacy_diagnostic.json` (un-normalizable). Both registered in `manifest.json` under `event_type: "LegacyEnvelope"` with `fixture_type: "legacy_normalization"`.

### Changed

- **`validate_event()` enforces `validate_transition()` for `WPStatusChanged`** (semantically tighter, wire-compatible). When the pydantic shape layer accepts a `WPStatusChanged` payload, `validate_event()` now also runs the `status.validate_transition()` business-rule check. Unforced backward review-rejection transitions (the rc14→rc22 drift signature) now fail through the public conformance gate with `ModelViolation` entries that preserve the documented routing substrings `force=True` and `review-rejection`. The new behavior is gated behind a `_SEMANTIC_VALIDATORS` registry so future event types with business rules plug in additively. Mission: `canonical-producer-contracts-legacy-envelope-01KS7JM3`.

- **Pyargs conformance entrypoint extracts `.input` from wrapper fixtures**. Fixtures whose on-disk shape is `{class, expected, input, notes, [expected_error_code]}` (class_taxonomy, historical_row_raw, lane_mapping_legacy, legacy normalization) are now correctly routed: the test extracts `entry["input"]` before calling `validate_event`. Lane-mapping and legacy-envelope fixtures are excluded from the `validate_event` parametrization via `event_type` / `fixture_type` filters and exercised by dedicated tests. Diagnostic-taxonomy fixtures whose `event_type` is a sentinel (e.g. `"<missing>"`) are also excluded.

- **Stale `wp-status-changed-invalid-lane` fixture corrected**. The fixture's `to_lane` value was `"in_review"`, which has been canonical since 3.0. Replaced with `"in_reveiw"` (typo) so the Lane enum genuinely rejects it. Manifest notes updated.

- **Stale `alias_doing_normalized` fixture corrected**. The fixture used `from_lane: planned, to_lane: doing` which after alias normalization (`doing → in_progress`) produced an illegal `planned → in_progress` transition. Changed `from_lane` to `claimed` so the resulting `claimed → in_progress` transition is legal under `_ALLOWED_TRANSITIONS`. The fixture's original intent (alias normalizes to canonical) is preserved.

## [5.1.0] - 2026-05-17

### Changed

- **Executable timestamp semantics** (additive, wire-compatible). The
  `Event.timestamp` field's documentation, model docstring, and committed
  JSON Schema description now explicitly state that the value is the
  producer-assigned wall-clock occurrence time, and that consumers MUST NOT
  substitute server-receipt, import, drain, or replay time for it. The wire
  identifier (`timestamp`) is unchanged. Mission:
  `executable-event-timestamp-semantics-01KRNME2`.
  Canonical authority: `kitty-specs/teamspace-event-contract-foundation-01KQHDE4/data-model.md`
  (Timestamp Semantics: Rules R-T-01 producer wins, R-T-02 no name collision,
  R-T-03 ordering invariance).

### Added

- **Backward-transition replay conformance fixture** (additive,
  wire-compatible). Added the review-rejection cycle replay fixture under
  `conformance/fixtures/edge_cases/replay/` and included it in package data so
  consumers can exercise forced backward-transition handling directly from the
  wheel.

- `spec_kitty_events.conformance.assert_producer_occurrence_preserved` and
  `spec_kitty_events.conformance.TimestampSubstitutionError` — reusable
  consumer-side conformance helper and typed error for asserting that a
  consumer's persisted occurrence-time value equals the producer's canonical
  `timestamp`. Consumers SHOULD add a regression test calling this helper
  against the new committed fixtures in
  `src/spec_kitty_events/conformance/fixtures/timestamp_semantics/`.

### Migration Note

Consumers that previously stored server-receipt, import, drain, or replay
time under a column or field literally named `timestamp` (and used that value
as canonical event occurrence time in projections, scorecards, audit logs,
or activity feeds) must:

1. Add a separately named slot for receipt time (recommended: `received_at`).
2. Preserve the producer's `timestamp` end-to-end through ingestion and
   projection.
3. Add a regression test calling
   `assert_producer_occurrence_preserved(envelope, persisted_occurrence_time)`
   against the "old producer / recent receipt" fixture to prove the ingestion
   path does not collapse the two values.

## [5.0.0] - 2026-05-01

> **Package 5.0.0; envelope schema remains 3.0.0.** This release is a
> major **package** bump for contract behaviour changes; the on-wire
> envelope `schema_version` is unchanged at `3.0.0` (the
> cutover-contract version pinned by
> `spec_kitty_events.cutover.CUTOVER_ARTIFACT.cutover_contract_version`).
> Producers must continue to emit `schema_version="3.0.0"`.

### Breaking Changes

- **`in_review` is now a canonical lane** (FR-001, FR-002). Consumers that
  previously rejected `in_review` as an unknown lane now accept it. Update
  consumer code that switches on the lane vocabulary's exact membership.

- **Payload contracts reconciled** (FR-003, FR-004). `MissionCreatedPayload`,
  `WPStatusChangedPayload`, and `MissionClosedPayload` are now the single
  source of truth; CLI and SaaS producers must conform. See the reconciliation
  log in `kitty-specs/teamspace-event-contract-foundation-01KQHDE4/contracts/payload-reconciliation.md`.

- **Recursive forbidden-key validator** (FR-005). The package now rejects
  envelopes containing legacy keys (`feature_slug`, `feature_number`,
  `mission_key`, plus the audit-derived expansion) at any depth, including
  inside array elements. The public cutover gate
  (`assert_canonical_cutover_signal`) now routes through the recursive
  walker too — pre-bump it only checked the top level and the immediate
  payload.

### Added

- `ValidationError` and `ValidationErrorCode` for structured rejection
  reporting (NFR-006).
- `forbidden_keys` module with `FORBIDDEN_LEGACY_KEYS` and the recursive
  validator.
- Eight-class conformance fixture suite covering canonical envelopes,
  historical synthesized envelopes, every rejection class, raw historical
  rows, and lane-mapping legacy.
- `COMPATIBILITY.md` section: local-CLI compatibility vs TeamSpace ingress
  validity.

### Fixed

- `MissionClosed` payload disagreement between CLI emission and library
  model (resolved per the reconciliation log).

---

## 4.0.0 — 2026-04-23

### Breaking

- **DecisionPoint contract frozen for Decision Moment V1.** `DecisionPointOpenedPayload`, `DecisionPointDiscussingPayload`, and `DecisionPointResolvedPayload` are now Pydantic v2 discriminated unions keyed by `origin_surface` (`"adr"` or `"planning_interview"`). Existing 3.x ADR producers must add `origin_surface: "adr"` to every DecisionPoint payload.
- **`DecisionPointResolved` (interview variant) requires `terminal_outcome`** (`"resolved" | "deferred" | "canceled"`). No grace period — 4.x validators fail closed. Cross-field constraints on `final_answer`/`rationale`/`other_answer` are enforced by a Pydantic `model_validator`.

### Added

- `DecisionPointWidened` event type for Slack-backed widening of an interview-origin Decision Moment. Carries `channel`, `teamspace_ref`, `default_channel_ref`, `thread_ref`, `invited_participants`, `widened_by`, timestamps.
- `WIDENED` state in `DecisionPointState` enum. Duplicate `DecisionPointWidened` for the same `decision_point_id` is idempotent.
- Interview-origin fields on `DecisionPointOpened`: `origin_flow` (`charter`/`specify`/`plan`), `question`, `options`, `input_key`, `step_id`.
- V1 projection fields on `ReducedDecisionPointState`: `origin_surface`, `origin_flow`, `question`, `options`, `input_key`, `step_id`, `widening`, `terminal_outcome`, `final_answer`, `other_answer`, `summary`, `actual_participants`, `resolved_by`, `closed_locally_while_widened`, `closure_message`.
- Shared models: `SummaryBlock`, `TeamspaceRef`, `DefaultChannelRef`, `ThreadRef`, `ClosureMessageRef`, `WideningProjection`, `ParticipantExternalRefs`.
- `ParticipantIdentity` extended with optional `external_refs` (Slack/Teamspace IDs carried losslessly for replay).
- New reducer anomaly kind: `origin_mismatch` (events for the same `decision_point_id` with inconsistent `origin_surface`).
- Six golden replay fixtures for every V1 scenario, plus invalid conformance fixtures for schema enforcement.

### Unchanged / compatible

- `DecisionInputRequested` and `DecisionInputAnswered` payloads remain 3.x-compatible.
- ADR semantics on `DecisionPointOpenedAdrPayload`, `DecisionPointDiscussingAdrPayload`, `DecisionPointResolvedAdrPayload` are preserved exactly.
- `DecisionPointOverridden` accepts existing 3.x payloads; the optional new `origin_surface` field is additive.

### Behaviour rules

- `DecisionInputAnswered` is emitted ONLY when a real final answer is written back. Deferred and canceled terminal outcomes do NOT emit a `DecisionInputAnswered`.
- When the mission owner answers locally while a widened Slack discussion is open, `DecisionPointResolved.closed_locally_while_widened=true` is set. `closed_locally_while_widened=true` is only legal when a prior `DecisionPointWidened` exists for the same `decision_point_id`; otherwise the reducer raises an `invalid_transition` anomaly and the field is projected as `false`.

### Migration

- 3.x ADR producers: add `origin_surface: "adr"` to every DecisionPoint payload. No other field changes required.
- 3.x `DecisionInput*` producers: no changes required.
- New interview-origin producers (`spec-kitty#757`, `spec-kitty#758`): use `DecisionPointOpenedInterviewPayload`, `DecisionPointWidenedPayload`, `DecisionPointDiscussingInterviewPayload`, `DecisionPointResolvedInterviewPayload`.

### Internal

- `DECISIONPOINT_SCHEMA_VERSION` bumped from `"2.6.0"` to `"3.0.0"`.

---

## 3.3.0 — Mission Analytics Contracts (2026-04-22)

### Added

- Added canonical analytics payload contracts:
  `TokenUsageRecordedPayload` and `DiffSummaryRecordedPayload`.
- Added `TOKEN_USAGE_RECORDED`, `DIFF_SUMMARY_RECORDED`, and
  `ANALYTICS_EVENT_TYPES` exports.
- Added committed JSON schemas and conformance fixtures for the analytics
  payload family.

### Why

- `spec-kitty` and `spec-kitty-saas` now have a canonical contract surface for
  Mission Scorecard token/cost accounting and diff-summary reporting.
- Downstream consumers no longer need repo-local telemetry schemas for these
  analytics records.

## 2.9.0 — Approved Lane Contract (2026-04-04)

### Added

- Added canonical `Lane.APPROVED` to the status state model.
- Added `SyncLaneV2`, `CANONICAL_TO_SYNC_V2`, and `canonical_to_sync_v2()` for
  consumers that need an explicit `approved` board column.
- Added committed `sync_lane_v2.schema.json`.

### Changed

- `SyncLaneV1` remains locked for existing inputs, and now maps the additive
  `approved` canonical lane to legacy `done`.
- Expanded status transition validation to cover the full 8-lane workflow used
  by current Spec Kitty runtimes:
  `in_progress -> approved`, `for_review -> approved`, `approved -> done`,
  `for_review -> planned`, `approved -> in_progress`, and `approved -> planned`.
- `approved` transitions now require evidence, matching runtime emission.

### Migration

- Consumers that only need the legacy 4-lane sync model can stay on
  `canonical_to_sync_v1()`.
- Consumers that need to distinguish `approved` from `done` should move to
  `canonical_to_sync_v2()` or consume canonical `Lane` values directly.

## 2.4.0 — Mission Dossier Parity Event Contracts (2026-02-21)

### Added

**Domain events (4 new event types)**:
- `MissionDossierArtifactIndexedPayload` — emitted when an artifact is catalogued
- `MissionDossierArtifactMissingPayload` — emitted when an expected artifact is absent
- `MissionDossierSnapshotComputedPayload` — emitted when a dossier snapshot is computed
- `MissionDossierParityDriftDetectedPayload` — emitted when drift vs baseline is detected

**Provenance payload objects**:
- `LocalNamespaceTuple` — 5-field namespace key for collision-safe parity baseline scoping
- `ArtifactIdentity` — canonical artifact identity (path, class, run, wp scoping)
- `ContentHashRef` — content fingerprint (hash, algorithm, size, encoding)
- `ProvenanceRef` — source trace (event IDs, git SHA/ref, actor metadata)

**Reducer**:
- `MissionDossierState` — deterministic dossier projection output
- `reduce_mission_dossier(events)` — pure reducer: filter → sort → dedup → namespace-check → fold
- `NamespaceMixedStreamError` — raised when event stream spans multiple namespace tuples

**Conformance infrastructure**:
- 8 new JSON schemas in `src/spec_kitty_events/schemas/`
- 13 fixture cases + 2 replay streams in `conformance/fixtures/dossier/`
- `dossier` fixture category registered in `load_fixtures()`
- 5 new conformance test categories (§7.6)

### Key Invariants

- `artifact_class` is exclusively in `ArtifactIdentity` — never a top-level event payload field
- `manifest_version` is exclusively in `LocalNamespaceTuple` — never in event payloads
- Reducer sort key: `(lamport_clock, timestamp, event_id)` — three-field total order
- `NamespaceMixedStreamError` carries both expected and offending namespace tuples in the message

### Migration: spec-kitty consumers

**Version pin**: `spec-kitty-events>=2.4.0,<3.0.0`

No breaking changes. All existing exports (Event envelope, WPStatusChanged,
lifecycle, collaboration, glossary, mission-next families) are unchanged.

To emit dossier events:

```python
from spec_kitty_events import (
    MissionDossierArtifactIndexedPayload,
    LocalNamespaceTuple,
    ArtifactIdentity,
    ContentHashRef,
    MISSION_DOSSIER_ARTIFACT_INDEXED,
)
```

Always include a full `LocalNamespaceTuple` with all 5 required fields.
Use `validate_event(payload_dict, event_type)` to validate before emitting.

To reduce a dossier event stream:

```python
from spec_kitty_events import reduce_mission_dossier, NamespaceMixedStreamError

try:
    state = reduce_mission_dossier(events)
except NamespaceMixedStreamError:
    # partition stream by namespace first
    ...
```

### Migration: spec-kitty-saas consumers

**Version pin**: `spec-kitty-events>=2.4.0,<3.0.0`

No breaking changes. Import the four dossier payload models for ingestion-side validation:

```python
from spec_kitty_events import (
    MissionDossierArtifactIndexedPayload,
    MissionDossierArtifactMissingPayload,
    MissionDossierSnapshotComputedPayload,
    MissionDossierParityDriftDetectedPayload,
)
from spec_kitty_events.conformance import validate_event, load_replay_stream
```

Use fixture replay streams for integration test baselines:

```python
events = load_replay_stream("dossier-replay-happy-path")
events = load_replay_stream("dossier-replay-drift-scenario")
```

Namespace collision prevention: always include the full `LocalNamespaceTuple` when
keying parity baselines. The reducer rejects mixed-namespace streams; callers must
partition by namespace before calling `reduce_mission_dossier()`.

---

## [2.3.1] - 2026-02-17

### Added

- **Canonical replay fixture stream**: `full_lifecycle.jsonl` in
  `conformance/fixtures/mission_next/replay/` -- 8-event JSONL stream covering
  the full mission-next lifecycle. Each line is a complete `Event` envelope.
  Consumers replay through projections for integration testing.
- `load_replay_stream()` in `spec_kitty_events.conformance` for programmatic
  replay fixture access.

### Fixed

- **First tagged release with mission-next contracts**: v2.3.0 was committed
  but never tagged. This release (v2.3.1) is the first tagged release shipping
  the mission-next reducer with all three correctness guards:
  - Lifecycle `MissionCompleted` alias collision rejected via payload validation
  - `run_id` consistency enforced on all post-start events
  - Malformed payloads converted to anomalies (no reducer crash)

## [2.3.0] - 2026-02-17

### Added

- **Mission-next runtime contracts**: 7 event type constants (`MissionRunStarted`,
  `NextStepPlanned`, `NextStepIssued`, `NextStepAutoCompleted`,
  `DecisionInputRequested`, `DecisionInputAnswered`, `MissionRunCompleted`)
  and `MISSION_NEXT_EVENT_TYPES` frozenset.
- `RuntimeActorIdentity` value object mirroring the runtime's `ActorIdentity`
  schema (human, llm, service actor types with provider/model/tool metadata).
- 6 typed payload models for run-scoped mission execution events.
- `MissionRunStatus` enum (`RUNNING`, `COMPLETED`) with `TERMINAL_RUN_STATUSES`.
- `MissionNextAnomaly` and `ReducedMissionRunState` reducer output models.
- `reduce_mission_next_events()` — deterministic reducer for mission run state
  materialization with step tracking, decision lifecycle, and anomaly detection.
- Compatibility alias — `"MissionCompleted"` accepted as `"MissionRunCompleted"`
  for run-scoped events during migration window.
- `NextStepPlanned` reserved constant (payload contract deferred until runtime emits).
- 7 new JSON Schema files for mission-next models (44 total).
- 9 conformance payload fixtures (6 valid, 3 invalid) in `mission_next/` category.
- Hypothesis property tests for reducer determinism (200 permutations) and
  idempotent dedup (100 examples).
- 22 new exports (total package exports: 126).

## [2.2.0] - 2026-02-17

### Added

- **UUID event ID acceptance** (backward-compatible): Envelope fields (`event_id`,
  `causation_id`, `correlation_id`) now accept ULID (26-char Crockford base32),
  hyphenated UUID (36-char), and bare hex UUID (32-char).
- `normalize_event_id()` public function for canonical ID normalization.
  Exported in `__init__.py`.
- JSON Schema patterns widened for all 3 inbound formats with strict Crockford
  base32 validation for ULIDs.
- 2 new conformance fixtures: `event-uuid-hyphenated`, `event-uuid-bare`.

### Changed

- **ULID canonicalization**: 26-char ULID IDs are now uppercased to canonical form
  and validated against Crockford base32 charset (I, L, O, U rejected).
- **UUID canonicalization**: UUID IDs lowercased to canonical hyphenated form.

## [2.1.0] - 2026-02-15

### Added

- **Collaboration event contracts** (Feature 006):
  - 14 new event type constants and `COLLABORATION_EVENT_TYPES` frozenset
  - 3 identity/target models: `ParticipantIdentity`, `AuthPrincipalBinding`, `FocusTarget`
  - 14 typed payload models for participant lifecycle, drive intent, focus, step execution,
    advisory warnings, communication, and session linking
  - `ReducedCollaborationState` materialized view with 15 fields
  - `reduce_collaboration_events()` -- dual-mode reducer (strict/permissive) with seeded roster
    support
  - `UnknownParticipantError` for strict mode enforcement
  - `CollaborationAnomaly` for non-fatal issue recording
  - 17 new JSON Schema files for collaboration models (28 total)
  - 7 conformance payload fixtures (5 valid, 2 invalid)
  - Hypothesis property tests for reducer determinism
  - Performance benchmark (10K events in <1s)
- 36 new exports (total package exports: 104)
- SaaS-authoritative participation model documentation
- Canonical envelope mapping convention

### Changed

- **Version**: Graduated from `2.0.0rc1` to `2.1.0`.
- **Public API**: 104 exports in `__init__.py` (up from 68 in 2.0.0rc1). Added 14 event type
  constants, 3 identity/target models, 14 payload models, 3 reducer/error models, and
  `COLLABORATION_EVENT_TYPES` frozenset and `reduce_collaboration_events` function.

## [2.0.0rc1] - 2026-02-12

### Added

- **Lane Mapping Contract** (Feature 005, WP01): `SyncLaneV1` enum with 4 consumer-facing lanes
  (`planned`, `doing`, `for_review`, `done`), `CANONICAL_TO_SYNC_V1` immutable mapping, and
  `canonical_to_sync_v1()` function. Consumers import this instead of hardcoding the 7-to-4 lane
  mapping. See [COMPATIBILITY.md](COMPATIBILITY.md) for the full mapping table.
- **JSON Schema Artifacts** (Feature 005, WP02): 11 JSON Schema files generated from Pydantic v2
  models, committed as canonical contract documents. Build-time generation script with CI drift
  detection (`python -m spec_kitty_events.schemas.generate --check`). Schemas available via
  `load_schema()` and `list_schemas()` from `spec_kitty_events.schemas`.
- **Conformance Validator API** (Feature 005, WP03): `validate_event()` with dual-layer validation
  (Pydantic primary + JSON Schema secondary). Returns structured `ConformanceResult` with separate
  `model_violations` and `schema_violations` buckets. Graceful degradation when `jsonschema` is not
  installed (unless `strict=True`).
- **Canonical Fixtures** (Feature 005, WP04): Manifest-driven fixture suite with `load_fixtures()`
  and `FixtureCase` dataclass for programmatic access. Categories: `events`, `lane_mapping`,
  `edge_cases`. Bundled as package data.
- **Conformance Test Suite** (Feature 005, WP05): Pytest-runnable via
  `pytest --pyargs spec_kitty_events.conformance`. Manifest-driven tests covering all event types,
  lane mappings, and edge cases. Consumer test helpers: `assert_payload_conforms()`,
  `assert_payload_fails()`, `assert_lane_mapping()`.
- **`[conformance]` Optional Extra** (Feature 005, WP06):
  `pip install spec-kitty-events[conformance]` adds `jsonschema>=4.21.0,<5.0.0` for full
  dual-layer validation.

### Changed

- **Version**: Graduated from `0.4.0-alpha` to `2.0.0rc1` (PEP 440 compliant).
- **SCHEMA_VERSION**: Updated to `"2.0.0"` (locked for the 2.x series lifetime).
- **Public API**: 68 exports in `__init__.py` (up from 65 in 0.4.0-alpha). Added `SyncLaneV1`,
  `CANONICAL_TO_SYNC_V1`, and `canonical_to_sync_v1`.

### Migration from 0.4.x

> Full migration guide in [COMPATIBILITY.md](COMPATIBILITY.md).

1. **Update dependency pin**:
   ```toml
   # pyproject.toml
   dependencies = [
       "spec-kitty-events>=2.0.0rc1,<3.0.0",
   ]
   ```

2. **Replace hardcoded lane mappings** with the canonical contract:
   ```python
   # Before (consumer code):
   LANE_MAP = {"planned": "planned", "in_progress": "doing", ...}
   sync = LANE_MAP[lane_value]

   # After:
   from spec_kitty_events import Lane, SyncLaneV1, canonical_to_sync_v1
   sync_lane = canonical_to_sync_v1(Lane.IN_PROGRESS)  # SyncLaneV1.DOING
   ```

3. **Replace local status enums** with `SyncLaneV1` import:
   ```python
   # Before:
   class MyStatus(str, Enum):
       PLANNED = "planned"
       DOING = "doing"
       ...


   # After:
   from spec_kitty_events import SyncLaneV1
   # Use SyncLaneV1.PLANNED, SyncLaneV1.DOING, etc.
   ```

4. **Add conformance CI step** (recommended):
   ```bash
   pip install "spec-kitty-events[conformance]>=2.0.0rc1,<3.0.0"
   pytest --pyargs spec_kitty_events.conformance -v
   ```

5. **Event model changes**: The `Event` model now requires `correlation_id` (ULID) and includes
   `schema_version` (default `"1.0.0"`) and `data_tier` (default `0`). If you construct `Event`
   instances directly, add `correlation_id` to your constructors.

## [0.4.0-alpha] - 2026-02-09

### Added

- **Canonical Event Contract** (Feature 004): `correlation_id`, `schema_version`, `data_tier`
  fields on `Event` model. Mission lifecycle event contracts: `MissionStarted`, `MissionCompleted`,
  `MissionCancelled`, `PhaseEntered`, `ReviewRollback` with typed payload models.
- **Lifecycle Reducer**: `reduce_lifecycle_events()` with cancel-beats-re-open precedence,
  rollback-aware phase tracking, and deterministic ordering.
- **Mission Constants**: `SCHEMA_VERSION`, `MISSION_EVENT_TYPES`, `TERMINAL_MISSION_STATUSES`,
  `MissionStatus` enum.
- **Lifecycle Output Models**: `LifecycleAnomaly`, `ReducedMissionState`.

## [0.3.0-alpha] - 2026-02-08

### Added

- **Status State Model Contracts** (Feature 003): 7-lane canonical status model with `Lane` enum,
  transition validation, and deterministic reducer.
- **Enums**: `Lane` (7 lanes), `ExecutionMode` (worktree | direct_repo).
- **Evidence Models**: `RepoEvidence`, `VerificationEntry`, `ReviewVerdict`, `DoneEvidence`.
- **Transition Models**: `ForceMetadata`, `StatusTransitionPayload` (immutable, cross-field
  validated), `TransitionValidationResult`, `TransitionError`.
- **Reducer**: `reduce_status_events()` with rollback-aware precedence, `WPState`,
  `TransitionAnomaly`, `ReducedStatus`.
- **Utilities**: `normalize_lane()` (alias handling), `validate_transition()`,
  `status_event_sort_key()`, `dedup_events()`.
- **Constants**: `TERMINAL_LANES`, `LANE_ALIASES`, `WP_STATUS_CHANGED`.

## [0.2.0-alpha] - 2026-02-07

### Added

- **GitHub Gate Observability Contracts** (Feature 002): `GatePayloadBase`, `GatePassedPayload`,
  `GateFailedPayload` models. `map_check_run_conclusion()` for deterministic mapping from GitHub
  `check_run` conclusion strings to event types. `UnknownConclusionError` exception.
- Ignored conclusions (`neutral`, `skipped`, `stale`) logged with optional callback.

## [0.1.1-alpha] - 2026-02-07

### Added

- `project_uuid` field on `Event` model (required, `uuid.UUID`).
- `project_slug` field on `Event` model (optional, `str`, default `None`).

### Breaking Changes

- All `Event()` constructors must now include `project_uuid` parameter.

## [0.1.0-alpha] - 2026-01-27

### Added

- **Core Event Model**: Immutable `Event` with causal metadata (Pydantic frozen). ULID event IDs,
  Lamport clocks, causation chains.
- **Lamport Clocks**: `LamportClock` with `tick()`, `update()`, `current()`.
- **Conflict Detection**: `is_concurrent()`, `total_order_key()`, `topological_sort()`.
- **CRDT Merge Functions**: `merge_gset()` (grow-only sets), `merge_counter()` (with dedup).
- **State-Machine Merge**: `state_machine_merge()` with priority-based winner selection.
- **Error Logging**: `ErrorLog` with append-only semantics and retention policy.
- **Storage Adapters**: Abstract base classes (`EventStore`, `ClockStorage`, `ErrorStorage`) and
  in-memory implementations.
- **Type Safety**: Full `mypy --strict` compliance, `py.typed` marker (PEP 561).

---

[2.3.1]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v2.0.0rc1...v2.1.0
[2.0.0rc1]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v0.4.0-alpha...v2.0.0rc1
[0.4.0-alpha]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v0.3.0-alpha...v0.4.0-alpha
[0.3.0-alpha]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v0.2.0-alpha...v0.3.0-alpha
[0.2.0-alpha]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v0.1.1-alpha...v0.2.0-alpha
[0.1.1-alpha]: https://github.com/Priivacy-ai/spec-kitty-events/compare/v0.1.0-alpha...v0.1.1-alpha
[0.1.0-alpha]: https://github.com/Priivacy-ai/spec-kitty-events/releases/tag/v0.1.0-alpha
