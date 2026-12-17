"""CI gate workflows (ADR 0005 D3, amended 2026-11-02: no merge queue).

Every workflow that produces a required check reports on every pull request; the path-filtered
gates (``service-gate``, the docs ``build``) always report and skip their heavy work through an
in-job diff instead; no workflow listens on ``merge_group``; and a ``pr:pause-ci`` label pauses a
pull request's CI, as in core (spec-kitty/spec-kitty#6961). The required checks are
``acceptance``, ``service-gate`` and ``docs-build``; ``ci.yml``'s ``suite`` is not required.
``cross-repo-harness-tests`` was retired on 2026-12-15: its harness repository stays outside
open-kitty.

The behavioural tests run the workflows' own ``run:`` scripts, extracted from the YAML,
so they pin what the runner executes, not a copy of it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
CI = WORKFLOWS / "ci.yml"
ACCEPTANCE = WORKFLOWS / "acceptance.yml"
SERVICE = WORKFLOWS / "service.yml"
DOCS = WORKFLOWS / "docs-site.yml"
PAUSE = WORKFLOWS / "pr-pause-ci.yml"

GATE_WORKFLOW_FILES = [CI, ACCEPTANCE, SERVICE, DOCS]
# The check names the operator makes required (ADR 0005 D3); pr-pause-ci.yml fails them.
# `suite` (ci.yml) is deliberately absent: it keeps its squad-label gate and does not report on every PR.
REQUIRED_CHECKS = {"acceptance", "service-gate", "docs-build"}
PIN_LINE = re.compile(r"uses: [^@\s]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")
PAUSE_GUARD = "!contains(github.event.pull_request.labels.*.name, 'pr:pause-ci')"
HAS_BASH = shutil.which("bash") is not None


def _load(path: Path) -> dict[str, Any]:
    # BaseLoader keeps `on` a string key (safe_load turns it into True).
    data: dict[str, Any] = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    return data


def _step(path: Path, job: str, name: str) -> dict[str, Any]:
    steps: list[dict[str, Any]] = _load(path)["jobs"][job]["steps"]
    return next(s for s in steps if s.get("name") == name)


def _run_step(
    step: dict[str, Any], env: dict[str, str], cwd: Path, tmp_path: Path
) -> dict[str, str]:
    """Run a step's script as the runner would (bash -e), return what it wrote to GITHUB_OUTPUT."""
    out = tmp_path / "github_output"
    out.write_text("", encoding="utf-8")
    script = tmp_path / "step.sh"
    script.write_text(step["run"], encoding="utf-8")
    full_env = {**os.environ, **env, "GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": os.devnull}
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", str(script)],
        cwd=cwd,
        env=full_env,
        capture_output=True,
        text=True,
    )
    outputs = dict(
        line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines() if "=" in line
    )
    outputs["__rc__"] = str(result.returncode)
    outputs["__stderr__"] = result.stdout + result.stderr
    return outputs


# --- no merge queue ---------------------------------------------------------------------


@pytest.mark.parametrize("path", GATE_WORKFLOW_FILES + [PAUSE], ids=lambda p: p.name)
def test_no_gate_workflow_listens_on_merge_group(path: Path) -> None:
    # The repository has no merge queue (ADR 0005 D3, amended 2026-11-02): a queue duplicated CI
    # runs in core instead of avoiding reruns.
    assert "merge_group" not in _load(path)["on"]
    assert "merge_group" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", [SERVICE, DOCS], ids=lambda p: p.name)
def test_gated_workflows_have_no_pull_request_path_filter(path: Path) -> None:
    # A path-filtered workflow reports no check at all on a PR that misses its paths,
    # so its gate could never be required. The jobs skip through an in-job diff instead.
    pull_request = _load(path)["on"]["pull_request"] or {}
    assert "paths" not in pull_request and "paths-ignore" not in pull_request


@pytest.mark.parametrize("path", GATE_WORKFLOW_FILES + [PAUSE], ids=lambda p: p.name)
def test_changed_workflows_pin_every_action_by_commit_sha(path: Path) -> None:
    # Charter, Quality Gates: a workflow changed after the 2026-10-29 amendment pins every action.
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.strip().removeprefix("- ")
        if stripped.startswith("uses:") and not stripped.startswith("uses: ./"):
            assert PIN_LINE.search(stripped), line


