"""Per-PR contract check for the BDD scenarios (no JDK, stdlib only; spec-kitty-events#197).

Runs ``scripts/ci/scenario_contract.py`` over the real ``tests/scenarios`` tree and over the
broken fixtures in ``tests/fixtures/scenario_contract/`` (one rule each) to prove every rule can
fail, then pins the reader's Background handling, the finding order and the CLI exit codes.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import random
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "ci" / "scenario_contract.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "scenario_contract"
FIXTURE_FEATURES = FIXTURES / "features"
FIXTURE_AREAS = FIXTURES / "areas"
FIXTURE_STEPS = FIXTURES / "steps"
FIXTURE_JVM_STEPS = FIXTURES / "steps_jvm"
REAL_FEATURES = REPO_ROOT / "tests" / "scenarios"
REAL_JVM_STEPS = REPO_ROOT / "java" / "src" / "test" / "java"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("scenario_contract", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


contract = _load()


@pytest.fixture(scope="module")
def fixture_defs() -> list:
    defs, problems = contract.load_python_step_definitions(FIXTURE_STEPS)
    assert problems == []
    return defs


def _codes(problems, severity: str = "error") -> list[str]:
    return sorted(p.code for p in problems if p.severity == severity)


# --- one broken fixture per feature-level rule ---------------------------------------------

EXPECTED_FEATURE_ERRORS = {
    "parse_error.feature": ["PARSE_ERROR"],
    "leading_bullet.feature": ["PARSE_ERROR"],
    "no_scenarios.feature": ["NO_SCENARIOS"],
    "no_steps.feature": ["NO_STEPS"],
    "outline_no_examples.feature": ["NO_EXAMPLES"],
    "unbound_step.feature": ["UNBOUND_STEP"],
    "wrong_keyword.feature": ["UNBOUND_STEP"],
    "background_unbound.feature": ["UNBOUND_STEP"],
    "outline_unbound.feature": ["UNBOUND_STEP"],
    "ambiguous_step.feature": ["AMBIGUOUS_STEP"],
    "missing_promise.feature": ["MISSING_PROMISE"],
    "bad_promise.feature": ["BAD_PROMISE_ID"],
    "duplicate_promise.feature": ["DUPLICATE_PROMISE"],
    "duplicate_promise_across_scenarios.feature": ["DUPLICATE_PROMISE"],
    "feature_level_promise.feature": ["DUPLICATE_PROMISE"],
    "duplicate_promise_examples.feature": ["DUPLICATE_PROMISE"],  # the outline counts once
    # #302: both Examples tags are refused and reach no row, so the outline has no promise
    "examples_only_promise.feature": ["EXAMPLES_TAG"] * 2 + ["MISSING_PROMISE"],
    "unknown_tag.feature": ["UNKNOWN_TAG"],
    "unknown_prefixed_tag.feature": ["UNKNOWN_TAG"],
    "wip_missing_owner.feature": ["WIP_MISSING_OWNER"],
    "wip_missing_since.feature": ["WIP_MISSING_SINCE"],
    "bad_wip_owner.feature": ["BAD_WIP_OWNER"],
    "bad_wip_since.feature": ["BAD_WIP_SINCE"],
    "bad_defect.feature": ["BAD_DEFECT"],
    "jvm_tag.feature": ["BAD_BINDING_DECLARATION"],
    "manual_missing_reason.feature": ["MANUAL_MISSING_REASON"],
    "manual_empty_reason.feature": ["BAD_MANUAL_REASON"],
    "manual_with_wip.feature": ["MANUAL_WITH_WIP"],
    "manual_reason_without_manual.feature": ["MANUAL_REASON_WITHOUT_MANUAL"],
    "manual_on_examples.feature": ["EXAMPLES_TAG"] * 2,  # @manual and its reason
    "wip_on_examples.feature": ["EXAMPLES_TAG"] * 3,  # @wip, its owner and its date (#290)
    # the unregistered jvm claim, and @manual refusing any jvm claim (#291)
    "manual_with_jvm.feature": ["BAD_BINDING_DECLARATION", "MANUAL_WITH_JVM"],
    "manual_with_jvm_only.feature": ["BAD_BINDING_DECLARATION", "MANUAL_WITH_JVM"],
    "jvm_only_tag.feature": ["BAD_BINDING_DECLARATION"],
    # the Examples tag alone: it reaches no row, so no row claims the unregistered jvm
    "jvm_only_on_examples.feature": ["EXAMPLES_TAG"],
    # both tags claim an unregistered jvm, and they contradict each other
    "jvm_only_with_jvm.feature": ["BAD_BINDING_DECLARATION"] * 2 + ["JVM_ONLY_WITH_JVM"],
}


@pytest.mark.parametrize("name,codes", sorted(EXPECTED_FEATURE_ERRORS.items()))
def test_each_broken_feature_reports_its_rule(name: str, codes: list[str], fixture_defs) -> None:
    problems = contract.check_feature_file(FIXTURE_FEATURES / name, fixture_defs)
    assert _codes(problems) == codes


def test_every_feature_fixture_is_expected() -> None:
    on_disk = {p.name for p in FIXTURE_FEATURES.glob("*.feature")}
    assert on_disk == set(EXPECTED_FEATURE_ERRORS) | {
        "valid.feature",
        "wip_unbound.feature",
        "manual_valid.feature",
    }


def test_valid_feature_is_clean(fixture_defs) -> None:
    assert contract.check_feature_file(FIXTURE_FEATURES / "valid.feature", fixture_defs) == []


def test_unbound_steps_of_a_wip_scenario_are_information_only(fixture_defs) -> None:
    problems = contract.check_feature_file(FIXTURE_FEATURES / "wip_unbound.feature", fixture_defs)
    assert _codes(problems) == []
    assert _codes(problems, "info") == ["UNBOUND_STEP"]


def test_manual_scenario_is_clean_and_does_not_gate(fixture_defs) -> None:
    """A @manual promise with its reason passes; its unbound step is information only."""
    path = FIXTURE_FEATURES / "manual_valid.feature"
    problems = contract.check_feature_file(path, fixture_defs)
    assert _codes(problems) == []
    assert _codes(problems, "info") == ["UNBOUND_STEP"]
    scenarios, _ = contract.parse_feature(path)
    assert [contract.is_gating(s) for s in scenarios] == [False]


@pytest.mark.parametrize("name", ["manual_with_jvm.feature", "manual_with_jvm_only.feature"])
def test_manual_with_a_jvm_claim_is_refused_at_the_manual_tag(name: str, fixture_defs) -> None:
    """#291: with jvm registered, MANUAL_WITH_JVM is the only finding, on the @manual line."""
    problems = contract.check_feature_file(
        FIXTURE_FEATURES / name, fixture_defs, registered=("python", "jvm")
    )
    assert [(p.code, p.line) for p in problems if p.severity == "error"] == [("MANUAL_WITH_JVM", 5)]


def test_wip_on_examples_is_refused_at_each_tag_line(fixture_defs) -> None:
    """#290: pytest-bdd turns Examples tags into raw marks, so the row would fail, not xfail."""
    problems = contract.check_feature_file(
        FIXTURE_FEATURES / "wip_on_examples.feature", fixture_defs
    )
    assert [(p.code, p.line) for p in problems if p.severity == "error"] == [
        ("EXAMPLES_TAG", 7)
    ] * 3


