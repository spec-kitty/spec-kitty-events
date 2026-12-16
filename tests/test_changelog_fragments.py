"""Changelog fragments (issue #175, ADR 0005).

A pull request records its changelog entry as ``docs/changelog/unreleased/<issue>-<slug>.md``
instead of editing ``CHANGELOG.md``, so parallel pull requests stop colliding on
the top of ``## [Unreleased]``. ``scripts/changelog.py collect`` folds the
fragments into ``CHANGELOG.md`` at release time, in the shape the file already
has, and deletes them. These tests pin the fragment format, the rendering, the
lint guard against hand edits of ``[Unreleased]``, and the release-time check.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import changelog as cl  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parent.parent

_BASE_CHANGELOG = """\
# Changelog

All notable changes.

## [Unreleased]

No package change yet.

### Added

- An existing added entry.

### Fixed

- An existing fix.

## [1.0.0] - 2026-10-01

The first release.

### Added

- Everything.
"""


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def _write_fragment(root: Path, name: str, section: str, body: str) -> Path:
    path = root / "docs/changelog/unreleased" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nsection: {section}\n---\n\n{body}", encoding="utf-8")
    return path


def _repo(tmp_path: Path, changelog: str = _BASE_CHANGELOG) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    (root / "docs/changelog/unreleased").mkdir(parents=True)
    (root / "docs/changelog/unreleased" / "README.md").write_text(
        "How to write a fragment.\n", encoding="utf-8"
    )
    return root


def _commit_base(root: Path) -> None:
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "branch", "-M", "main")


# --- fragment format -----------------------------------------------------------------


def test_a_well_formed_fragment_parses(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    path = _write_fragment(root, "175-fragments.md", "Added", "- A new thing (#175).\n")
    fragment = cl.parse_fragment(path)
    assert fragment.section == "Added"
    assert fragment.body == "- A new thing (#175)."
    assert fragment.issue == 175


def test_the_readme_is_not_a_fragment(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-fragments.md", "Added", "- A new thing.\n")
    assert [f.path.name for f in cl.load_fragments(root)] == ["175-fragments.md"]
    assert cl.check(root) == []


@pytest.mark.parametrize(
    "name",
    ["fragments.md", "175_fragments.md", "175-Fragments.md", "175-.md", "175-x.txt", "pr-175-x.md"],
)
def test_a_badly_named_fragment_is_refused(tmp_path: Path, name: str) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, name, "Added", "- A new thing.\n")
    errors = cl.check(root)
    assert len(errors) == 1
    assert name in errors[0]


def test_an_unknown_section_is_refused(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-x.md", "Improved", "- A thing.\n")
    (error,) = cl.check(root)
    assert "Improved" in error and "Added" in error


def test_missing_frontmatter_is_refused(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "docs/changelog/unreleased" / "175-x.md").write_text("- A thing.\n", encoding="utf-8")
    (error,) = cl.check(root)
    assert "frontmatter" in error


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("", "empty"),
        ("\n\n", "empty"),
        ("Prose without a bullet.\n", "bullet"),
        ("- A bullet.\n\n### Added\n\n- Another.\n", "headings"),
    ],
)
def test_a_body_must_be_bullets_without_headings(tmp_path: Path, body: str, message: str) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-x.md", "Added", body)
    (error,) = cl.check(root)
    assert message in error


def test_nested_bullets_and_continuation_lines_are_kept(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    body = "- Top level\n  continued here.\n  - A nested point.\n- A second entry.\n"
    path = _write_fragment(root, "175-x.md", "Changed", body)
    assert cl.check(root) == []
    assert cl.parse_fragment(path).body == body.rstrip("\n")


def test_fragments_sort_by_issue_number_then_name(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    for name in ["200-b.md", "31-z.md", "200-a.md"]:
        _write_fragment(root, name, "Added", "- x\n")
    assert [f.path.name for f in cl.load_fragments(root)] == ["31-z.md", "200-a.md", "200-b.md"]


# --- collect -------------------------------------------------------------------------


def test_collect_appends_to_existing_subsections_and_adds_new_ones_in_order(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "180-fix.md", "Fixed", "- Fixed it (#180).\n")
    _write_fragment(root, "175-add.md", "Added", "- Added it (#175).\n")
    _write_fragment(root, "176-break.md", "Breaking", "- Broke it (#176).\n")
    _write_fragment(root, "177-change.md", "Changed", "- Changed it (#177).\n")

    text = cl.render((root / "CHANGELOG.md").read_text(encoding="utf-8"), cl.load_fragments(root))

    expected_unreleased = """\
## [Unreleased]

No package change yet.

### Breaking