# --- ci.yml ----------------------------------------------------------------------------


def test_ci_pull_request_types_are_the_label_driven_ones() -> None:
    # `suite` is not a required check, so it need not report on opened/ready_for_review.
    assert _load(CI)["on"]["pull_request"]["types"] == ["labeled", "synchronize", "reopened"]


def test_docs_cancels_only_superseded_pull_request_builds() -> None:
    # #341: a newer push to a PR supersedes its docs build; a Pages publish (push, dispatch) is
    # never cancelled, and a PR's group (its own ref) never contains one.
    concurrency = _load(DOCS)["concurrency"]
    assert concurrency["group"] == "docs-site-${{ github.ref }}"
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"


def test_ci_concurrency_keys_a_pr_by_number_and_main_runs_together() -> None:
    group = _load(CI)["concurrency"]["group"]
    assert group == "ci-${{ github.event.pull_request.number || inputs.pr || 'main' }}"


def test_ci_suite_keeps_its_squad_gate_and_is_pausable_on_prs() -> None:
    condition = " ".join(_load(CI)["jobs"]["suite"]["if"].split())
    assert condition.startswith("github.event_name != 'pull_request' || (")
    assert PAUSE_GUARD in condition
    assert "squad:passed" in condition and "squad:exhausted" in condition


def _resolve(env: dict[str, str], tmp_path: Path) -> dict[str, str]:
    base = {
        "EVENT": "",
        "PR_SHA": "",
        "PR_NUMBER": "",
        "PUSH_SHA": "",
        "INPUT_SHA": "",
        "INPUT_PR": "",
    }
    return _run_step(_step(CI, "suite", "Resolve target"), {**base, **env}, tmp_path, tmp_path)


SHA_A = "a" * 40
SHA_B = "b" * 40


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize("pr", ['1"; touch pwned; "', "12 13", "x"])
def test_ci_refuses_a_dispatch_pr_that_is_not_a_number(tmp_path: Path, pr: str) -> None:
    out = _resolve({"EVENT": "workflow_dispatch", "INPUT_SHA": SHA_A, "INPUT_PR": pr}, tmp_path)
    assert out["__rc__"] == "64", out["__stderr__"]


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"EVENT": "pull_request", "PR_SHA": SHA_A, "PR_NUMBER": "12"}, (SHA_A, "12")),
        ({"EVENT": "push", "PUSH_SHA": SHA_B}, (SHA_B, "")),
        ({"EVENT": "workflow_dispatch", "INPUT_SHA": SHA_A, "INPUT_PR": "129"}, (SHA_A, "129")),
    ],
)
def test_ci_resolves_the_other_events_as_before(
    tmp_path: Path, env: dict[str, str], expected: tuple[str, str]
) -> None:
    out = _resolve(env, tmp_path)
    assert out["__rc__"] == "0", out["__stderr__"]
    assert (out["sha"], out["pr"]) == expected


def test_ci_scripts_read_event_values_from_env_not_interpolation() -> None:
    # `pr` comes from a workflow_dispatch input, so no run: block may interpolate it (or the sha).
    for name in (
        "Resolve target",
        "Sibling checkouts (planning + repo under test)",
        "Run the suite (bin/ci-run.sh --sync)",
        "Post the verdict (bin/ci-post.sh)",
    ):
        step = _step(CI, "suite", name)
        assert "${{" not in step["run"], name
    run_env = _step(CI, "suite", "Run the suite (bin/ci-run.sh --sync)")["env"]
    assert run_env["PR"] == "${{ steps.t.outputs.pr }}"
    assert run_env["SHA"] == "${{ steps.t.outputs.sha }}"


# --- acceptance ----------------------------------------------------------------------------


def test_single_job_gates_are_pausable_on_prs_only() -> None:
    condition = " ".join(_load(ACCEPTANCE)["jobs"]["acceptance"]["if"].split())
    assert condition == f"github.event_name != 'pull_request' || {PAUSE_GUARD}"