def test_every_examples_tag_is_refused_and_reaches_no_row(fixture_defs) -> None:
    """#302: one rule for every tag on an Examples block, vocabulary or not, at the tag's line;
    the rows keep only the outline's tags."""
    text = (
        "Feature: F\n\n  @promise:PR-EVENTS-FIXTURE-001\n  Scenario Outline: Rows <value>\n"
        '    Given the value "<value>"\n\n    @jvm @wip @not-in-the-vocabulary\n'
        "    Examples:\n      | value |\n      | one   |\n"
    )
    scenarios, problems = contract.parse_feature_text(text, "f.feature")
    assert [(p.code, p.line) for p in problems] == [("EXAMPLES_TAG", 7)] * 3
    assert [t.name for t in scenarios[0].tags] == ["promise:PR-EVENTS-FIXTURE-001"]
    assert (scenarios[0].pickle, scenarios[0].row_line) == ("Rows one", 10)


# Findings about a tag point at the tag's line, not at the scenario line below it.
TAG_LINES = {
    "bad_promise.feature": 3,
    "duplicate_promise.feature": 4,
    "feature_level_promise.feature": 1,
    "unknown_tag.feature": 3,
    "wip_missing_owner.feature": 4,
    "bad_wip_since.feature": 4,
    "jvm_tag.feature": 3,
    "manual_missing_reason.feature": 4,
    "manual_with_wip.feature": 4,
    "manual_empty_reason.feature": 4,
    "manual_reason_without_manual.feature": 4,
}


@pytest.mark.parametrize("name,line", sorted(TAG_LINES.items()))
def test_tag_findings_point_at_the_tag_line(name: str, line: int, fixture_defs) -> None:
    problems = contract.check_feature_file(FIXTURE_FEATURES / name, fixture_defs)
    assert [p.line for p in problems if p.severity == "error"] == [line]
    scenario_lines = [
        number
        for number, text in enumerate((FIXTURE_FEATURES / name).read_text().splitlines(), 1)
        if text.strip().startswith("Scenario")
    ]
    assert line not in scenario_lines


# --- one broken fixture per area- or tree-level rule ---------------------------------------

EXPECTED_AREA_ERRORS = {
    "bad_layout": ["BAD_LAYOUT"],
    "missing_area_readme": ["MISSING_AREA_README"],
    "missing_steps_table": ["MISSING_STEPS_TABLE"],
    "step_group_mismatch": ["STEP_GROUP_MISMATCH"],
    "missing_promises_file": ["MISSING_BINDING_DECLARATION"],
    "missing_jvm_declaration": ["MISSING_BINDING_DECLARATION"],
    "bad_jvm_declaration": ["BAD_BINDING_DECLARATION"],
    "jvm_bound": ["BAD_BINDING_DECLARATION"] * 3,  # the @jvm tag, the row and the area line
    "bad_promise_binding": ["BAD_BINDING_DECLARATION"],
    "binding_mismatch_wip": ["BINDING_MISMATCH"],
    "binding_mismatch_manual": ["BINDING_MISMATCH"],
    "promise_not_indexed": ["PROMISE_NOT_INDEXED"],
    "indexed_promise_unused": ["INDEXED_PROMISE_UNUSED"],
    "duplicate_promise_across_files": ["DUPLICATE_PROMISE"],
    "duplicate_promise_row": ["DUPLICATE_PROMISE"],
    "bad_indexed_promise": ["BAD_PROMISE_ID"],
    "no_gating_scenarios": ["NO_GATING_SCENARIOS"],
    "no_features": ["NO_FEATURES"],
}


def _check_area(name: str, **kwargs):
    return contract.check_tree(FIXTURE_AREAS / name, {"python": FIXTURE_STEPS}, **kwargs)


@pytest.mark.parametrize("name,codes", sorted(EXPECTED_AREA_ERRORS.items()))
def test_each_broken_area_reports_its_rule(name: str, codes: list[str]) -> None:
    assert _codes(_check_area(name)) == codes


def test_every_area_fixture_is_expected() -> None:
    on_disk = {p.name for p in FIXTURE_AREAS.iterdir() if p.is_dir()}
    assert on_disk == set(EXPECTED_AREA_ERRORS) | set(EXPECTED_WITH_JVM) | set(
        EXPECTED_WITH_JAVA_STEPS
    ) | {
        "valid",
        "manual_bound",
        "manual_jvm_full",
        "jvm_only_bound",
        "step_from_another_area",
    }


def test_steps_are_scoped_to_their_area_as_pytest_bdd_scopes_conftest() -> None:
    """A step defined in area a's conftest.py does not bind area b's feature, and a phrase both
    areas define is not ambiguous."""
    tree = FIXTURE_AREAS / "step_from_another_area"
    problems = contract.check_tree(tree)
    assert [(p.code, Path(p.file).relative_to(tree).as_posix(), p.line) for p in problems] == [
        ("UNBOUND_STEP", "b/beh/beh.feature", 6)
    ]


def test_valid_area_is_clean() -> None:
    assert _check_area("valid") == []


def test_manual_promise_counts_in_promises_with_binding_manual() -> None:
    assert _check_area("manual_bound") == []


def _jvm_reader(definitions):
    """A stand-in ``jvm`` step source that reads the given definitions as JVM ones."""

    def read(_directory: Path):
        return [dataclasses.replace(d, binding="jvm") for d in definitions], []

    return read


# Rules that only bite once a jvm step source is registered (D3 #199 / D4 #270).
EXPECTED_WITH_JVM = {
    "binding_mismatch_jvm_coverage": ["BINDING_MISMATCH"],
    "binding_mismatch_jvm_only": ["BINDING_MISMATCH"],  # a @jvm-only row says python, jvm
    "jvm_only_unbound": ["UNBOUND_STEP"],  # the jvm binds no step of a @jvm-only scenario
}


def _check_with_jvm(name: str, jvm_definitions) -> list:
    return contract.check_tree(
        FIXTURE_AREAS / name,
        {"python": FIXTURE_STEPS, "jvm": FIXTURE_STEPS},
        sources={**contract.STEP_SOURCES, "jvm": _jvm_reader(jvm_definitions)},
    )


def _jvm_only_definition():
    text = "only the jvm binds this"
    return contract.StepDefinition(
        binding="python",  # _jvm_reader re-labels every definition as jvm
        keyword="Given",
        expression=text,
        source="Steps.java:1",
        regex=re.compile(re.escape(text)),
    )


def test_a_jvm_only_promise_is_bound_by_the_jvm_alone(fixture_defs) -> None:
    """Python has no step for it, yet the area is clean: the JVM alone binds a @jvm-only
    scenario, its row says jvm, and it makes the area's JVM binding full."""
    assert not any(d.regex.fullmatch("only the jvm binds this") for d in fixture_defs)
    assert _check_with_jvm("jvm_only_bound", [*fixture_defs, _jvm_only_definition()]) == []
    scenarios, _ = contract.parse_feature(
        FIXTURE_AREAS / "jvm_only_bound" / "area" / "behaviour" / "behaviour.feature"
    )
    assert [contract.claimed_bindings(s) for s in scenarios] == [("jvm",)]


def test_manual_rows_never_count_towards_jvm_coverage(fixture_defs) -> None:
    assert _check_with_jvm("manual_jvm_full", fixture_defs) == []


@pytest.mark.parametrize("name,codes", sorted(EXPECTED_WITH_JVM.items()))
def test_each_broken_area_reports_its_rule_once_jvm_is_registered(
    name: str, codes: list[str], fixture_defs
) -> None:
    assert _codes(_check_with_jvm(name, fixture_defs)) == codes


