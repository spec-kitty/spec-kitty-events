"""The release gate's package-version guard (#323, ADR 0004 D2).

A service release must not carry a conformance manifest or a reducer port pin that names a
package version other than the one in ``pyproject.toml`` at its tag.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "release" / "check_service_events_version.py"
RELEASE = ROOT / ".github" / "workflows" / "service-release.yml"

_spec = importlib.util.spec_from_file_location("check_service_events_version", SCRIPT)
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A copy of the three files the guard reads."""
    for relative in (guard.PYPROJECT, guard.MANIFEST, guard.REDUCER):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    return tmp_path


def _set_manifest(root: Path, version: str) -> None:
    path = root / guard.MANIFEST
    document = json.loads(path.read_text(encoding="utf-8"))
    document["specKittyEventsVersion"] = version
    path.write_text(json.dumps(document), encoding="utf-8")


def _set_ported(root: Path, version: str) -> None:
    path = root / guard.REDUCER
    text = path.read_text(encoding="utf-8")
    current = guard.ported_version(root)
    path.write_text(
        text.replace(
            f'PORTED_EVENTS_VERSION = "{current}"', f'PORTED_EVENTS_VERSION = "{version}"'
        ),
        encoding="utf-8",
    )


def _set_package(root: Path, version: str) -> None:
    path = root / guard.PYPROJECT
    current = guard.package_version(root)
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace(f'version = "{current}"', f'version = "{version}"', 1), encoding="utf-8"
    )


def _agree(root: Path, version: str) -> None:
    _set_package(root, version)
    _set_manifest(root, version)
    _set_ported(root, version)


def test_three_agreeing_versions_pass(tree: Path) -> None:
    # Enforced at the release gate only, not on every pull request: a package bump (#319) may land on main
    # before the goldens are regenerated, and that commit must not be tagged as a service release.
    _agree(tree, "11.5.0")

    assert guard.problems(tree) == []
    assert guard.main(["--root", str(tree)]) == 0


def test_the_rc3_shape_is_refused(tree: Path) -> None:
    # service-v0.1.0-rc.3: package 11.5.0, manifest and port pin still 11.3.0.
    _set_package(tree, "11.5.0")
    _set_manifest(tree, "11.3.0")
    _set_ported(tree, "11.3.0")

    found = guard.problems(tree)

    assert len(found) == 2
    assert all(
        "is 11.3.0, but the service is built against package 11.5.0" in problem for problem in found
    )
    assert guard.main(["--root", str(tree)]) == 1


@pytest.mark.parametrize("stale", ["manifest", "ported"])
def test_one_stale_source_is_refused_and_named(tree: Path, stale: str) -> None:
    # Start from three agreeing versions: the checkout's own may differ between releases (#319's 11.5.1 bump).
    _agree(tree, "11.5.0")
    package = guard.package_version(tree)
    (_set_manifest if stale == "manifest" else _set_ported)(tree, "0.0.0")

    found = guard.problems(tree)

    assert len(found) == 1
    assert ("specKittyEventsVersion" if stale == "manifest" else "PORTED_EVENTS_VERSION") in found[
        0
    ]
    assert f"built against package {package}" in found[0]


def test_a_package_bump_without_regeneration_is_refused(tree: Path) -> None:
    # A package bump (e.g. 11.5.1) on a commit whose goldens were not regenerated must not ship as a service release.
    _set_package(tree, "99.0.0")

    assert len(guard.problems(tree)) == 2
    assert guard.main(["--root", str(tree)]) == 1


def test_a_missing_or_duplicated_port_pin_fails_closed(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tree / guard.REDUCER
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("PORTED_EVENTS_VERSION =", "PORTED_VERSION ="), encoding="utf-8")

    assert guard.main(["--root", str(tree)]) == 1
    assert "found 0" in capsys.readouterr().out


def test_the_script_runs_standalone(tree: Path) -> None:
    _agree(tree, "11.5.0")
    passed = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tree)],
        capture_output=True,
        text=True,
        check=False,
    )
    _set_manifest(tree, "11.3.0")
    refused = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tree)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert "all name 11.5.0" in passed.stdout
    assert refused.returncode == 1
    assert "::error::" in refused.stdout and "specKittyEventsVersion is 11.3.0" in refused.stdout


def test_the_guard_reads_this_checkouts_three_files() -> None:
    # The paths and the declaration pattern still match the repository (the values may differ between releases).
    assert guard.package_version(ROOT)
    assert guard.manifest_version(ROOT)
    assert guard.ported_version(ROOT)


def test_the_release_gate_runs_the_guard_before_anything_is_built() -> None:
    workflow = yaml.safe_load(RELEASE.read_text(encoding="utf-8"))
    gate = workflow["jobs"]["gate"]
    runs = [step.get("run", "") for step in gate["steps"]]

    assert any("scripts/release/check_service_events_version.py" in run for run in runs)
    assert workflow["jobs"]["build"]["needs"] == "gate"


def test_the_package_version_is_read_from_the_project_table_only(tree: Path) -> None:
    # The gate's package-version output is tomllib's [project].version; a version key in another table must not be read.
    path = tree / guard.PYPROJECT
    text = path.read_text(encoding="utf-8")
    path.write_text(
        '[tool.other]\nversion = "0.0.1"\n\n' + text + '\n[tool.after]\nversion = "0.0.2"\n',
        encoding="utf-8",
    )

    assert guard.package_version(tree) == guard.package_version(ROOT)


def test_a_pyproject_without_a_project_version_fails_closed(tree: Path) -> None:
    (tree / guard.PYPROJECT).write_text('[tool.other]\nversion = "1.0.0"\n', encoding="utf-8")

    assert guard.main(["--root", str(tree)]) == 1