def test_acceptance_runs_the_scenario_contract_and_the_scenarios_before_pytest() -> None:
    """#197: the required, ungated, JDK-free check runs both, whatever ci.yml's label gate does."""
    job = _load(ACCEPTANCE)["jobs"]["acceptance"]
    names = [s.get("name") for s in job["steps"]]
    contract = _step(ACCEPTANCE, "acceptance", "Check the scenario contract")
    scenarios = _step(ACCEPTANCE, "acceptance", "Run the BDD scenarios")
    # #199, #284: both step sources, read as source text; the jvm ones (one per runner in the
    # registry, each scoped to its areas) need no JDK.
    assert contract["run"].strip() == (
        "python scripts/ci/scenario_contract.py"
        " --steps python=tests/scenarios --jvm-runners tests/scenarios/jvm-runners.json"
    )
    assert scenarios["run"].split()[:2] == ["pytest", "tests/scenarios"]
    assert "error::pytest.PytestUnknownMarkWarning" in scenarios["run"]
    for step in (contract, scenarios):
        assert "if" not in step and "continue-on-error" not in step
    assert names.index("Install test and build tooling") < names.index(
        "Check the scenario contract"
    )
    assert names.index("Run the BDD scenarios") < names.index("Run pytest")
    # No JDK in this job: the jvm step source is read as text, never compiled or run. "java"
    # covers a `java -jar` step (the job names no java path since the runner registry, #284)
    # and "sdk" an SDKMAN install (#288).
    assert "runs-on" in job
    for step in job["steps"]:
        assert "setup-java" not in step.get("uses", "")
        run = step.get("run", "")
        assert not any(tool in run for tool in ("gradle", "javac", "mvn", "java", "sdk"))


# --- in-job path detection (service.yml, docs-site.yml) ---------------------------------


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def _two_commit_repo(tmp_path: Path, changed: str) -> tuple[Path, str, str]:
    """A clone whose origin has ``main`` at a base commit and a head that changes only ``changed``.

    ``changed`` of the form ``old>new`` renames the committed file ``old`` to ``new``.
    """
    clone, shas = _origin_with_commits(tmp_path, [changed])
    return clone, shas[0], shas[1]


def _detect_env(event: str, base: str, head: str, paused: str = "false") -> dict[str, str]:
    """The detect step's env; ``base`` and ``head`` apply to pull requests only."""
    env = {"EVENT": event, "PR_BASE": "", "PR_HEAD": "", "PAUSED": paused}
    if event == "pull_request":
        env.update(PR_BASE=base, PR_HEAD=head)
    return env