def test_step_sources_are_a_registry_keyed_by_binding_name(fixture_defs) -> None:
    """Plugging a ``jvm`` reader in, with a step folder, is all a JVM binding needs."""
    assert sorted(contract.STEP_SOURCES) == ["jvm", "python"]
    assert contract.STEP_SOURCES["jvm"] is contract.load_jvm_step_definitions
    assert _check_with_jvm("jvm_bound", fixture_defs) == []


def test_a_jvm_scenario_is_matched_against_the_jvm_steps(fixture_defs) -> None:
    problems = _check_with_jvm("jvm_bound", [])
    assert _codes(problems) == ["UNBOUND_STEP"] * 3
    assert all("(jvm)" in p.message for p in problems)


def test_a_registered_source_without_a_step_folder_is_not_a_binding(fixture_defs) -> None:
    problems = contract.check_tree(
        FIXTURE_AREAS / "jvm_bound",
        {"python": FIXTURE_STEPS},
        sources={**contract.STEP_SOURCES, "jvm": _jvm_reader(fixture_defs)},
    )
    assert _codes(problems) == ["BAD_BINDING_DECLARATION"] * 3


def test_steps_for_an_unregistered_binding_are_a_bad_binding_declaration() -> None:
    problems = contract.check_tree(
        FIXTURE_AREAS / "valid", {"python": FIXTURE_STEPS, "kotlin": FIXTURE_STEPS}
    )
    assert _codes(problems) == ["BAD_BINDING_DECLARATION"]


# --- the jvm step source: Cucumber-JVM annotations read as Java source (#199) ----------------

# Areas checked with the real jvm reader over steps_jvm/ (Steps.java).
EXPECTED_WITH_JAVA_STEPS = {
    "jvm_step_missing": ["UNBOUND_STEP"],  # an @jvm claim whose step has no Java definition
}


def _check_with_java_steps(name: str) -> list:
    return contract.check_tree(
        FIXTURE_AREAS / name, {"python": FIXTURE_STEPS, "jvm": FIXTURE_JVM_STEPS}
    )


@pytest.mark.parametrize("name,codes", sorted(EXPECTED_WITH_JAVA_STEPS.items()))
def test_a_jvm_claim_without_a_java_step_fails_the_check(name: str, codes: list[str]) -> None:
    problems = _check_with_java_steps(name)
    assert _codes(problems) == codes
    (problem,) = problems
    assert (Path(problem.file).name, problem.line) == ("behaviour.feature", 6)
    assert problem.message == """no step definition matches 'Given the value "x" (jvm)'"""


def test_a_jvm_claim_with_every_java_step_is_clean() -> None:
    assert _check_with_java_steps("jvm_bound") == []


def test_the_jvm_reader_reads_annotations_and_skips_comments() -> None:
    defs, problems = contract.load_jvm_step_definitions(FIXTURE_JVM_STEPS)
    assert problems == []
    assert [(d.binding, d.keyword, d.expression, d.source) for d in defs] == [
        ("jvm", "*", "a thing", "Steps.java:9"),
        ("jvm", "*", "it happens", "Steps.java:12"),
        ("jvm", "*", "it holds", "Steps.java:15"),
    ]


def test_unsupported_java_expressions_are_reported_with_their_line() -> None:
    defs, problems = contract.load_jvm_step_definitions(FIXTURES / "steps_jvm_unsupported")
    assert defs == []
    assert [(p.code, p.line) for p in problems] == [
        ("UNSUPPORTED_EXPRESSION", n) for n in (7, 10, 13, 17, 20, 23, 26, 30, 33, 36, 39)
    ]


# #306: what Cucumber 17.1.0 does with each regex-mode source, checked against its jar on JDK 25:
# refused (java.util.regex throws PatternSyntaxException, rethrown as "You cannot use anchors"
# when a {...} is present) or accepted.
JAVA_REGEX_REFUSED = [
    "^{int}$",
    "{int}$",
    "^{word}",
    "/{int}/",
    "^a{,3}$",
    "^a{ 2}$",
    "^a{2 }$",
    "^a{}$",
    "^a{x}$",
    "^a{3,2}$",
    "^a{2147483648}$",
    "^a{2}{,3}$",
    "^\\\\{int}$",  # an escaped backslash, then a brace
    "^(?P<n>a)$",
    "^(?P=n)$",
    "^a(?#c)$",
    "^(?(1)a|b)$",
    "(?a)^\\w$",
    "^(?L:a)$",
    "^[[a]$",
    "^[{2}$",
]
JAVA_REGEX_ACCEPTED = [
    "^a{2}$",
    "^a{2,}$",
    "^a{2,3}$",
    "^a{2}{3}$",
    "^{2}a$",
    "^(|{2})$",
    "^a\\{$",
    "^\\{int}$",
    "^[{]$",
    "^[]{]$",
    "^[^]{]$",
    "^[a[{]]$",
    "^\\Q{int}\\E$",
    "^\\p{Lu}$",
    "^\\x{41}$",
    "^(?<n>a)$",
    "^\\c{$",
    "^a\\c{2}$",
]


@pytest.mark.parametrize("expression", JAVA_REGEX_REFUSED)
def test_regexes_java_refuses_are_unsupported(expression: str) -> None:
    source = expression[1:-1] if expression.startswith("/") else expression
    assert contract.java_regex_refusal(source) is not None  # Java's reason, not Python's
    with pytest.raises(contract.UnsupportedExpressionError, match="java.util.regex"):
        contract.cucumber_expression_to_regex(expression)


def test_an_inline_unicode_flag_is_unsupported_not_a_crash() -> None:
    """Java accepts (?u) (UNICODE_CASE); Python refuses it beside re.ASCII with a ValueError."""
    with pytest.raises(contract.UnsupportedExpressionError, match=r"\(\?u\)"):
        contract.cucumber_expression_to_regex("(?u)^\\w$")


def test_cucumber_expression_parameters_are_ascii_as_in_java() -> None:
    """#306: Cucumber builds {int} and {word} from \\d and \\s, ASCII-only in Java."""
    assert not contract.cucumber_expression_to_regex("I have {int} cukes").fullmatch(
        "I have \u0663 cukes"
    )
    assert contract.cucumber_expression_to_regex("a {word}").fullmatch("a x\x1fy")


@pytest.mark.parametrize("expression", JAVA_REGEX_ACCEPTED)
def test_regexes_java_accepts_are_not_refused_for_java_reasons(expression: str) -> None:
    source = expression[1:-1] if expression.startswith("/") else expression
    assert contract.java_regex_refusal(source) is None


def test_regex_mode_classes_are_ascii_as_in_java() -> None:
    """#306: Cucumber compiles without UNICODE_CHARACTER_CLASS, so \\d and \\w are ASCII."""
    assert not contract.cucumber_expression_to_regex("^\\d$").fullmatch("\u0663")
    assert not contract.cucumber_expression_to_regex("^\\w+$").fullmatch("\u00e9")
    assert contract.cucumber_expression_to_regex("^\\d \\w+$").fullmatch("3 ab_9")


def test_a_java_folder_without_step_annotations_is_reported(tmp_path: Path) -> None:
    (tmp_path / "Plain.java").write_text("class Plain {}\n", encoding="utf-8")
    _defs, problems = contract.load_jvm_step_definitions(tmp_path)
    assert _codes(problems) == ["NO_STEP_DEFINITIONS"]