- Broke it (#176).

### Added

- An existing added entry.
- Added it (#175).

### Changed

- Changed it (#177).

### Fixed

- An existing fix.
- Fixed it (#180).

## [1.0.0] - 2026-10-01
"""
    assert expected_unreleased in text
    assert text.startswith("# Changelog\n\nAll notable changes.\n\n## [Unreleased]\n")
    assert text.endswith("### Added\n\n- Everything.\n")


def test_collect_with_a_version_cuts_a_release_section(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-add.md", "Added", "- Added it (#175).\n")

    text = cl.render(
        (root / "CHANGELOG.md").read_text(encoding="utf-8"),
        cl.load_fragments(root),
        version="1.1.0",
        date="2026-11-02",
    )

    assert "## [Unreleased]\n\n## [1.1.0] - 2026-11-02\n\nNo package change yet.\n" in text
    assert "- An existing added entry.\n- Added it (#175).\n" in text
    assert text.index("## [1.1.0] - 2026-11-02") < text.index("## [1.0.0] - 2026-10-01")


def test_collect_keeps_unknown_existing_subsections_after_the_known_ones(tmp_path: Path) -> None:
    changelog = _BASE_CHANGELOG.replace(
        "### Fixed\n\n- An existing fix.\n",
        "### Fixed\n\n- An existing fix.\n\n### Notes\n\n- Kept as written.\n",
    )
    root = _repo(tmp_path, changelog)
    _write_fragment(root, "175-sec.md", "Security", "- Hardened (#175).\n")

    text = cl.render(changelog, cl.load_fragments(root))

    unreleased = text.split("## [1.0.0]")[0]
    assert unreleased.index("### Fixed") < unreleased.index("### Security")
    assert unreleased.index("### Security") < unreleased.index("### Notes")
    assert "### Notes\n\n- Kept as written.\n" in unreleased


def test_collect_into_an_empty_unreleased_section(tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-10-01\n\n- x\n"
    root = _repo(tmp_path, changelog)
    _write_fragment(root, "175-add.md", "Added", "- Added it.\n")
    text = cl.render(changelog, cl.load_fragments(root))
    assert text == (
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Added it.\n\n"
        "## [1.0.0] - 2026-10-01\n\n- x\n"
    )


def test_collect_without_fragments_and_without_a_version_is_a_no_op() -> None:
    assert cl.render(_BASE_CHANGELOG, []) == _BASE_CHANGELOG


def test_collect_refuses_a_version_that_already_has_a_section(tmp_path: Path) -> None:
    with pytest.raises(cl.ChangelogError, match=r"1\.0\.0"):
        cl.render(_BASE_CHANGELOG, [], version="1.0.0", date="2026-11-02")


def test_collect_refuses_a_changelog_without_an_unreleased_section(tmp_path: Path) -> None:
    with pytest.raises(cl.ChangelogError, match="Unreleased"):
        cl.render("# Changelog\n\n## [1.0.0] - 2026-10-01\n", [])


def test_the_collect_command_writes_the_changelog_and_deletes_the_fragments(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    fragment = _write_fragment(root, "175-add.md", "Added", "- Added it (#175).\n")

    assert (
        cl.main(["--root", str(root), "collect", "--version", "1.1.0", "--date", "2026-11-02"]) == 0
    )

    assert not fragment.exists()
    assert (root / "docs/changelog/unreleased" / "README.md").exists()
    assert "## [1.1.0] - 2026-11-02" in (root / "CHANGELOG.md").read_text(encoding="utf-8")


def test_the_preview_command_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    fragment = _write_fragment(root, "175-add.md", "Added", "- Added it (#175).\n")

    assert cl.main(["--root", str(root), "preview"]) == 0

    assert fragment.exists()
    assert (root / "CHANGELOG.md").read_text(encoding="utf-8") == _BASE_CHANGELOG
    out = capsys.readouterr().out
    assert out.startswith("## [Unreleased]\n")
    assert "- Added it (#175)." in out
    assert "## [1.0.0]" not in out


def test_a_version_needs_a_date(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    with pytest.raises(SystemExit):
        cl.main(["--root", str(root), "collect", "--version", "1.1.0"])


# --- guard: no hand edits of [Unreleased] --------------------------------------------


def test_guard_passes_a_pull_request_that_only_adds_a_fragment(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    _write_fragment(root, "175-add.md", "Added", "- Added it.\n")
    assert cl.guard(root, "main") == []


def test_guard_refuses_a_hand_edit_of_unreleased(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "- An existing fix.\n", "- An existing fix.\n- A hand-added fix.\n"
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert "docs/changelog/unreleased/" in error


def test_guard_allows_a_collect_that_consumes_fragments(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-add.md", "Added", "- Added it.\n")
    _commit_base(root)
    assert cl.main(["--root", str(root), "collect"]) == 0
    assert cl.guard(root, "main") == []


def test_guard_allows_a_release_cut_with_no_fragments(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    assert (
        cl.main(["--root", str(root), "collect", "--version", "1.1.0", "--date", "2026-11-02"]) == 0
    )
    assert cl.guard(root, "main") == []


def test_guard_refuses_a_hand_edit_hidden_behind_a_release_cut(tmp_path: Path) -> None:
    # A new version heading in the tail must not excuse hand edits to [Unreleased]'s own
    # subsections: those stay in the section body, so the release-cut allowance only holds
    # when the body has been emptied (as a real collect leaves it).
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8")
        .replace("- An existing fix.\n", "- An existing fix.\n- Snuck in by hand.\n")
        .replace(
            "## [1.0.0] - 2026-10-01",
            "## [2.0.0] - 2026-11-02\n\nFake cut.\n\n## [1.0.0] - 2026-10-01",
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert "docs/changelog/unreleased/" in error


def test_guard_fails_closed_when_the_changelog_is_absent_at_the_merge_base(tmp_path: Path) -> None:
    # The changelog did not exist at the branch point: a hand-edited [Unreleased] must still
    # be refused, not waved through because the base text could not be read.
    root = tmp_path / "repo"
    root.mkdir()
    (root / "docs/changelog/unreleased").mkdir(parents=True)
    (root / "docs/changelog/unreleased" / "README.md").write_text("readme\n", encoding="utf-8")
    _commit_base(root)
    (root / "CHANGELOG.md").write_text(_BASE_CHANGELOG, encoding="utf-8")
    (error,) = cl.guard(root, "main")
    assert "docs/changelog/unreleased/" in error


def test_guard_allows_edits_to_released_sections(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "The first release.", "The first release, fixed."
        ),
        encoding="utf-8",
    )
    assert cl.guard(root, "main") == []


def test_guard_cli_resolves_main_and_fails_closed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace("- An existing fix.", "- An edited fix."),
        encoding="utf-8",
    )
    assert cl.main(["--root", str(root), "guard"]) == 1


# --- release check -------------------------------------------------------------------


def test_release_check_passes_a_collected_release(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert cl.release_check(root, "1.0.0") == []


def test_release_check_refuses_pending_fragments(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-add.md", "Added", "- Added it.\n")
    (error,) = cl.release_check(root, "1.0.0")
    assert "175-add.md" in error and "collect" in error


def test_release_check_refuses_a_version_without_a_section(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (error,) = cl.release_check(root, "1.1.0")
    assert "## [1.1.0]" in error


# --- the real repository -------------------------------------------------------------


def test_the_repository_fragments_are_well_formed() -> None:
    assert cl.check(_REPO_ROOT) == []


def test_the_repository_changelog_renders() -> None:
    text = (_REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    rendered = cl.render(text, cl.load_fragments(_REPO_ROOT))
    assert rendered.startswith(text.split("## [Unreleased]")[0])
    assert "## [Unreleased]" in rendered


# --- the release workflow ------------------------------------------------------------

_PACKAGE_RELEASE = _REPO_ROOT / ".github" / "workflows" / "publish-release.yml"
_SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
_PIN_LINE = re.compile(r"uses: [^@\s]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")


def _release_build_steps() -> list[dict[str, object]]:
    workflow = yaml.safe_load(_PACKAGE_RELEASE.read_text(encoding="utf-8"))
    steps: list[dict[str, object]] = workflow["jobs"]["build"]["steps"]
    return steps


def test_publish_release_runs_the_release_check_before_it_builds() -> None:
    steps = _release_build_steps()
    runs = [str(step.get("run", "")) for step in steps]
    check = next(i for i, run in enumerate(runs) if "scripts/changelog.py release-check" in run)
    build = next(i for i, run in enumerate(runs) if "python -m build" in run)
    assert check < build
    # Unconditional: a workflow_dispatch publish is checked against pyproject's version.
    assert "if" not in steps[check]
    assert '"${GITHUB_REF_NAME#v}"' in runs[check] and "pyproject.toml" in runs[check]


def test_publish_release_pins_every_action_by_commit_sha() -> None:
    # Charter, Quality Gates: a workflow changed after the 2026-10-29 amendment pins every action.
    text = _PACKAGE_RELEASE.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    uses = [
        step["uses"]
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        if "uses" in step
    ]
    assert uses
    assert all(_SHA_PIN.match(u) for u in uses), uses
    pin_lines = [line.strip() for line in text.splitlines() if re.search(r"uses: [^.]", line)]
    assert all(_PIN_LINE.search(line) for line in pin_lines), pin_lines


def test_publish_release_creates_a_github_release_and_never_publishes_to_pypi() -> None:
    # Operator decision 2026-12-16 (#339): the package line ships as GitHub releases only.
    workflow = yaml.safe_load(_PACKAGE_RELEASE.read_text(encoding="utf-8"))
    publish = workflow["jobs"]["publish"]
    assert "startsWith(github.ref, 'refs/tags/v')" in publish["if"]
    assert "github.event_name == 'push'" in publish["if"]
    runs = " ".join(str(step.get("run", "")) for step in publish["steps"])
    assert "gh release create" in runs and "--verify-tag" in runs
    uses = [
        str(step.get("uses", ""))
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
    ]
    assert not any("pypi" in u for u in uses), uses
    assert "environment" not in publish


# --- pre-PR squad findings: guard against the merge-base, not main's tip ------------


def _branch(root: Path, name: str = "feature") -> None:
    _git(root, "checkout", "-q", "-b", name)


def _commit_all(root: Path, message: str) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)


def test_guard_passes_a_stale_branch_after_main_cut_a_release(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "1-a.md", "Added", "- From main.\n")
    _commit_base(root)
    _branch(root)
    _write_fragment(root, "2-b.md", "Fixed", "- From the branch.\n")
    _commit_all(root, "branch fragment")
    _git(root, "checkout", "-q", "main")
    assert (
        cl.main(["--root", str(root), "collect", "--version", "1.1.0", "--date", "2026-11-02"]) == 0
    )
    _commit_all(root, "release 1.1.0")
    _git(root, "checkout", "-q", "feature")

    assert cl.guard(root, "main") == []


def test_guard_refuses_a_hand_edit_on_a_branch_behind_a_new_fragment(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    _branch(root)
    _git(root, "checkout", "-q", "main")
    _write_fragment(root, "200-b.md", "Added", "- Landed on main meanwhile.\n")
    _commit_all(root, "main gains a fragment")
    _git(root, "checkout", "-q", "feature")
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "- An existing fix.\n", "- An existing fix.\n- HAND EDIT\n"
        ),
        encoding="utf-8",
    )

    (error,) = cl.guard(root, "main")
    assert "by hand" in error


def test_guard_allows_an_edit_of_the_opening_paragraph(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "No package change yet.", "The version moves to 1.0.1."
        ),
        encoding="utf-8",
    )
    assert cl.guard(root, "main") == []


def test_guard_refuses_a_bogus_version_heading_that_is_not_a_release_cut(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "- An existing fix.\n", "- An existing fix.\n- HAND\n"
        )
        + "\n## [9.9.9] - 2026-11-02\n",
        encoding="utf-8",
    )
    assert len(cl.guard(root, "main")) == 1


def test_guard_refuses_a_hand_edit_that_deletes_a_fragment_without_collecting_it(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    fragment = _write_fragment(root, "175-add.md", "Added", "- Added it.\n")
    _commit_base(root)
    fragment.unlink()
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(
            "- An existing fix.\n", "- An existing fix.\n- HAND\n"
        ),
        encoding="utf-8",
    )
    assert len(cl.guard(root, "main")) == 1


def test_guard_fails_closed_without_a_merge_base(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    _git(root, "checkout", "-q", "--orphan", "unrelated")
    _commit_all(root, "unrelated root")
    (error,) = cl.guard(root, "main")
    assert "merge-base" in error


def test_guard_without_a_base_warns_locally_and_fails_in_ci(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    monkeypatch.delenv("CI", raising=False)
    assert cl.guard(root, None) == []
    assert "skipped" in capsys.readouterr().err
    monkeypatch.setenv("CI", "true")
    (error,) = cl.guard(root, None)
    assert "origin/main" in error


def test_guard_cli_reports_a_missing_changelog_as_an_error_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    (root / "CHANGELOG.md").unlink()
    assert cl.main(["--root", str(root), "guard"]) == 1
    assert capsys.readouterr().err.startswith("error: ")


# --- pre-PR squad findings: parsing, rendering and the CLI ---------------------------


def test_a_duplicate_unreleased_subsection_is_refused_rather_than_merged_lossily() -> None:
    changelog = _BASE_CHANGELOG.replace("### Fixed\n", "### Added\n\n- Again.\n\n### Fixed\n")
    fragment = cl.Fragment(path=Path("1-a.md"), issue=1, section="Added", body="- new")
    with pytest.raises(cl.ChangelogError, match="Added"):
        cl.render(changelog, [fragment])


@pytest.mark.parametrize("name", [".175-hidden.md", "sub"])
def test_hidden_files_and_directories_are_reported(tmp_path: Path, name: str) -> None:
    root = _repo(tmp_path)
    target = root / "docs/changelog/unreleased" / name
    if name == "sub":
        target.mkdir()
    else:
        target.write_text("---\nsection: Added\n---\n\n- x\n", encoding="utf-8")
    (error,) = cl.check(root)
    assert name in error
    assert cl.release_check(root, "1.0.0") != []


def test_a_gitkeep_is_not_a_fragment(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "docs/changelog/unreleased" / ".gitkeep").write_text("", encoding="utf-8")
    assert cl.check(root) == []


def test_a_bom_and_crlf_fragment_parses(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    path = root / "docs/changelog/unreleased" / "175-x.md"
    path.write_bytes("﻿---\r\nsection: Fixed\r\n---\r\n\r\n- Fixed (#175).\r\n".encode())
    assert cl.parse_fragment(path).body == "- Fixed (#175)."


def test_a_hash_line_inside_a_code_fence_is_not_a_heading(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "175-x.md", "Added", "- Run it:\n\n```sh\n# a comment\nmake lint\n```\n")
    assert cl.check(root) == []


def test_a_level_two_line_inside_a_fence_does_not_end_unreleased() -> None:
    changelog = _BASE_CHANGELOG.replace(
        "- An existing fix.\n", "- An existing fix.\n\n```md\n## not a heading\n```\n"
    )
    fragment = cl.Fragment(path=Path("1-a.md"), issue=1, section="Fixed", body="- new fix")
    text = cl.render(changelog, [fragment])
    assert "```md\n## not a heading\n```\n- new fix\n" in text


@pytest.mark.parametrize(
    "argv",
    [
        ["collect", "--version", "1.1.0", "--date", "2026-99-99"],
        ["collect", "--version", "v1.1.0", "--date", "2026-11-02"],
        ["collect", "--date", "2026-11-02"],
    ],
)
def test_the_cli_refuses_bad_release_arguments(tmp_path: Path, argv: list[str]) -> None:
    root = _repo(tmp_path)
    with pytest.raises(SystemExit):
        cl.main(["--root", str(root), *argv])
    assert (root / "CHANGELOG.md").read_text(encoding="utf-8") == _BASE_CHANGELOG


def test_an_empty_release_cut_is_refused_unless_allowed(tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-10-01\n\n- x\n"
    with pytest.raises(cl.ChangelogError, match="empty"):
        cl.render(changelog, [], version="1.1.0", date="2026-11-02")
    text = cl.render(changelog, [], version="1.1.0", date="2026-11-02", allow_empty=True)
    assert "## [Unreleased]\n\n## [1.1.0] - 2026-11-02\n\n## [1.0.0]" in text


def test_collect_with_a_malformed_fragment_writes_nothing(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    good = _write_fragment(root, "175-good.md", "Added", "- Good.\n")
    _write_fragment(root, "176-bad.md", "Improved", "- Bad.\n")
    assert cl.main(["--root", str(root), "collect"]) == 1
    assert good.exists()
    assert (root / "CHANGELOG.md").read_text(encoding="utf-8") == _BASE_CHANGELOG


def test_collect_keeps_every_original_line_and_adds_each_fragment_once() -> None:
    text = (_REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    fragments = [
        cl.Fragment(path=Path(f"{i}-p.md"), issue=i, section=s, body=f"- probe {s} ({i})")
        for i, s in enumerate(cl.SECTIONS, start=1)
    ]
    rendered = cl.render(text, fragments)
    original = [line for line in text.splitlines() if line.strip()]
    remaining = iter(line for line in rendered.splitlines() if line.strip())
    assert all(any(line == r for r in remaining) for line in original)  # an ordered subsequence
    for fragment in fragments:
        assert rendered.count(fragment.body) == 1


# --- operator ruling 1: the fragment folder is excluded from the docs site natively ----

_DOCS_SITE = _REPO_ROOT / ".github" / "workflows" / "docs-site.yml"


def test_the_docs_job_has_no_fragment_removal_step() -> None:
    # Toolkit 0.6.0 excludes docs/changelog/unreleased/ natively (#181, doc-kitty ADR-0070), so
    # the docs job no longer removes the folder from its disposable checkout; the 0.5.0-era
    # `rm -rf` stopgap must not reappear in any step.
    assert "rm -rf docs/changelog/unreleased" not in _DOCS_SITE.read_text(encoding="utf-8")


def test_a_fragment_only_change_does_not_trigger_the_docs_build() -> None:
    # The pull_request trigger has no path filter (the `docs-build` required check must always
    # report, ADR 0005 D3); tests/test_ci_gate_workflows.py runs the in-job diff on a fragment-only
    # change. The push trigger keeps its filter, which must leave fragments out.
    paths = yaml.load(_DOCS_SITE.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["on"]["push"][
        "paths"
    ]
    assert paths.index("!docs/changelog/unreleased/**") > paths.index("docs/**")
    assert paths.index("!docs/changelog/unreleased-service/**") > paths.index("docs/**")


def test_the_local_doc_kitty_gates_leave_the_fragment_folder_out() -> None:
    # Toolkit 0.6.0 carries folder exclusion natively (#181, doc-kitty ADR-0070): the build
    # excludes the fragment folder in astro config, and both local gates skip it via --exclude.
    # Both lines' fragment folders (#196, ADR 0004 amendment of 2026-11-29).
    config = (_REPO_ROOT / "site" / "astro.config.mjs").read_text(encoding="utf-8")
    assert "exclude: ['changelog/unreleased', 'changelog/unreleased-service']" in config
    validate = json.loads((_REPO_ROOT / "site" / "package.json").read_text(encoding="utf-8"))[
        "scripts"
    ]["validate"]
    for tool in ("dockitty-validate-frontmatter", "dockitty-check-links"):
        segment = next(part for part in validate.split("&&") if tool in part).split()
        for folder in ("../docs/changelog/unreleased", "../docs/changelog/unreleased-service"):
            assert folder in segment and segment[segment.index(folder) - 1] == "--exclude"


def test_the_fragment_readme_is_not_a_docs_page() -> None:
    readme = (_REPO_ROOT / "docs" / "changelog" / "unreleased" / "README.md").read_text(
        encoding="utf-8"
    )
    assert not readme.startswith("---"), "the folder holds entries, not pages: no doc frontmatter"


# --- operator ruling 2026-11-01 (#186): a Compatibility section ------------------------


def test_a_compatibility_fragment_is_accepted(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    path = _write_fragment(root, "186-compat.md", "Compatibility", "- Consumers keep working.\n")
    assert cl.check(root) == []
    assert cl.parse_fragment(path).section == "Compatibility"


def test_compatibility_is_written_last_among_the_known_sections(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_fragment(root, "186-compat.md", "Compatibility", "- Consumers keep working.\n")
    _write_fragment(root, "187-sec.md", "Security", "- Hardened.\n")
    text = cl.render(_BASE_CHANGELOG, cl.load_fragments(root))
    unreleased = text.split("## [1.0.0]")[0]
    assert unreleased.index("### Fixed") < unreleased.index("### Security")
    assert unreleased.index("### Security") < unreleased.index("### Compatibility")
    assert unreleased.rstrip().endswith("### Compatibility\n\n- Consumers keep working.")


# --- two release lines, two fragment folders (#196, ADR 0004 amendment of 2026-11-29) ---

_SERVICE_CHANGELOG = """\
# Service changelog

## [Unreleased]

## [service-v0.1.0-rc.1] - 2026-10-31

Built against package `1.0.0`.

### Added

- The first service release.
"""


def _service_repo(tmp_path: Path, changelog: str = _BASE_CHANGELOG) -> Path:
    root = _repo(tmp_path, changelog)
    (root / "service").mkdir()
    (root / "service" / "CHANGELOG.md").write_text(_SERVICE_CHANGELOG, encoding="utf-8")
    (root / "docs/changelog/unreleased-service").mkdir(parents=True)
    (root / "docs/changelog/unreleased-service" / "README.md").write_text(
        "Service fragments.\n", encoding="utf-8"
    )
    return root


def _write_service_fragment(root: Path, name: str, section: str, body: str) -> Path:
    path = root / "docs/changelog/unreleased-service" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nsection: {section}\n---\n\n{body}", encoding="utf-8")
    return path


def _read(root: Path, name: str) -> str:
    return (root / name).read_text(encoding="utf-8")


def test_check_covers_the_service_folder(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _write_service_fragment(root, "196-bad.md", "Improved", "- x\n")
    (error,) = cl.check(root)
    assert error.startswith("docs/changelog/unreleased-service/196-bad.md:")


def test_a_package_release_collects_only_the_package_fragments(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _write_fragment(root, "175-pkg.md", "Added", "- A package change.\n")
    service = _write_service_fragment(root, "196-svc.md", "Added", "- A service change.\n")
    argv = ["--root", str(root), "collect", "--version", "1.1.0", "--date", "2026-11-02"]
    assert cl.main(argv) == 0
    text = _read(root, "CHANGELOG.md")
    assert "- A package change." in text and "A service change" not in text
    assert service.exists()
    assert _read(root, "service/CHANGELOG.md") == _SERVICE_CHANGELOG


def test_a_service_release_collects_only_the_service_fragments(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    package = _write_fragment(root, "175-pkg.md", "Added", "- A package change.\n")
    service = _write_service_fragment(root, "196-svc.md", "Fixed", "- A service fix.\n")
    argv = ["--root", str(root), "collect", "--service-version", "service-v0.1.0-rc.2"]
    assert cl.main([*argv, "--date", "2026-11-02"]) == 0
    text = _read(root, "service/CHANGELOG.md")
    assert (
        "## [Unreleased]\n\n## [service-v0.1.0-rc.2] - 2026-11-02\n\n### Fixed\n\n"
        "- A service fix.\n\n## [service-v0.1.0-rc.1]"
    ) in text
    assert not service.exists() and package.exists()
    assert _read(root, "CHANGELOG.md") == _BASE_CHANGELOG
    assert cl.release_check(root, "service-v0.1.0-rc.2", cl.SERVICE) == []
    # The pending package fragment does not block the service line, nor the reverse.
    assert len(cl.release_check(root, "1.0.0")) == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["collect", "--service-version", "0.1.0-rc.2", "--date", "2026-11-02"],
        ["collect", "--service-version", "service-0.1.0", "--date", "2026-11-02"],
        ["collect", "--service-version", "service-v0.1.0_rc.2", "--date", "2026-11-02"],
        ["collect", "--service-version", "service-v0.1.0-rc.2"],
        [
            "collect",
            "--version",
            "1.1.0",
            "--service-version",
            "service-v0.1.0",
            "--date",
            "2026-11-02",
        ],
        ["release-check"],
        ["release-check", "--version", "1.1.0", "--service-version", "service-v0.1.0"],
    ],
)
def test_the_cli_refuses_bad_service_release_arguments(tmp_path: Path, argv: list[str]) -> None:
    root = _service_repo(tmp_path)
    with pytest.raises(SystemExit):
        cl.main(["--root", str(root), *argv])
    assert _read(root, "service/CHANGELOG.md") == _SERVICE_CHANGELOG


def test_the_service_version_format_is_the_release_workflows(tmp_path: Path) -> None:
    # scripts/changelog.py and service-release.yml must accept the same tags.
    workflow = (_REPO_ROOT / ".github" / "workflows" / "service-release.yml").read_text(
        encoding="utf-8"
    )
    assert f"grep -Eq '{cl._SERVICE_VERSION_RE.pattern}'" in workflow


def test_the_release_check_refuses_a_pending_service_fragment(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _write_service_fragment(root, "196-svc.md", "Added", "- x\n")
    pending, missing = cl.release_check(root, "service-v0.1.0-rc.2", cl.SERVICE)
    assert "196-svc.md" in pending and "--service-version service-v0.1.0-rc.2" in pending
    assert "service/CHANGELOG.md" in missing
    assert cl.release_check(root, "1.0.0") == []


def test_preview_prints_the_service_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _service_repo(tmp_path)
    _write_fragment(root, "175-pkg.md", "Added", "- A package change.\n")
    _write_service_fragment(root, "196-svc.md", "Added", "- A service change.\n")
    assert cl.main(["--root", str(root), "preview", "--line", "service"]) == 0
    out = capsys.readouterr().out
    assert "- A service change." in out and "package change" not in out
    assert _read(root, "service/CHANGELOG.md") == _SERVICE_CHANGELOG


def test_guard_refuses_a_hand_edit_of_the_service_unreleased(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    path = root / "service" / "CHANGELOG.md"
    path.write_text(
        _SERVICE_CHANGELOG.replace(
            "## [Unreleased]\n", "## [Unreleased]\n\n### Fixed\n\n- A hand-added fix.\n"
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert error.startswith("service/CHANGELOG.md:")
    assert "docs/changelog/unreleased-service/" in error


def test_guard_allows_a_service_collect(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _write_service_fragment(root, "196-svc.md", "Added", "- A service change.\n")
    _commit_base(root)
    assert (
        cl.main(
            [
                "--root",
                str(root),
                "collect",
                "--service-version",
                "service-v0.2.0",
                "--date",
                "2026-11-02",
            ]
        )
        == 0
    )
    assert cl.guard(root, "main") == []


def test_guard_judges_each_line_by_its_own_fragments(tmp_path: Path) -> None:
    # Collecting the package fragments into the service changelog is a hand edit there.
    root = _service_repo(tmp_path)
    _write_fragment(root, "175-pkg.md", "Added", "- A package change.\n")
    _commit_base(root)
    (root / "docs/changelog/unreleased/175-pkg.md").unlink()
    path = root / "service" / "CHANGELOG.md"
    path.write_text(
        _SERVICE_CHANGELOG.replace(
            "## [Unreleased]\n", "## [Unreleased]\n\n### Added\n\n- A package change.\n"
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert error.startswith("service/CHANGELOG.md:")


_MOVED = "- An existing fix."


def _move_fix_to_service(root: Path, *, moved: str = _MOVED) -> None:
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        _BASE_CHANGELOG.replace("### Fixed\n\n- An existing fix.\n\n", ""), encoding="utf-8"
    )
    path = root / "service" / "CHANGELOG.md"
    path.write_text(
        _SERVICE_CHANGELOG.replace(
            "- The first service release.\n",
            f"- The first service release.\n\n### Fixed\n\n{moved}\n",
        ),
        encoding="utf-8",
    )


def test_guard_allows_whole_entries_moved_to_the_other_line(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root)
    assert cl.guard(root, "main") == []


def test_guard_allows_moving_into_a_service_changelog_this_change_creates(
    tmp_path: Path,
) -> None:
    # The one-time move of #196: service/CHANGELOG.md does not exist at the merge-base.
    root = _repo(tmp_path)
    _commit_base(root)
    (root / "service").mkdir()
    _move_fix_to_service(root)
    assert cl.guard(root, "main") == []


@pytest.mark.parametrize(
    "moved",
    [
        "- An existing fix, reworded.",  # not verbatim
        "- An existing",  # a prefix of the entry is not the entry
        "- Something else.",  # the removed entry went nowhere
    ],
)
def test_guard_refuses_a_move_that_is_not_verbatim(tmp_path: Path, moved: str) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root, moved=moved)
    (error,) = cl.guard(root, "main")
    assert error.startswith("CHANGELOG.md:")


def test_guard_refuses_a_move_that_also_adds_an_entry(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        _read(root, "CHANGELOG.md").replace(
            "- An existing added entry.\n", "- An existing added entry.\n- A new entry.\n"
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert "by hand" in error


def test_guard_refuses_deleting_the_service_changelog(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    (root / "service" / "CHANGELOG.md").unlink()
    (error,) = cl.guard(root, "main")
    assert "service/CHANGELOG.md is missing" in error


def test_guard_passes_a_repository_without_a_service_changelog(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _commit_base(root)
    assert cl.guard(root, "main") == []


def test_an_entry_keeps_its_nested_and_continuation_lines() -> None:
    body = "- One.\n  - Nested.\n\n  A paragraph of one.\n- Two."
    assert cl._entries(body) == ["- One.\n  - Nested.\n\n  A paragraph of one.", "- Two."]


def test_the_repository_service_changelog_renders() -> None:
    text = (_REPO_ROOT / "service" / "CHANGELOG.md").read_text(encoding="utf-8")
    rendered = cl.render(text, cl.load_fragments(_REPO_ROOT, cl.SERVICE))
    assert "## [Unreleased]" in rendered
    # Every service release section names the package version it was built against (ADR 0004 D2).
    sections = re.split(r"^## \[(service-v[^\]]+)\]", text, flags=re.M)[1:]
    assert sections, "no released service section"
    for tag, body in zip(sections[::2], sections[1::2]):
        intro = body.split("\n### ", 1)[0]
        assert re.search(r"against\s+package\s+`\d+\.\d+\.\d+`", intro), tag


def test_the_package_changelog_carries_no_service_release_section() -> None:
    text = (_REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert not any(v.startswith("service-v") for v in cl._versions(text))


def test_the_service_fragment_readme_is_not_a_fragment_or_a_docs_page() -> None:
    readme = _REPO_ROOT / "docs" / "changelog" / "unreleased-service" / "README.md"
    assert not readme.read_text(encoding="utf-8").startswith("---")
    assert readme not in cl._fragment_paths(_REPO_ROOT, cl.SERVICE)


# --- review of #309: the move rule needs a new, visible copy on the other side ----------


def test_guard_refuses_a_deletion_excused_by_a_copy_already_on_the_other_side(
    tmp_path: Path,
) -> None:
    root = _service_repo(tmp_path)
    path = root / "service" / "CHANGELOG.md"
    path.write_text(_SERVICE_CHANGELOG + "\n### Fixed\n\n- An existing fix.\n", encoding="utf-8")
    _commit_base(root)
    (root / "CHANGELOG.md").write_text(
        _BASE_CHANGELOG.replace("### Fixed\n\n- An existing fix.\n\n", ""), encoding="utf-8"
    )
    (error,) = cl.guard(root, "main")
    assert error.startswith("CHANGELOG.md:")


@pytest.mark.parametrize(
    "hidden",
    ["<!--\n- An existing fix.\n-->", "```\n- An existing fix.\n```"],
    ids=["html-comment", "code-fence"],
)
def test_guard_refuses_a_move_hidden_in_a_comment_or_a_fence(tmp_path: Path, hidden: str) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root, moved=hidden)
    (error,) = cl.guard(root, "main")
    assert error.startswith("CHANGELOG.md:")


def test_guard_refuses_a_short_entry_found_only_inside_a_longer_line(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root, moved="- An existing fix. And more.")
    (error,) = cl.guard(root, "main")
    assert error.startswith("CHANGELOG.md:")


def test_guard_refuses_a_move_that_also_adds_a_subsection(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    _move_fix_to_service(root)
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        _read(root, "CHANGELOG.md").replace(
            "## [1.0.0]", "### Security\n\n- A smuggled entry.\n\n## [1.0.0]"
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert "by hand" in error


def test_guard_refuses_a_move_that_also_reorders_kept_entries(tmp_path: Path) -> None:
    changelog = _BASE_CHANGELOG.replace(
        "- An existing added entry.\n", "- An existing added entry.\n- A second added entry.\n"
    )
    root = _service_repo(tmp_path, changelog)
    _commit_base(root)
    _move_fix_to_service(root)
    (root / "CHANGELOG.md").write_text(
        changelog.replace("### Fixed\n\n- An existing fix.\n\n", "").replace(
            "- An existing added entry.\n- A second added entry.\n",
            "- A second added entry.\n- An existing added entry.\n",
        ),
        encoding="utf-8",
    )
    (error,) = cl.guard(root, "main")
    assert "by hand" in error


def test_guard_allows_a_move_from_the_service_line_to_the_package_line(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    path = root / "service" / "CHANGELOG.md"
    path.write_text(
        _SERVICE_CHANGELOG.replace(
            "## [Unreleased]\n", "## [Unreleased]\n\n### Fixed\n\n- A misfiled package fix.\n"
        ),
        encoding="utf-8",
    )
    _commit_base(root)
    path.write_text(_SERVICE_CHANGELOG, encoding="utf-8")
    (root / "CHANGELOG.md").write_text(
        _BASE_CHANGELOG.replace("- Everything.\n", "- Everything.\n- A misfiled package fix.\n"),
        encoding="utf-8",
    )
    assert cl.guard(root, "main") == []


def test_guard_names_the_malformed_service_changelog(tmp_path: Path) -> None:
    root = _service_repo(tmp_path)
    _commit_base(root)
    (root / "service" / "CHANGELOG.md").write_text("# Service changelog\n", encoding="utf-8")
    (error,) = cl.guard(root, "main")
    assert error.startswith("service/CHANGELOG.md:") and "Unreleased" in error