SERVICE_DETECT = (SERVICE, "detect", "Decide whether the change touches the Gradle build")
DOCS_DETECT = (DOCS, "build", "Decide whether the change touches the docs")


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize(
    ("detect", "changed", "expected"),
    [
        (SERVICE_DETECT, "service/command-cli/Main.java", "true"),
        (SERVICE_DETECT, "contracts/mission-write/openapi.yaml", "true"),
        (SERVICE_DETECT, "gradlew", "true"),
        (SERVICE_DETECT, "src/spec_kitty_events/producer_contract/rows.py", "true"),
        (
            SERVICE_DETECT,
            "src/spec_kitty_events/conformance/fixtures/status_append/valid/case.json",
            "true",
        ),
        (
            SERVICE_DETECT,
            "src/spec_kitty_events/conformance/status_transition_parity/case.json",
            "true",
        ),
        (SERVICE_DETECT, "scripts/conformance/generate_status_append.py", "true"),
        (SERVICE_DETECT, "docs/guides/contributing.md", "false"),
        (SERVICE_DETECT, "src/spec_kitty_events/status.py", "false"),
        (DOCS_DETECT, "docs/guides/contributing.md", "true"),
        (DOCS_DETECT, "scripts/schema_pages_map.json", "true"),
        (DOCS_DETECT, "scripts/docs/requirements.txt", "true"),
        (DOCS_DETECT, "site/package.json", "true"),
        (DOCS_DETECT, ".github/workflows/docs-site.yml", "true"),
        (DOCS_DETECT, "contracts/mission-status/openapi.yaml", "true"),
        (DOCS_DETECT, "src/spec_kitty_events/schemas/mission_created_payload.schema.json", "true"),
        (
            DOCS_DETECT,
            "src/spec_kitty_events/producer_contract/data/mission.created.v1.schema.json",
            "true",
        ),
        (DOCS_DETECT, "docs/changelog/unreleased/177-x.md", "false"),
        (DOCS_DETECT, "docs/changelog/unreleased-service/196-x.md", "false"),
        # Only the fragment folders are left out; a look-alike folder is a page folder.
        (DOCS_DETECT, "docs/changelog/unreleased-services/x.md", "true"),
        (DOCS_DETECT, "service/README.md", "false"),
        (DOCS_DETECT, "src/spec_kitty_events/analytics.py", "false"),
        # A rename out of a watched path is still a change there (no rename detection).
        (SERVICE_DETECT, "service/old.java>elsewhere/old.txt", "true"),
        (DOCS_DETECT, "docs/old.md>elsewhere/old.txt", "true"),
    ],
)
def test_detect_runs_the_heavy_jobs_only_for_their_paths(
    tmp_path: Path, detect: tuple[Path, str, str], changed: str, expected: str
) -> None:
    clone, base, head = _two_commit_repo(tmp_path, changed)
    out = _run_step(_step(*detect), _detect_env("pull_request", base, head), clone, tmp_path)
    assert out["__rc__"] == "0", out["__stderr__"]
    assert out["run"] == expected, out["__stderr__"]


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize("detect", [SERVICE_DETECT, DOCS_DETECT], ids=["service", "docs"])
@pytest.mark.parametrize("event", ["push", "schedule", "workflow_dispatch"])
def test_detect_runs_everything_outside_pull_requests(
    tmp_path: Path, detect: tuple[Path, str, str], event: str
) -> None:
    out = _run_step(_step(*detect), _detect_env(event, "", ""), tmp_path, tmp_path)
    assert (out["__rc__"], out["run"]) == ("0", "true"), out["__stderr__"]


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize("detect", [SERVICE_DETECT, DOCS_DETECT], ids=["service", "docs"])
def test_detect_runs_everything_when_it_cannot_fetch_the_shas(
    tmp_path: Path, detect: tuple[Path, str, str]
) -> None:
    clone, _, _ = _two_commit_repo(tmp_path, "README.md")
    out = _run_step(
        _step(*detect), _detect_env("pull_request", "c" * 40, "d" * 40), clone, tmp_path
    )
    assert (out["__rc__"], out["run"]) == ("0", "true"), out["__stderr__"]


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize("detect", [SERVICE_DETECT, DOCS_DETECT], ids=["service", "docs"])
def test_detect_skips_the_heavy_jobs_of_a_paused_pull_request(
    tmp_path: Path, detect: tuple[Path, str, str]
) -> None:
    clone, base, head = _two_commit_repo(tmp_path, "service/x.java")
    out = _run_step(
        _step(*detect), _detect_env("pull_request", base, head, paused="true"), clone, tmp_path
    )
    assert (out["__rc__"], out["run"]) == ("0", "false"), out["__stderr__"]


def test_service_detect_covers_every_push_path() -> None:
    # The push trigger keeps its path filter; the in-job diff must agree with it.
    paths = _load(SERVICE)["on"]["push"]["paths"]
    script = _step(*SERVICE_DETECT)["run"]
    pattern = re.search(r"PATTERN='([^']+)'", script)
    assert pattern, "detect must declare its PATTERN"
    regex = re.compile(pattern.group(1))
    for glob in paths:
        sample = glob.replace("/**", "/x/y.txt")
        assert regex.search(sample), glob


def test_service_jobs_skip_through_detect_and_the_gate_still_always_reports() -> None:
    jobs = _load(SERVICE)["jobs"]
    assert jobs["detect"]["outputs"]["run"] == "${{ steps.changes.outputs.run }}"
    for name in (
        "contract-bundle",
        "gradle",
        "native",
        "native-command-cli",
        "lock-interop",
        "write-core-parity",
    ):
        assert "needs.detect.outputs.run == 'true'" in jobs[name]["if"], name
    assert jobs["service-gate"]["if"] == "always()"