def test_an_unreadable_java_file_is_reported(tmp_path: Path) -> None:
    (tmp_path / "Bad.java").write_bytes(b"\xff\xfe")
    _defs, problems = contract.load_jvm_step_definitions(tmp_path)
    assert _codes(problems) == ["NO_STEP_DEFINITIONS", "STEP_FILE_UNREADABLE"]


def test_cucumber_jvm_ignores_the_keyword_so_equal_texts_are_ambiguous(tmp_path: Path) -> None:
    (tmp_path / "Steps.java").write_text(
        '@Given("a thing") void a() {}\n@Then("a thing") void b() {}\n'
        '@When("it happens") void c() {}\n@Then("it holds") void d() {}\n',
        encoding="utf-8",
    )
    problems = contract.check_tree(
        FIXTURE_AREAS / "jvm_bound", {"python": FIXTURE_STEPS, "jvm": tmp_path}
    )
    assert [(p.code, p.line) for p in problems] == [("AMBIGUOUS_STEP", 5)]
    assert "Steps.java:1, Steps.java:2" in problems[0].message


def test_a_binding_may_read_several_step_folders(tmp_path: Path) -> None:
    (tmp_path / "More.java").write_text('@Given("the value {string}") void v() {}\n', "utf-8")
    folders = {"python": FIXTURE_STEPS, "jvm": [FIXTURE_JVM_STEPS, tmp_path]}
    assert contract.check_tree(FIXTURE_AREAS / "jvm_step_missing", folders) == []


@pytest.mark.parametrize(
    "expression,matches,misses",
    [
        ("a thing", ["a thing"], ["a  thing", "A thing", "a thing!"]),
        ("the group {string}", ['the group "cli"', "the group 'cli'"], ['the group "a" or "b"']),
        ("{int} cases", ["12 cases", "-3 cases"], ["1.5 cases", "x cases"]),
        # #285: Cucumber's float regex (Locale.ENGLISH): no bare trailing point, an upper-case
        # exponent only, a comma groups thousands
        (
            "{float} percent",
            [
                "1.5 percent",
                "2 percent",
                ".5 percent",
                "-1.5 percent",
                "1,000.5 percent",
                "1E5 percent",
            ],
            ["x percent", "2. percent", "1. percent", "1e5 percent", "1.5E+3 percent"],
        ),
        ("{double} and {bigdecimal}", ["1.5E-3 and 7"], ["1. and 7"]),
        # the float look-ahead scans the rest of the step text: an empty float matches when a
        # digit follows anywhere later, as in Cucumber
        ("{float} percent", [], [" percent"]),
        ("a {float} b {int}", ["a  b 3"], ["a  b x"]),
        # Java's whitespace: a no-break space is text, an em space is whitespace (#285)
        ("a\u00a0b/c", ["a\u00a0b", "c"], ["a\u00a0c"]),
        ("a\u2003b/c", ["a\u2003b", "a\u2003c"], ["c"]),
        ("a {word} b", ["a x-y b"], ["a x y b"]),
        ("all of {}", ["all of anything at all", "all of "], []),
        ("a cucumber(s)", ["a cucumber", "a cucumbers"], ["a cucumberss"]),
        ("in the belly/stomach", ["in the belly", "in the stomach"], ["in the belly/stomach"]),
        (
            r"an escaped \(paren\) and \{brace\} and a\/b",
            ["an escaped (paren) and {brace} and a/b"],
            [],
        ),
        # #285: whitespace inside an optional, escapes inside an optional, escaped whitespace
        ("a (b c)", ["a b c", "a "], ["a b", "a c"]),
        (r"a (\(x\))", ["a (x)", "a "], ["a x"]),
        (r"a\ b", ["a b"], [r"a\ b"]),
        (r"x/y\ z", ["x", "y z"], ["x z", "y"]),
        (r"a \\ b", ["a \\ b"], ["a  b"]),
        # an alternative may hold an optional; alternation is bounded by { and } too
        ("a/b(s)", ["a", "b", "bs"], ["as"]),
        ("{int}st/nd", ["1st", "2nd"], ["3rd"]),
        ("a/b{int}", ["a1", "b2"], ["ab1"]),
        # an unmatched ) or } is text
        ("a) and b}", ["a) and b}"], []),
        ("^a (regex) of (\\d+)$", ["a regex of 12"], ["a (regex) of 12"]),
        ("/wrapped (\\w+)/", ["wrapped word"], ["/wrapped word/"]),
    ],
)
def test_cucumber_expressions_translate_to_full_match_regexes(
    expression: str, matches: list[str], misses: list[str]
) -> None:
    regex = contract.cucumber_expression_to_regex(expression)
    assert all(regex.fullmatch(text) for text in matches), regex.pattern
    assert not any(regex.fullmatch(text) for text in misses), regex.pattern


@pytest.mark.parametrize(
    "expression",
    [
        "a {color}",
        "a { b",
        "a ( b",
        "an (opt{int})",
        "x/{int}",
        "a//b",
        "^(unbalanced$",
        # #285: an illegal escape, a trailing backslash, an alternative that is only optionals
        r"a \x b",
        "a b\\",
        "a/(b) c",
        "(b)/a",
        # empty, nested and alternating optionals; an empty alternative at either end
        "a () b",
        "a ((b)c) d",
        "(" * 400 + "a" + ")" * 400,
        # a no-break space is not Java whitespace, so it cannot be escaped
        "a\\\u00a0b",
        "a (b/c)",
        "a/ b",
        "/a b",
    ],
)
def test_unsupported_cucumber_expressions_are_refused(expression: str) -> None:
    with pytest.raises(contract.UnsupportedExpressionError):
        contract.cucumber_expression_to_regex(expression)


@pytest.mark.parametrize(
    "source,expected",
    [
        ("a // b\nc", "a     \nc"),
        ("a /* b\nc */ d", "a     \n     d"),
        ('s = "// not a comment"; // gone', 's = "// not a comment";        '),
        ("c = '\"'; /* x */", "c = '\"';        "),
        ('t = """\n  /* kept */\n  """; // gone', 't = """\n  /* kept */\n  """;        '),
        ("/* unterminated\n", "               \n"),
    ],
)
def test_strip_java_comments_keeps_literals_and_line_numbers(source: str, expected: str) -> None:
    stripped = contract.strip_java_comments(source)
    assert stripped == expected
    assert stripped.count("\n") == source.count("\n")


def test_java_string_escapes_are_decoded_before_translation(tmp_path: Path) -> None:
    (tmp_path / "Steps.java").write_text(
        '@Given("a \\"quoted\\" tab\\there \\u00e9 \\101 \\\\\\\\") void s() {}\n', "utf-8"
    )
    (definition,), problems = contract.load_jvm_step_definitions(tmp_path)
    assert problems == []
    # the Java literal's \\\\ is the expression's \\, Cucumber's escaped backslash (#285)
    assert definition.expression == 'a "quoted" tab\there \u00e9 A \\\\'
    assert definition.regex.fullmatch('a "quoted" tab\there \u00e9 A \\')


# --- step sources ----------------------------------------------------------------------------


def test_unsupported_expressions_are_reported_with_their_source() -> None:
    defs, problems = contract.load_python_step_definitions(FIXTURES / "steps_unsupported")
    assert defs == []
    assert [(p.code, p.line) for p in problems] == [
        ("UNSUPPORTED_EXPRESSION", n) for n in (8, 12, 16)
    ]
    assert all(p.file.endswith("steps.py") for p in problems)


