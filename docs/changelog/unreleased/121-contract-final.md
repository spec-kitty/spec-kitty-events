---
section: Changed
---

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