PIN_STEP = (SERVICE, "detect", "Detect the imported services and the core pin")


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize(
    ("repository", "ok"),
    [("open-kitty/spec-kitty", True), ("", False), ("spec-kitty", False), ("a/b; rm -rf /", False)],
)
def test_core_peer_repository_comes_from_the_pin(tmp_path: Path, repository: str, ok: bool) -> None:
    # #341: the peer checkouts read the repository from service/core-pin.json, the one place a
    # transfer or rename is recorded; a malformed value fails detect instead of a later checkout.
    (tmp_path / "service").mkdir()
    (tmp_path / "service" / "build.gradle.kts").write_text("", encoding="utf-8")
    pin = {"repository": repository, "sha": "a" * 40}
    (tmp_path / "service" / "core-pin.json").write_text(json.dumps(pin), encoding="utf-8")
    out = _run_step(_step(*PIN_STEP), {}, tmp_path, tmp_path)
    if ok:
        assert out["__rc__"] == "0", out["__stderr__"]
        assert (out["core-repository"], out["core-sha"]) == (repository, "a" * 40)
    else:
        assert out["__rc__"] != "0" and "core-repository" not in out


def test_core_peer_checkouts_use_the_pinned_repository() -> None:
    jobs = _load(SERVICE)["jobs"]
    assert jobs["detect"]["outputs"]["core-repository"] == (
        "${{ steps.detect.outputs.core-repository }}"
    )
    for name in ("lock-interop", "write-core-parity", "nightly-corpus"):
        peers = [s for s in jobs[name]["steps"] if s.get("with", {}).get("path") == "core"]
        assert [s["with"]["repository"] for s in peers] == [
            "${{ needs.detect.outputs.core-repository }}"
        ], name


def test_docs_build_steps_after_detect_skip_when_nothing_changed() -> None:
    steps = _load(DOCS)["jobs"]["build"]["steps"]
    names = [s.get("name") for s in steps]
    detect = names.index(DOCS_DETECT[2])
    for step in steps[detect + 1 :]:
        assert "steps.changes.outputs.run == 'true'" in step.get("if", ""), step.get("name")


def test_docs_never_uploads_or_deploys_from_a_pr() -> None:
    workflow = _load(DOCS)
    upload = next(
        s
        for s in workflow["jobs"]["build"]["steps"]
        if s.get("name") == "Upload the Pages artifact"
    )
    assert "github.event_name == 'push' || github.event_name == 'workflow_dispatch'" in upload["if"]
    assert "github.ref == 'refs/heads/main'" in workflow["jobs"]["deploy"]["if"]


# --- pr:pause-ci (core #6961) ---------------------------------------------------------


def test_pause_workflow_reacts_only_to_its_label() -> None:
    workflow = _load(PAUSE)
    # `synchronize`: a push under the label re-posts the failures, else a skipped gate reads green.
    assert workflow["on"] == {"pull_request": {"types": ["labeled", "unlabeled", "synchronize"]}}
    assert workflow["permissions"] == {}
    pause = " ".join(workflow["jobs"]["pause"]["if"].split())
    resume = " ".join(workflow["jobs"]["resume"]["if"].split())
    for condition in (pause, resume):
        assert "github.repository == 'open-kitty/spec-kitty-events'" in condition
    assert "github.event.pull_request.state == 'open'" in pause
    assert "github.event.action == 'labeled' && github.event.label.name == 'pr:pause-ci'" in pause
    # A push only re-posts while the label is still on the PR.
    assert (
        "github.event.action == 'synchronize' && "
        "contains(github.event.pull_request.labels.*.name, 'pr:pause-ci')"
    ) in pause
    assert "github.event.action == 'unlabeled'" in resume
    assert "github.event.label.name == 'pr:pause-ci'" in resume
    # Minimal permissions, still no checkout.
    assert workflow["jobs"]["pause"]["permissions"] == {"actions": "write", "checks": "write"}


def test_pause_workflow_never_checks_out_or_runs_pr_code() -> None:
    # The pause jobs hold actions/checks write: they act on the PR, never on its code.
    text = PAUSE.read_text(encoding="utf-8")
    workflow = _load(PAUSE)
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            assert "uses" not in step, step
            assert "${{" not in step.get("run", ""), step.get("name")
    assert "checkout" not in text.lower().replace("never checks out", "")