def test_an_unreadable_step_file_is_reported(tmp_path: Path) -> None:
    (tmp_path / "steps.py").write_text("def broken(:\n", encoding="utf-8")
    _defs, problems = contract.load_python_step_definitions(tmp_path)
    assert _codes(problems) == ["NO_STEP_DEFINITIONS", "STEP_FILE_UNREADABLE"]


def test_a_steps_folder_without_definitions_is_reported(tmp_path: Path) -> None:
    _defs, problems = contract.load_python_step_definitions(tmp_path)
    assert _codes(problems) == ["NO_STEP_DEFINITIONS"]


def test_parse_fields_translate_to_full_match_regexes() -> None:
    regex = contract.parse_format_to_regex('the class "{name:w}" holds {count:d} {{items}}')
    assert regex.fullmatch('the class "envelope_x" holds 3 {items}')
    assert not regex.fullmatch('the class "a b" holds 3 {items}')
    assert not regex.fullmatch('the class "x" holds three {items}')
    # The parse library behind parsers.parse ignores case; so does the check.
    assert regex.fullmatch('The Class "x" HOLDS 3 {items}')


# --- reader: Background steps ----------------------------------------------------------------

BACKGROUND_FEATURE = """\
Feature: Backgrounds

  Background:
    Given a feature background step

  @promise:PR-EVENTS-FIXTURE-001
  Scenario: First
    When it happens

  Rule: A rule with its own background

    Background:
      Given a rule background step

    @promise:PR-EVENTS-FIXTURE-002
    Scenario: Second
      Then it holds
"""


def test_background_steps_are_collected_into_every_scenario() -> None:
    scenarios, problems = contract.parse_feature_text(BACKGROUND_FEATURE, "background.feature")
    assert problems == []
    assert [[(s.keyword, s.text, s.line) for s in sc.steps] for sc in scenarios] == [
        [("Given", "a feature background step", 4), ("When", "it happens", 8)],
        [
            ("Given", "a feature background step", 4),
            ("Given", "a rule background step", 13),
            ("Then", "it holds", 17),
        ],
    ]


def test_examples_tags_reach_no_row_and_rows_are_named_as_cucumber_names_them() -> None:
    """#302: an Examples tag is refused and dropped. #304: each row carries what the JUnit XML
    names it by: Rule, outline and Examples names, ``#<block>.<row>``, then the pickle name
    when the row's values change the outline's name."""
    text = """\
Feature: Outline

  Rule: Some rule

  @promise:PR-EVENTS-FIXTURE-001
  Scenario Outline: Rows <value>
    Given the value "<value>"

    Examples:
      | value |
      | one   |

    @defect:197
    Examples: named
      | value |
      | two   |
      | three |

  @promise:PR-EVENTS-FIXTURE-002
  Scenario Outline: Not parameterised
    Given the value "<value>"

    Examples:
      | value |
      | four  |

  @promise:PR-EVENTS-FIXTURE-003
  Scenario: Plain
    Given a thing
"""
    scenarios, problems = contract.parse_feature_text(text, "outline.feature")
    assert [(p.code, p.line) for p in problems] == [("EXAMPLES_TAG", 13)]
    assert {t.name for s in scenarios for t in s.tags} == {
        f"promise:PR-EVENTS-FIXTURE-00{n}" for n in (1, 2, 3)
    }
    assert [(s.feature, contract.junit_testcase_name(s), s.row_line) for s in scenarios] == [
        ("Outline", "Some rule - Rows <value> - #1.1: Rows one", 11),
        ("Outline", "Some rule - Rows <value> - named - #2.1: Rows two", 16),
        ("Outline", "Some rule - Rows <value> - named - #2.2: Rows three", 17),
        ("Outline", "Some rule - Not parameterised - #1.1", 25),
        ("Outline", "Some rule - Plain", None),
    ]


# --- finding order ---------------------------------------------------------------------------


def test_findings_are_deduplicated_and_sorted_in_a_stable_order(tmp_path: Path) -> None:
    # Every broken feature fixture in one (badly laid out) tree: many files, lines and codes.
    problems = contract.check_tree(FIXTURE_FEATURES, {"python": FIXTURE_STEPS})
    assert len(problems) > len(EXPECTED_FEATURE_ERRORS)
    keys = [(p.file, p.line, p.code, p.severity, p.message) for p in problems]
    assert keys == sorted(keys)
    assert problems == contract.check_tree(FIXTURE_FEATURES, {"python": FIXTURE_STEPS})
    shuffled = list(problems) * 2
    random.Random(197).shuffle(shuffled)
    assert contract.sort_problems(shuffled) == problems


# --- the real tree and the CLI ---------------------------------------------------------------


def _non_gating_scenario_lines() -> set[tuple[str, int]]:
    """(file, step line) of every step of a @wip or @manual scenario in the real tree."""
    lines: set[tuple[str, int]] = set()
    for path in REAL_FEATURES.rglob("*.feature"):
        scenarios, _ = contract.parse_feature(path)
        for scenario in scenarios:
            if not contract.is_gating(scenario):
                lines |= {(str(path), step.line) for step in scenario.steps}
    return lines


REAL_RUNNERS = REAL_FEATURES / "jvm-runners.json"


def _real_runners() -> list:
    runners, problems = contract.load_jvm_runners(REAL_RUNNERS)
    assert problems == []
    return runners


def test_real_tree_is_clean_and_binds_through_python() -> None:
    problems = contract.check_tree(
        REAL_FEATURES, {"python": REAL_FEATURES}, jvm_runners=_real_runners()
    )
    assert problems == []
    defs, problems = contract.load_python_step_definitions(REAL_FEATURES)
    assert problems == []
    assert {d.binding for d in defs} == {"python"}
    assert any(p.parent.name == "envelope" for p in REAL_FEATURES.glob("*/README.md"))


def test_real_jvm_scenarios_bind_through_each_runners_java_steps() -> None:
    """#199, #270, #284: each runner's glue folder holds its step classes; without them the
    JVM-bound areas (upcast/, status/) fail."""
    runners = _real_runners()
    assert {r.project: r.areas for r in runners} == {
        ":java-binding": ("upcast",),
        ":event-log": ("status/append",),
        ":command-cli": ("status/transition",),
    }
    files = set()
    for runner in runners:
        defs, problems = contract.load_jvm_step_definitions(runner.steps)
        assert problems == []
        files |= {Path(d.source.split(":")[0]).name for d in defs}
    assert files == {"UpcastSteps.java", "StatusAppendSteps.java", "TransitionSteps.java"}
    python_only = contract.check_tree(REAL_FEATURES, {"python": REAL_FEATURES})
    without_jvm = [p for p in python_only if p.severity == "error"]
    assert without_jvm and {p.code for p in without_jvm} == {"BAD_BINDING_DECLARATION"}
    assert {Path(p.file).relative_to(REAL_FEATURES).parts[0] for p in without_jvm} == {
        "upcast",
        "status",
    }


# --- JVM runners (#284) ----------------------------------------------------------------------


