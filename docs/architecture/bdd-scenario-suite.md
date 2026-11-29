---
title: The BDD scenario suite
description: The black-box Gherkin suite over the event contract — what it proves, its layout and closed tag vocabulary, the pytest-bdd and Cucumber-JVM bindings, and where CI runs it.
doc_status: active
updated: 2026-11-29T00:00:00Z
type: Architecture
kind: Explanation
related:
  - architecture/overview
  - architecture/services
  - guides/contributing
---

# The BDD scenario suite

`tests/scenarios/` holds Gherkin scenarios that state what the event contract promises **every
language binding**, independent of the Python reference implementation (epic #121, documented
by #122). This page explains the design. The rules that the contract check enforces, and the
available steps of each area, live next to the scenarios in
[`tests/scenarios/README.md`](https://github.com/spec-kitty/spec-kitty-events/blob/main/tests/scenarios/README.md)
and in each area's `README.md`. When this page and that file disagree, that file is right.

## What the suite proves

- **Black-box over the committed contract.** A scenario names a fixture class or a manifest
  entry, and checks the outcome against what that fixture pins (`expected`,
  `expected_error_code`, `expected_error_codes`). It never copies an envelope, a row or a
  schema, so the committed schemas and fixtures under `src/spec_kitty_events/` stay the
  single source of truth. A new fixture in a covered class is picked up without editing a
  feature file.
- **Promises, not implementation.** Each scenario carries one promise id. Each area's
  `PROMISES.md` maps that id to its guarantee, the requirement that states it, and the
  bindings that run it.
- **It adds to the conformance gate, it does not replace it.** The packaged conformance suite
  (`uv run pytest --pyargs spec_kitty_events.conformance`) stays the contract that other repos
  consume. The scenarios are test-only and do not ship in the wheel.

## Layout

One folder per area, and one folder per behaviour inside it:

```text
tests/scenarios/<area>/<behaviour>/<behaviour>.feature
tests/scenarios/<area>/README.md     # index of the area and its available-steps table
tests/scenarios/<area>/PROMISES.md   # promise id -> guarantee, requirement and binding
tests/scenarios/<area>/conftest.py   # the area's pytest-bdd step definitions
tests/scenarios/<area>/test_*.py     # binds the area's features
tests/scenarios/jvm-runners.json     # which Gradle project runs which areas on the JVM
```

The areas are `envelope/`, `ledger/`, `replay/`, `upcast/`, `compatibility/` and `status/`.
The scenarios README lists what each one covers and which bindings run it.

## Tags

The tag vocabulary is closed: the contract check reports any other tag as `UNKNOWN_TAG`.
Scenario, Feature and Rule tags never become pytest marks.

| Tag | Meaning |
|-----|---------|
| `@promise:PR-EVENTS-<AREA>-NNN` | Required on every scenario. It is unique across the suite (an outline counts once). |
| `@wip` | A draft. It needs `@wip-owner:<handle>` and `@wip-since:<YYYY-MM-DD>`, runs as a non-strict xfail and does not gate. |
| `@manual` | A specified promise that this repo's CI cannot run (for example, it needs a host or an operator-run step). It needs `@manual-reason:<text>`, runs in no binding, and is never combined with `@wip`, `@jvm` or `@jvm-only`. |
| `@defect:<issue>` | Links a known defect. |
| `@jvm` | Cucumber-JVM binds the scenario as well as pytest-bdd. Every step must match exactly one Java step definition. |
| `@jvm-only` | Cucumber-JVM alone binds the scenario: the promise is one that only the JVM services implement. Never combined with `@jvm`. |

Tags on a Feature or a Rule apply to every scenario under it. **An `Examples:` block takes no
tags** (`EXAMPLES_TAG`). Tag the Scenario Outline instead, or split the rows into their own
outline.

## The bindings

- **pytest-bdd is the reference binding.** It binds every scenario except the `@jvm-only` ones. It
  runs `@wip` scenarios as non-strict xfails and skips `@manual` ones with their reason. CI runs
  it on every PR (see [Where it runs](#where-it-runs)). Locally it is part of `make test-fast`,
  and it runs on its own as `acceptance` runs it:
  `uv run pytest --no-cov -W error::pytest.PytestUnknownMarkWarning tests/scenarios`.
- **Cucumber-JVM binds the `@jvm` and `@jvm-only` subset**, on the same feature files, read in
  place. [`jvm-runners.json`](https://github.com/spec-kitty/spec-kitty-events/blob/main/tests/scenarios/jvm-runners.json)
  names each runner: the Gradle project, its test sources, its glue package and its areas.
  An area belongs to at most one runner.

  | Runner | Areas |
  |--------|-------|
  | `:java-binding` | `upcast/` |
  | `:event-log` | `status/append/` |
  | `:command-cli` | `status/transition/` |

  The build-logic plugin `events.scenarios` gives each runner's project a `scenarios` task.
  That task is part of `check`, so `./gradlew verifyAll` runs it. It runs the runner's gating
  JVM scenarios through Cucumber's own CLI. It fails when a scenario fails, a step is
  undefined, or the scenarios that ran differ, in number or as a set, from those the tags
  select. The contract check's own parser derives both on every run
  (`scripts/ci/scenario_contract.py --jvm-count <project>` for the count), never from a
  hand-kept list. A JVM step has the same text as its Python
  twin, and step code stays in test sources.

## Where it runs

| Check | What it runs |
|-------|--------------|
| `acceptance` (required) | The scenario contract check (`scripts/ci/scenario_contract.py`, standard library, no JDK) and the pytest-bdd scenarios, as named steps on every PR. |
| `service-gate` (required) | Always reports. It fails when a job it needs fails, among them the `gradle` job's `./gradlew verifyAll`, which runs every runner's `scenarios` task with its scenario count asserted. On a PR the `detect` job skips `gradle` unless the change touches the paths `service.yml` lists, `tests/scenarios/` among them. |
| `ci.yml` `suite` (not required) | The deterministic CI suite, on a PR labelled `squad:passed` or `squad:exhausted`. It collects `tests/scenarios/` again with the rest of `tests/`. |

A `pr:pause-ci` label pauses a PR's CI, these checks included.

The contract check runs the suite through none of the bindings. It checks the layout, the tag
rules, that every step of a gating scenario binds exactly once in each binding it claims, the
runners in `jvm-runners.json` against the Gradle build, that each area's `README.md` has a steps
table whose keywords match their groups, and that its `PROMISES.md` agrees with its scenarios.
The check does not compare the steps table with the step definitions: keeping it complete is
the author's job. Each rule has a broken fixture under
`tests/fixtures/scenario_contract/` that proves it can fail.

## Adding to the suite

**A new area:**

1. Create `tests/scenarios/<area>/`, with an `__init__.py` like the other areas, and one
   `<behaviour>/<behaviour>.feature` per behaviour.
2. Add the area's `conftest.py` (its step definitions) and a `test_*.py` that binds its
   features. Keep step helpers in `tests/support/` or the `conftest.py`. A new public symbol in
   `spec_kitty_events` needs maintainer approval first.
3. Write the area's `README.md`, with its available-steps table, and its `PROMISES.md`, which
   declares `JVM binding: none|partial|full` and gives one row per promise.
4. Add the area to the table in `tests/scenarios/README.md`, then run
   `uv run python scripts/ci/scenario_contract.py` and
   `uv run pytest --no-cov -W error::pytest.PytestUnknownMarkWarning tests/scenarios`.

**A new JVM runner** (an area or behaviour that a Gradle project binds):

1. Apply `id("events.scenarios")` in the project's build file.
2. Add the runner to `jvm-runners.json` (project, `testSources`, `glue`, `areas`; `testSources`
   must be the project's own `src/test/java`, else `BAD_RUNNER`) in the same change
   as its first `@jvm` or `@jvm-only` tag: a JVM tag in an area no runner runs is
   `JVM_SCENARIO_NOT_RUN`, and a runner with no gating JVM scenario is `BAD_RUNNER`.
3. Write the Java step definitions in that glue package, under `<projectDir>/src/test/java`,
   with the same step text as the Python twins.
4. Tag the scenarios, set their `PROMISES.md` rows to `python, jvm` or `jvm` and the area's
   `JVM binding:` header to `partial` or `full` to match (else `BINDING_MISMATCH`), and run the
   contract check and that project's `scenarios` task (JDK 25 and a Python 3.10+ `python3` on
   `PATH`; see [Contributing](/guides/contributing/#commands)).