def test_every_required_check_name_is_a_job_name_in_a_gate_workflow() -> None:
    # A check name is the job's `name:` or, without one, its id; a renamed job would leave the
    # ruleset waiting on a check that never reports.
    names = {
        job.get("name", job_id)
        for path in GATE_WORKFLOW_FILES
        for job_id, job in _load(path)["jobs"].items()
    }
    assert REQUIRED_CHECKS <= names


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
def test_pause_fails_exactly_the_required_gates(tmp_path: Path) -> None:
    bindir = _fake_gh(tmp_path, {}, "")
    step = _load(PAUSE)["jobs"]["pause"]["steps"][-1]
    env = {
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "REPO": "spec-kitty/spec-kitty-events",
        "HEAD_SHA": "a" * 40,
    }
    out = _run_step(step, env, tmp_path, tmp_path)
    assert out["__rc__"] == "0", out["__stderr__"]
    posted = (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines()
    assert all(line.startswith("check-run ") and "conclusion=failure" in line for line in posted)
    names = {m.group(1) for line in posted if (m := re.search(r"name=(\S+)", line))}
    assert names == REQUIRED_CHECKS and len(posted) == len(REQUIRED_CHECKS)


# --- pre-PR squad findings (M1-M3, m2, m3, m9) --------------------------------------------


def _all_steps(path: Path) -> list[tuple[str, dict[str, Any]]]:
    return [
        (job_id, step)
        for job_id, job in _load(path)["jobs"].items()
        for step in job.get("steps", [])
    ]


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize("path", GATE_WORKFLOW_FILES + [PAUSE], ids=lambda p: p.name)
def test_every_run_block_is_valid_bash(path: Path) -> None:
    # Stands in for shellcheck/actionlint, which this environment does not have.
    for job_id, step in _all_steps(path):
        if "run" not in step:
            continue
        script = re.sub(r"\$\{\{.*?\}\}", "X", step["run"])
        result = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
        assert result.returncode == 0, f"{job_id}/{step.get('name')}: {result.stderr}"


@pytest.mark.parametrize("path", GATE_WORKFLOW_FILES + [PAUSE], ids=lambda p: p.name)
def test_no_step_condition_reads_its_own_or_a_later_step(path: Path) -> None:
    for job_id, job in _load(path)["jobs"].items():
        pending = [s["id"] for s in job.get("steps", []) if "id" in s]
        for step in job.get("steps", []):
            condition = step.get("if", "")
            for step_id in pending:
                assert f"steps.{step_id}." not in condition, (job_id, step.get("name"))
            if "id" in step:
                pending.remove(step["id"])


def _verdict(tmp_path: Path, first_line: str | None, rc: int = 0) -> dict[str, str]:
    """Run ci.yml's verdict step with a stub bin/ci-post.sh that prints ``first_line``."""
    planning = tmp_path / "planning"
    (planning / "bin").mkdir(parents=True)
    stub = planning / "bin" / "ci-post.sh"
    echo = f"echo 'label skipped: PR head is now x'\necho '{first_line}'\n" if first_line else ""
    stub.write_text(f"#!/usr/bin/env bash\n{echo}exit {rc}\n", encoding="utf-8")
    stub.chmod(0o755)
    sha = "a" * 40
    run_dir = tmp_path / "ci-runs" / "spec-kitty-events" / sha
    run_dir.mkdir(parents=True)
    (run_dir / "exit").write_text("0\n", encoding="utf-8")
    if first_line == "no-exit":
        (run_dir / "exit").unlink()
    env = {"SHA": sha, "PR": "178", "REPO": "spec-kitty-events", "SK_HOME": str(tmp_path)}
    step = _step(CI, "suite", "Post the verdict (bin/ci-post.sh)")
    return _run_step(step, env, planning, tmp_path)


GREEN = "[ci] green @" + "a" * 40 + " on vm"
RED = "[ci] red @" + "a" * 40 + " on vm"


@pytest.mark.skipif(not HAS_BASH, reason="bash not available")
@pytest.mark.parametrize(
    ("first_line", "rc", "expected"),
    [
        (GREEN, 0, "0"),
        (RED, 0, "0"),
        (None, 0, "0"),
        (GREEN, 1, "1"),
        (GREEN, 78, "78"),
        # The suite never completed: no verdict is posted and the job fails.
        ("no-exit", 0, "1"),
    ],
)
def test_the_verdict_step_passes_the_posters_exit_code_through(
    tmp_path: Path, first_line: str | None, rc: int, expected: str
) -> None:
    # A red verdict is the PR comment and label, not a failed job; only the poster failing fails it.
    out = _verdict(tmp_path, first_line, rc)
    assert out["__rc__"] == expected, out["__stderr__"]


def _origin_with_commits(tmp_path: Path, changes: list[str]) -> tuple[Path, list[str]]:
    """origin: main at a base commit, then one commit per change on a topic branch."""
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _git(origin, "config", "user.email", "t@example.com")
    _git(origin, "config", "user.name", "t")
    for seeded in ("README.md", "service/old.java", "docs/old.md"):
        (origin / seeded).parent.mkdir(exist_ok=True)
        (origin / seeded).write_text("x\n", encoding="utf-8")
    _git(origin, "add", "-A")
    _git(origin, "commit", "-q", "-m", "base")
    _git(origin, "checkout", "-q", "-b", "topic")
    shas = [_git(origin, "rev-parse", "HEAD")]
    for changed in changes:
        if ">" in changed:
            old, new = changed.split(">")
            (origin / new).parent.mkdir(parents=True, exist_ok=True)
            _git(origin, "mv", old, new)
            _git(origin, "commit", "-q", "-m", changed)
            shas.append(_git(origin, "rev-parse", "HEAD"))
            continue
        target = origin / changed
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("changed\n", encoding="utf-8")
        _git(origin, "add", "-A")
        _git(origin, "commit", "-q", "-m", changed)
        shas.append(_git(origin, "rev-parse", "HEAD"))
    _git(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", "--depth", "1", "--branch", "main", origin.as_uri(), str(clone))
    return clone, shas


def test_docs_detect_covers_every_push_path() -> None:
    paths = [p for p in _load(DOCS)["on"]["push"]["paths"] if not p.startswith("!")]
    pattern = re.search(r"PATTERN='([^']+)'", _step(*DOCS_DETECT)["run"])
    assert pattern
    regex = re.compile(pattern.group(1))
    for glob in paths:
        assert regex.search(glob.replace("/**", "/x/y.txt")), glob
    assert not regex.search("scripts/unrelated.py")


def test_the_docs_gate_has_an_unambiguous_check_name() -> None:
    # `build` also names jobs in the tag-only release workflows.
    assert _load(DOCS)["jobs"]["build"]["name"] == "docs-build"


# --- resume (M3): un-pausing re-runs every gate, not only cancelled runs -----------------

GATE_WORKFLOWS = [
    "ci.yml",
    "acceptance.yml",
    "service.yml",
    "docs-site.yml",
]


def _fake_gh(tmp_path: Path, runs: dict[str, list[dict[str, Any]]], label_at: str) -> Path:
    """A ``gh`` stub: answers the issue-events and run-list queries, logs every rerun and check-run."""
    import json

    bindir = tmp_path / "bin"
    bindir.mkdir()
    data = tmp_path / "runs.json"
    data.write_text(json.dumps(runs), encoding="utf-8")
    log = tmp_path / "gh.log"
    stub = bindir / "gh"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "args = sys.argv[1:]\n"
        f"log = open({str(log)!r}, 'a')\n"
        "if args[0] == 'api' and args[1].endswith('/check-runs'):\n"
        "    log.write('check-run ' + ' '.join(args[2:]) + '\\n'); sys.exit(0)\n"
        "if args[0] == 'api' and '/commits/' in args[1]:\n"
        f"    page = json.load(open({str(data)!r})).get('__check_runs__', [])\n"
        "    print(json.dumps({'check_runs': page if args[1].endswith('page=1') else []}))\n"
        "    sys.exit(0)\n"
        "if args[0] == 'api' and '/check-runs/' in args[1] and 'PATCH' in args:\n"
        "    name = next(a for a in args if a.startswith('name='))\n"
        "    concl = next(a for a in args if a.startswith('conclusion='))\n"
        "    log.write('patch ' + args[1].rsplit('/', 1)[1] + ' ' + name + ' ' + concl + '\\n')\n"
        "    sys.exit(0)\n"
        "if args[:2] == ['run', 'rerun']:\n"
        "    log.write('rerun ' + args[2] + '\\n'); sys.exit(0)\n"
        "if args[0] == 'api' and '/events' in args[1]:\n"
        f"    print({label_at!r}); sys.exit(0)\n"
        "if args[:2] == ['run', 'list']:\n"
        "    wf = args[args.index('--workflow') + 1]\n"
        f"    print(json.dumps(json.load(open({str(data)!r})).get(wf, []))); sys.exit(0)\n"
        "sys.exit(2)\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return bindir


@pytest.mark.skipif(not HAS_BASH or shutil.which("jq") is None, reason="bash or jq missing")
def test_resume_reruns_each_gate_workflows_latest_run_from_before_the_pause(
    tmp_path: Path,
) -> None:
    runs = {
        "ci.yml": [
            {"databaseId": 1, "createdAt": "2026-11-01T09:00:00Z"},
            {"databaseId": 2, "createdAt": "2026-11-01T09:30:00Z"},
            {"databaseId": 3, "createdAt": "2026-11-01T10:00:05Z"},
        ],
        "acceptance.yml": [{"databaseId": 10, "createdAt": "2026-11-01T09:00:00Z"}],
        "service.yml": [{"databaseId": 20, "createdAt": "2026-11-01T10:05:00Z"}],
    }
    bindir = _fake_gh(tmp_path, runs, "2026-11-01T10:00:00Z")
    step = _load(PAUSE)["jobs"]["resume"]["steps"][-1]
    env = {
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "REPO": "spec-kitty/spec-kitty-events",
        "HEAD_SHA": "a" * 40,
        "PR_NUMBER": "178",
    }
    out = _run_step(step, env, tmp_path, tmp_path)
    assert out["__rc__"] == "0", out["__stderr__"]
    assert (tmp_path / "gh.log").read_text(encoding="utf-8").split() == [
        "rerun",
        "2",
        "rerun",
        "10",
    ]
    # service.yml has no run from before the pause; the step says so instead of guessing.
    assert "service.yml" in out["__stderr__"]


PAUSED_TITLE = "CI is paused by the pr:pause-ci label"


def _check_run(run_id: int, name: str, title: str, app: str = "github-actions") -> dict[str, Any]:
    return {"id": run_id, "name": name, "app": {"slug": app}, "output": {"title": title}}


@pytest.mark.skipif(not HAS_BASH or shutil.which("jq") is None, reason="bash or jq missing")
def test_resume_retires_every_posted_pause_failure_before_the_reruns(tmp_path: Path) -> None:
    # #341: GitHub posts the pause's failing checks into a gate's check suite, and a re-run of that
    # suite copies them in after its jobs finish, so a copy would outrank the real result. Resume
    # renames each one (copies included) out of the required names, neutral, before re-running.
    runs = {
        "__check_runs__": [
            _check_run(1, "acceptance", PAUSED_TITLE),
            _check_run(2, "acceptance", PAUSED_TITLE),  # a copy made by an earlier re-run
            _check_run(3, "docs-build", PAUSED_TITLE),
            _check_run(4, "acceptance", "Tests passed"),  # a real result stays untouched
            _check_run(5, "service-gate", PAUSED_TITLE, app="someone-else"),
            _check_run(6, "suite", PAUSED_TITLE),  # not a required gate
        ],
        "acceptance.yml": [{"databaseId": 10, "createdAt": "2026-11-01T09:00:00Z"}],
    }
    bindir = _fake_gh(tmp_path, runs, "2026-11-01T10:00:00Z")
    env = {
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "REPO": "open-kitty/spec-kitty-events",
        "HEAD_SHA": "a" * 40,
        "PR_NUMBER": "178",
    }
    for step in _load(PAUSE)["jobs"]["resume"]["steps"]:
        out = _run_step(step, env, tmp_path, tmp_path)
        assert out["__rc__"] == "0", out["__stderr__"]
    assert (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines() == [
        "patch 1 name=pr:pause-ci (resumed): acceptance conclusion=neutral",
        "patch 2 name=pr:pause-ci (resumed): acceptance conclusion=neutral",
        "patch 3 name=pr:pause-ci (resumed): docs-build conclusion=neutral",
        "rerun 10",
    ]


def test_resume_covers_exactly_the_gate_workflows() -> None:
    script = _load(PAUSE)["jobs"]["resume"]["steps"][-1]["run"]
    listed = re.search(r"for wf in ([^;]+);", script)
    assert listed and listed.group(1).split() == GATE_WORKFLOWS