def _runner_tree(tmp_path: Path, runners: list[dict], areas=("a", "b")) -> tuple[Path, Path]:
    """Two JVM-bound areas built from the jvm_bound fixture, a Gradle build that includes each
    runner's project (``:one`` lives in ``one/``) with a build file applying the scenarios plugin,
    the fixture Java steps in each project's glue folder, and a registry; returns (features,
    registry). A test breaks one piece of it to prove each #295 rule."""
    features = tmp_path / "features"
    for number, area in enumerate(areas, start=1):
        for source in (FIXTURE_AREAS / "jvm_bound" / "area").rglob("*"):
            if source.is_file():
                target = features / area / source.relative_to(FIXTURE_AREAS / "jvm_bound" / "area")
                target.parent.mkdir(parents=True, exist_ok=True)
                text = source.read_text().replace("AREA-001", f"AREA-00{number}")
                # a Feature name of its own, or one runner would report both areas' scenarios
                # under one JUnit XML name (DUPLICATE_JVM_PICKLE, #304)
                text = text.replace("Feature: An area behaviour", f"Feature: Area {area}")
                target.write_text(text)
    includes = []
    for runner in runners:
        project = str(runner.get("project", ""))
        includes.append(f'include("{project}")')
        # (a NUL cannot name a folder: the tree gets the cleaned path, the registry keeps it)
        glue = tmp_path / str(runner.get("testSources", "")).replace("\0", "") / "glue"
        glue.mkdir(parents=True, exist_ok=True)
        (glue / "Steps.java").write_text((FIXTURES / "steps_jvm" / "Steps.java").read_text())
        build = tmp_path / project.strip(":") / "build.gradle.kts"
        build.parent.mkdir(parents=True, exist_ok=True)
        build.write_text('plugins {\n    id("events.scenarios")\n}\n')
    (tmp_path / "settings.gradle.kts").write_text("\n".join(includes) + "\n")
    registry = tmp_path / "jvm-runners.json"
    registry.write_text(json.dumps({"runners": runners}))
    return features, registry


def _runner(project: str, areas: list[str], glue: str = "glue") -> dict:
    sources = f"{project.strip(':')}/src/test/java"
    return {"project": project, "testSources": sources, "glue": glue, "areas": areas}


def _check_runners(tmp_path: Path, runners: list[dict], breaks=None) -> list:
    features, registry = _runner_tree(tmp_path, runners)
    if breaks is not None:
        breaks(tmp_path)
    loaded, problems = contract.load_jvm_runners(registry, repo_root=tmp_path)
    return problems + contract.check_tree(features, {"python": FIXTURE_STEPS}, jvm_runners=loaded)


def test_a_runner_binds_the_areas_it_runs(tmp_path: Path) -> None:
    assert _check_runners(tmp_path, [_runner(":one", ["a", "b"])]) == []


def test_a_runner_with_nothing_to_run_is_refused(tmp_path: Path) -> None:
    """Its Cucumber task would select no scenario and fail the build."""
    problems = _check_runners(tmp_path, [_runner(":one", ["a", "b"]), _runner(":two", ["c"])])
    assert _codes(problems) == ["BAD_RUNNER"]
    assert ":two has no gating" in problems[0].message


def test_a_runners_steps_serve_only_its_areas(tmp_path: Path) -> None:
    """Area b is in no runner: its @jvm scenario would never run, and a's steps are not b's."""
    problems = _check_runners(tmp_path, [_runner(":one", ["a"])])
    assert _codes(problems) == ["JVM_SCENARIO_NOT_RUN"] + ["UNBOUND_STEP"] * 3
    assert {Path(p.file).relative_to(tmp_path / "features").parts[0] for p in problems} == {"b"}


@pytest.mark.parametrize(
    "runners,message",
    [
        ([_runner(":one", ["a"]), _runner(":two", ["a/x", "b"])], "overlaps"),
        ([_runner(":one", ["a", "b"], glue="missing")], "does not exist"),
        ([_runner("one", ["a", "b"])], "malformed"),
        ([_runner(":one", ["../a"])], "malformed"),
        ([{**_runner(":one", ["a", "b"]), "testSources": "one/src/test/java/\0"}], "malformed"),
    ],
)
def test_a_bad_runner_registry_is_refused(tmp_path: Path, runners, message: str) -> None:
    problems = _check_runners(tmp_path, runners)
    bad = [p for p in problems if p.code == "BAD_RUNNER"]
    assert bad and all(message in p.message for p in bad), problems


def _write(relative: str, text: str):
    def breaks(root: Path) -> None:
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(text)

    return breaks


def _remove(relative: str):
    return lambda root: (root / relative).unlink()


# #295: an entry the Gradle build would not run is refused, one broken build per rule.
BROKEN_BUILDS = {
    "not included": (_write("settings.gradle.kts", 'include(":other")\n'), "is not included"),
    "included in a comment only": (
        _write("settings.gradle.kts", '// include(":one")\n/* include(":one") */\n'),
        "is not included",
    ),
    "includeBuild is not include": (
        _write("settings.gradle.kts", 'includeBuild("one")\n'),
        "is not included",
    ),
    "projectDir moves the project away": (
        _write(
            "settings.gradle.kts",
            'include(":one")\nproject(":one").projectDir = file("elsewhere")\n',
        ),
        "is not under its directory",
    ),
    "projectDir not a file literal": (
        _write("settings.gradle.kts", 'include(":one")\nproject(":one").projectDir = rootDir\n'),
        "in a form this check cannot read",
    ),
    "no settings file": (_remove("settings.gradle.kts"), "cannot read the Gradle settings"),
    "no build file": (_remove("one/build.gradle.kts"), "found 0"),
    "two build files": (
        _write("one/build.gradle", "plugins { id 'events.scenarios' }\n"),
        "found 2",
    ),
    "plugin not applied": (
        _write("one/build.gradle.kts", 'plugins {\n    id("events.java-base")\n}\n'),
        'does not apply id("events.scenarios")',
    ),
    "plugin named in a comment only": (
        _write("one/build.gradle.kts", '// id("events.scenarios")\nplugins { `java-library` }\n'),
        'does not apply id("events.scenarios")',
    ),
    # #305: Kotlin block comments nest, so the include and the plugin below are commented out
    "include in a nested Kotlin comment": (
        _write("settings.gradle.kts", '/* outer /* inner */ include(":one") */\n'),
        "is not included",
    ),
    "plugin in a nested Kotlin comment": (
        _write("one/build.gradle.kts", 'plugins {\n    /* /* */ id("events.scenarios") */\n}\n'),
        'does not apply id("events.scenarios")',
    ),
    "plugin declared but not applied": (
        _write("one/build.gradle.kts", 'plugins {\n    id("events.scenarios") apply false\n}\n'),
        'does not apply id("events.scenarios")',
    ),
    "plugin declared with .apply(false)": (
        _write("one/build.gradle.kts", 'plugins {\n    id("events.scenarios").apply(false)\n}\n'),
        'does not apply id("events.scenarios")',
    ),
    "plugin declared with a version, apply false": (
        _write(
            "one/build.gradle.kts",
            'plugins {\n    id("events.scenarios") version "1" apply false\n}\n',
        ),
        'does not apply id("events.scenarios")',
    ),
    "projectDir set in an apply block": (
        _write(
            "settings.gradle.kts",
            'include(":one")\nproject(":one").apply {\n    projectDir = file("one")\n}\n',
        ),
        "uses projectDir in a form this check cannot read",
    ),
    "projectDir set through findProject": (
        _write(
            "settings.gradle.kts",
            'include(":one")\nfindProject(":one")!!.projectDir = file("one")\n',
        ),
        "uses projectDir in a form this check cannot read",
    ),
    "projectDir set for a project the check cannot tell": (
        _write(
            "settings.gradle.kts",
            'include(":one")\nrootProject.children.forEach { it.projectDir = file(it.name) }\n',
        ),
        "uses projectDir in a form this check cannot read",
    ),
}


@pytest.mark.parametrize("case", sorted(BROKEN_BUILDS))
def test_a_runner_the_gradle_build_would_not_run_is_refused(tmp_path: Path, case: str) -> None:
    breaks, message = BROKEN_BUILDS[case]
    problems = _check_runners(tmp_path, [_runner(":one", ["a", "b"])], breaks)
    bad = [p for p in problems if p.code == "BAD_RUNNER"]
    assert bad and any(message in p.message for p in bad), problems


def test_test_sources_outside_the_project_are_refused(tmp_path: Path) -> None:
    """#295: a testSources that points at another module's folder holding the same glue."""
    runner = _runner(":one", ["a", "b"]) | {"testSources": "two/src/test/java"}
    problems = _check_runners(tmp_path, [runner])
    assert _codes(problems) == ["BAD_RUNNER"]
    assert "is not under its directory" in problems[0].message


def test_test_sources_of_a_nested_project_are_refused(tmp_path: Path) -> None:
    """#305: ``one/c`` is the nested project ``:one:c``'s folder, not ``:one``'s, although it
    lies under ``one/``: ``:one``'s test classpath never holds ``:one:c``'s classes."""
    runner = _runner(":one", ["a", "b"]) | {"testSources": "one/c/src/test/java"}
    settings = _write("settings.gradle.kts", 'include(":one")\ninclude(":one:c")\n')
    problems = _check_runners(tmp_path, [runner], settings)
    assert _codes(problems) == ["BAD_RUNNER"]
    assert "belongs to the nested project :one:c" in problems[0].message


def test_test_sources_other_than_the_projects_src_test_java_are_refused(tmp_path: Path) -> None:
    """#305: the scenarios task runs the project's test source set, so testSources is
    ``<projectDir>/src/test/java``; the project folder itself is refused."""
    runner = _runner(":one", ["a", "b"]) | {"testSources": "one"}
    problems = _check_runners(tmp_path, [runner])
    assert _codes(problems) == ["BAD_RUNNER"]
    assert "is not its test source folder" in problems[0].message


def test_a_second_entry_for_one_project_is_refused(tmp_path: Path) -> None:
    """#305: the events.scenarios plugin reads one entry per project (singleOrNull)."""
    problems = _check_runners(tmp_path, [_runner(":one", ["a"]), _runner(":one", ["b"])])
    bad = [p for p in problems if p.code == "BAD_RUNNER"]
    assert len(bad) == 1 and ":one has a second runner entry" in bad[0].message


def test_an_unreadable_project_dir_of_a_project_no_runner_names_is_not_reported(
    tmp_path: Path,
) -> None:
    """#305: the registry fails only on the projects it names."""
    settings = _write(
        "settings.gradle.kts",
        'include(":one")\ninclude(":other")\nproject(":other").projectDir = rootDir\n'
        'project(":other").apply {\n    projectDir = file("x")\n}\n',
    )
    assert _check_runners(tmp_path, [_runner(":one", ["a", "b"])], settings) == []


def test_a_groovy_include_continued_onto_the_next_line_is_read(tmp_path: Path) -> None:
    """#305: a trailing comma continues a Groovy ``include``; Groovy comments do not nest."""
    settings = tmp_path / "settings.gradle"
    settings.write_text(
        "include ':one',\n        ':two'\n/* a /* b */ include ':three'\nproject(':two').projectDir"
        " = file('lib/two')\n"
    )
    projects, reasons = contract.gradle_projects(settings)
    assert reasons == []
    assert projects == {":one": Path("one"), ":two": Path("lib/two"), ":three": Path("three")}


@pytest.mark.parametrize(
    "settings",
    [
        'include(":one", ":other")\n',
        "include ':one'\n",
        'include("one")\nproject(":one").projectDir = file("one")\n',
        'rootProject.name = "x"\ninclude(":one") // the runner\n',
    ],
)
def test_the_gradle_settings_forms_in_use_are_read(tmp_path: Path, settings: str) -> None:
    assert (
        _check_runners(
            tmp_path, [_runner(":one", ["a", "b"])], _write("settings.gradle.kts", settings)
        )
        == []
    )


def test_the_real_registry_matches_the_real_build() -> None:
    projects, reasons = contract.gradle_projects(REPO_ROOT / "settings.gradle.kts")
    assert reasons == []
    assert {r.project: projects[r.project] for r in _real_runners()} == {
        ":java-binding": Path("java"),
        ":event-log": Path("service/event-log"),
        ":command-cli": Path("service/command-cli"),
    }


def test_a_runners_count_expands_outline_rows_and_ignores_examples_tags(tmp_path: Path) -> None:
    """The Gradle scenarios task asserts Cucumber ran exactly ``--jvm-count`` scenarios (#286).
    Cucumber runs one pickle per outline row. An Examples tag is refused (#302) and selects
    nothing here: a row is selected by its outline's tags alone."""
    features, registry = _runner_tree(tmp_path, [_runner(":one", ["a"])], areas=("a",))
    (features / "a" / "rows").mkdir()
    (features / "a" / "rows" / "rows.feature").write_text(
        "Feature: Rows\n\n"
        "  @jvm @promise:PR-EVENTS-AREA-009\n"
        "  Scenario Outline: Row <n>\n"
        "    Given a thing\n    When it happens\n    Then it holds\n\n"
        "    Examples:\n      | n |\n      | 1 |\n      | 2 |\n\n"
        "    @wip\n    Examples:\n      | n |\n      | 3 |\n\n"
        "  @promise:PR-EVENTS-AREA-010\n"
        "  Scenario Outline: Python row <n>\n"
        "    Given a thing\n    When it happens\n    Then it holds\n\n"
        "    @jvm\n    Examples:\n      | n |\n      | 4 |\n"
    )
    (runner,), problems = contract.load_jvm_runners(registry, repo_root=tmp_path)
    assert problems == []
    # the fixture area's own @jvm scenario, plus the three rows of the @jvm outline
    assert contract.jvm_scenario_count(features, runner) == 4


def test_the_cli_prints_each_runners_count(capsys: pytest.CaptureFixture[str]) -> None:
    """What each Gradle scenarios task asserts: one line, a positive integer, exit 0. The real
    counts are not pinned here: a pinned number is the shared counter --jvm-count replaces."""
    for project in (":java-binding", ":event-log", ":command-cli"):
        assert contract.main(["--jvm-count", project]) == 0
        assert int(capsys.readouterr().out.strip()) > 0
    assert contract.main(["--jvm-count", ":no-such-runner"]) == 1
    assert "no runner ':no-such-runner'" in capsys.readouterr().err


def test_two_scenarios_one_runner_would_report_under_one_name_are_refused(tmp_path: Path) -> None:
    """#304: the Gradle task compares the set of (Feature name, testcase name) pairs that ran, so
    two selected scenarios with one pair are refused, here two areas with one Feature name."""
    features, registry = _runner_tree(tmp_path, [_runner(":one", ["a", "b"])])
    feature = features / "b" / "behaviour" / "behaviour.feature"
    feature.write_text(feature.read_text().replace("Feature: Area b", "Feature: Area a"))
    loaded, problems = contract.load_jvm_runners(registry, repo_root=tmp_path)
    problems += contract.check_tree(features, {"python": FIXTURE_STEPS}, jvm_runners=loaded)
    assert _codes(problems) == ["DUPLICATE_JVM_PICKLE"]
    assert Path(problems[0].file) == feature
    out = tmp_path / "pickles.json"
    argv = ["--features", str(features), "--jvm-runners", str(registry)]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(contract, "load_jvm_runners", lambda path: (loaded, []))
        assert contract.main([*argv, "--jvm-pickles", ":one", "--output", str(out)]) == 1
    assert not out.exists()


def test_the_cli_writes_each_runners_expected_set(tmp_path: Path) -> None:
    """What each Gradle scenarioPickles task writes (#304): the selected scenarios, one per
    outline row, unique by (classname, name), as many as --jvm-count prints."""
    for project in (":java-binding", ":event-log", ":command-cli"):
        out = tmp_path / f"{project.strip(':')}.json"
        assert contract.main(["--jvm-pickles", project, "--output", str(out)]) == 0
        document = json.loads(out.read_text(encoding="utf-8"))
        pairs = [(p["classname"], p["name"]) for p in document["pickles"]]
        assert document["project"] == project and pairs and len(set(pairs)) == len(pairs)
        assert all(p["uri"].endswith(".feature") and p["line"] > 0 for p in document["pickles"])
        runner = next(r for r in _real_runners() if r.project == project)
        assert len(pairs) == contract.jvm_scenario_count(contract.DEFAULT_FEATURES, runner)
    assert contract.main(["--jvm-pickles", ":no-such-runner"]) == 1


def test_an_unreadable_runner_registry_is_refused(tmp_path: Path) -> None:
    (tmp_path / "jvm-runners.json").write_text("{")
    runners, problems = contract.load_jvm_runners(tmp_path / "jvm-runners.json")
    assert runners == [] and _codes(problems) == ["BAD_RUNNER"]


def test_the_cli_reads_the_jvm_steps_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    assert contract.main([]) == 0
    assert "scenario contract: ok" in capsys.readouterr().out
    explicit = ["--steps", f"python={REAL_FEATURES}", "--jvm-runners", str(REAL_RUNNERS)]
    assert contract.main(explicit) == 0
    capsys.readouterr()
    python_only = ["--steps", f"python={REAL_FEATURES}"]
    assert contract.main(python_only) == 1
    assert "BAD_BINDING_DECLARATION" in capsys.readouterr().out


def test_check_tree_defaults_are_the_clis(capsys: pytest.CaptureFixture[str]) -> None:
    """#288: with no step sources, check_tree reads what the CLI reads: python plus, for the
    real tree, the JVM runner registry."""
    assert contract.check_tree(REAL_FEATURES) == []
    runners, problems = contract.load_jvm_runners(REAL_RUNNERS)
    explicit = contract.check_tree(REAL_FEATURES, {"python": REAL_FEATURES}, jvm_runners=runners)
    assert contract.check_tree(REAL_FEATURES) == contract.sort_problems(problems + explicit)
    step_dirs, loaded, registry_problems = contract.default_bindings(REAL_FEATURES)
    assert step_dirs == {"python": [REAL_FEATURES]} and loaded == runners
    assert registry_problems == []


def test_a_fixture_tree_does_not_get_the_real_runners(capsys: pytest.CaptureFixture[str]) -> None:
    """#288: the real registry's areas are not in a fixture tree, so neither check_tree's
    defaults nor the CLI's --features load it (it would report every runner as idle)."""
    assert contract.default_bindings(FIXTURE_AREAS / "valid") == (
        {"python": [FIXTURE_AREAS / "valid"]},
        None,
        [],
    )
    tree = FIXTURE_AREAS / "step_from_another_area"
    assert contract.check_tree(tree) == contract.check_tree(tree, {"python": tree})
    assert contract.main(["--features", str(FIXTURE_AREAS / "manual_bound")]) == 1
    assert "BAD_RUNNER" not in capsys.readouterr().out


def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    clean = ["--features", str(FIXTURE_AREAS / "valid"), "--steps", f"python={FIXTURE_STEPS}"]
    assert contract.main(clean) == 0
    assert "scenario contract: ok" in capsys.readouterr().out
    broken = ["--features", str(FIXTURE_AREAS / "bad_layout"), "--steps", f"python={FIXTURE_STEPS}"]
    assert contract.main(broken) == 1
    out = capsys.readouterr().out
    assert "error BAD_LAYOUT" in out
    assert "scenario contract: 1 error(s), 0 info" in out


def test_the_contract_check_needs_only_the_standard_library() -> None:
    """No JDK and no third-party import: the check runs on a bare interpreter."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0
    }
    assert imported - {"__future__"} <= set(sys.stdlib_module_names)


def test_scenarios_raise_no_unknown_mark_warning() -> None:
    """Tags are consumed by tests/scenarios/conftest.py, so the run is clean under -W error."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(REAL_FEATURES),
            "-q",
            "--no-cov",
            "-p",
            "no:cacheprovider",
            "-W",
            "error::pytest.PytestUnknownMarkWarning",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr


# --- the runtime tag hook (tests/scenarios/conftest.py) --------------------------------------


def _scenario_conftest() -> ModuleType:
    path = REAL_FEATURES / "conftest.py"
    spec = importlib.util.spec_from_file_location("scenarios_root_conftest", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _marks_after(tags: list[str]) -> list[tuple[str, dict]]:
    hook = _scenario_conftest().pytest_bdd_apply_tag

    def scenario() -> None: ...

    for tag in tags:
        assert hook(tag, scenario) is True
    return [(m.name, dict(m.kwargs)) for m in getattr(scenario, "pytestmark", [])]


def test_manual_scenario_is_skipped_with_its_reason() -> None:
    marks = _marks_after(["promise:PR-EVENTS-FIXTURE-001", "manual", "manual-reason:needs-a-peer"])
    assert marks == [("skip", {"reason": "@manual: needs-a-peer"})]


def test_wip_scenario_is_a_non_strict_xfail_and_other_tags_add_no_mark() -> None:
    assert _marks_after(["wip", "wip-owner:someone", "jvm", "defect:1"]) == [
        ("xfail", {"reason": "@wip draft scenario", "strict": False})
    ]


_RUNTIME_STEPS = """
from pytest_bdd import given, scenarios

scenarios(".")


@given("a thing")
def a_thing() -> None: ...
"""

_RUNTIME_FEATURE = """Feature: Runtime tags

  @manual @manual-reason:needs-a-peer
  Scenario: Manual
    Given a thing

  @manual-reason:stray
  Scenario: Stray reason
    Given a thing

  @manual
  Scenario: Manual without a reason
    Given a thing

  @jvm-only
  Scenario: Bound by the JVM alone
    Given a step no python definition binds

  Rule: A rule-level manual tag
    @manual @manual-reason:rule-level
    Scenario: Under the rule
      Given a thing
"""


def test_the_tag_hook_skips_manual_scenarios_in_a_real_pytest_bdd_run(tmp_path: Path) -> None:
    """Only @manual with its reason skips; a stray reason, or @manual alone, still runs."""
    (tmp_path / "conftest.py").write_text((REAL_FEATURES / "conftest.py").read_text())
    (tmp_path / "test_runtime.py").write_text(_RUNTIME_STEPS)
    (tmp_path / "runtime.feature").write_text(_RUNTIME_FEATURE)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--no-cov", "-rA", "-q", "."],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    out = result.stdout
    assert result.returncode == 0, out + result.stderr
    assert "@manual: needs-a-peer" in out
    assert "@manual: rule-level" in out
    assert "@jvm-only: bound by Cucumber-JVM" in out
    assert "2 passed, 3 skipped" in out, out
    assert "@manual: stray" not in out
