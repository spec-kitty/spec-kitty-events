"""Static checks of the service CI and the service-v* release line (ADR 0003, mission WP04).

The asset contract is the table in ADR 0003 (its durable home); the assets script must produce
exactly that set, deterministically.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
SERVICE = WORKFLOWS / "service.yml"
RELEASE = WORKFLOWS / "service-release.yml"
PACKAGE_RELEASE = WORKFLOWS / "publish-release.yml"
SCRIPT = ROOT / "scripts" / "release" / "service-release-assets.sh"
ADR = ROOT / "docs" / "adr" / "0003-gradle-build-and-service-release-line.md"

SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
# No macos-arm64: operator decision of 2026-12-18 (open-kitty/wayfinder#81, option C; ADR-0009).
TARGETS = ["linux-x64", "linux-arm64", "windows-x64"]
SERVICE_JOBS = [
    "contract-bundle",
    "native",
    "native-command-cli",
    "lock-interop",
    "write-core-parity",
    "nightly-corpus",
]
DEPLOYABLES = ["mission-status-api", "command-cli"]


def _has_gnu_tar() -> bool:
    if shutil.which("tar") is None:
        return False
    return "GNU" in subprocess.run(["tar", "--version"], capture_output=True, text=True).stdout


needs_tools = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("sha256sum") is None or not _has_gnu_tar(),
    reason="the assets script needs bash, GNU tar and sha256sum",
)


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _on(workflow: dict) -> dict:
    # PyYAML (YAML 1.1) reads the bare key `on` as True.
    return workflow.get("on", workflow.get(True))


def _uses(node: object) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "uses" and isinstance(value, str):
                found.append(value)
            else:
                found.extend(_uses(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_uses(item))
    return found


@pytest.mark.parametrize("path", [SERVICE, RELEASE], ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_full_commit_sha(path: Path) -> None:
    uses = _uses(_load(path)["jobs"])
    assert uses
    for ref in uses:
        if ref.startswith("./"):
            continue  # a local reusable workflow
        assert SHA_PIN.match(ref), f"{path.name}: {ref} is not pinned to a 40-hex commit SHA"


@pytest.mark.parametrize("path", [SERVICE, RELEASE], ids=lambda p: p.name)
def test_every_pin_carries_a_version_comment(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.search(r"uses: [^.\s][^@\s]*@", line):
            assert re.search(r"@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line


@pytest.mark.parametrize("path", [SERVICE, RELEASE], ids=lambda p: p.name)
def test_workflow_token_is_read_only_by_default(path: Path) -> None:
    assert _load(path)["permissions"] == {"contents": "read"}


def test_only_the_publish_job_can_write() -> None:
    jobs = _load(RELEASE)["jobs"]
    writers = {name for name, job in jobs.items() if "permissions" in job}
    assert writers == {"publish"}
    assert jobs["publish"]["permissions"] == {
        "contents": "write",
        "id-token": "write",
        "attestations": "write",
    }
    assert jobs["publish"]["if"] == "github.event_name == 'push'"


def test_publish_runs_in_the_protected_release_environment() -> None:
    # #152: the environment carries the required reviewers and the service-v* tag policy, so the
    # write token is only issued after a reviewer approves the run.
    jobs = _load(RELEASE)["jobs"]
    assert jobs["publish"]["environment"] == "service-release"
    assert all("environment" not in job for name, job in jobs.items() if name != "publish")


def test_release_triggers_only_on_service_tags() -> None:
    on = _on(_load(RELEASE))
    assert set(on) == {"push", "workflow_dispatch"}
    assert on["push"] == {"tags": ["service-v*"]}


def test_package_release_tags_do_not_match_service_tags() -> None:
    # GitHub's tag filter is a glob anchored at the start of the ref name, so publish-release's `v*`
    # does not match service-v1.0.0; fnmatch has the same anchoring for these patterns.
    tags = _on(_load(PACKAGE_RELEASE))["push"]["tags"]
    assert tags
    for pattern in tags:
        assert not fnmatch.fnmatchcase("service-v1.0.0", pattern), pattern
    assert fnmatch.fnmatchcase("service-v1.0.0", "service-v*")
    assert not fnmatch.fnmatchcase("v11.3.0", "service-v*")


def test_service_jobs_are_guarded_by_detect() -> None:
    jobs = _load(SERVICE)["jobs"]
    for name in SERVICE_JOBS:
        needs = jobs[name]["needs"]
        assert "detect" in ([needs] if isinstance(needs, str) else needs), name
        assert "needs.detect.outputs.service == 'true'" in jobs[name]["if"], name
    # The binding's build runs today, without the guard.
    assert "needs.detect.outputs.service == 'true'" not in jobs["gradle"]["if"]


def test_gradle_job_runs_the_aggregate_verify_on_jdk_25() -> None:
    steps = _load(SERVICE)["jobs"]["gradle"]["steps"]
    java = next(s for s in steps if s.get("uses", "").startswith("actions/setup-java@"))
    assert java["with"] == {"distribution": "temurin", "java-version": "25.0.5"}
    assert any(s.get("run") == "./gradlew --no-daemon verifyAll" for s in steps)


def test_gradle_job_survives_the_skipped_contract_bundle() -> None:
    # Before cutover contract-bundle is skipped; without a status function GitHub ANDs an implicit
    # success() into `if:` and would skip the one job that runs today.
    condition = _load(SERVICE)["jobs"]["gradle"]["if"]
    assert "!cancelled()" in condition
    assert "needs.contract-bundle.result != 'failure'" in condition


def test_lock_interop_keeps_the_macos_leg() -> None:
    # With no macos-arm64 native (wayfinder#81 option C), this JVM leg is the only run of the write
    # service's macOS lock path (FlockLedgerLock's Darwin constants) against core's fcntl.flock.
    job = _load(SERVICE)["jobs"]["lock-interop"]
    runners = {leg["os"]: leg["runner"] for leg in job["strategy"]["matrix"]["include"]}
    assert runners.get("macos", "").startswith("macos-")
    steps = job["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    assert "*StatusLogInteropTest" in runs
    # Non-vacuous: the test runs only with the Python peer set, and a missing result fails the job.
    run_step = next(s for s in steps if "*StatusLogInteropTest" in s.get("run", ""))
    assert run_step["env"]["SPEC_KITTY_LOCK_INTEROP_PYTHON"]
    guard = next(s for s in steps if s.get("name") == "Require the status-log interop result")
    assert "status-log-interop" in guard["run"] and "exit 1" in guard["run"]


def test_jar_journey_qualifies_the_macos_jar_per_change_and_at_release() -> None:
    # The supported macOS journey is the jar on Java 25 (ADR-0009). Option B (#359): it runs on a
    # PR that touches the macOS-sensitive surface and in every release run (release-version set),
    # which it gates since it runs no core code; not on a main push.
    job = _load(SERVICE)["jobs"]["jar-journey"]
    assert job["runs-on"].startswith("macos-")
    condition = job["if"]
    assert "inputs.release-version != ''" in condition
    assert (
        "github.event_name == 'pull_request' && needs.detect.outputs.macos-journey == 'true'"
        in condition
    )
    assert "github.event_name == 'workflow_dispatch'" in condition
    assert "'push'" not in condition
    steps = job["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    assert ":command-cli:processTest" in runs
    assert "native-tag-floor --junit-dir service/command-cli/build/test-results/processTest" in runs
    assert ":mission-status-api:nativeSmoke" in runs and "java -jar" in runs
    # On macOS the case-insensitivity test must run, not skip.
    process = next(s for s in steps if ":command-cli:processTest" in s.get("run", ""))
    assert process["env"]["SPEC_KITTY_EXPECT_CASE_INSENSITIVE_FS"] == "true"
    assert (
        _load(SERVICE)["jobs"]["detect"]["outputs"]["macos-journey"]
        == "${{ steps.changes.outputs.macos }}"
    )


def _macos_pattern() -> str:
    import re

    steps = _load(SERVICE)["jobs"]["detect"]["steps"]
    script = next(s for s in steps if s.get("id") == "changes")["run"]
    match = re.search(r"MACOS_PATHS='([^']+)'", script)
    assert match, "detect's changes step defines MACOS_PATHS"
    return match.group(1)


@pytest.mark.parametrize(
    ("path", "sensitive"),
    [
        (
            "service/command-cli/src/main/java/org/speckitty/commandcli/config/ProcessShutdown.java",
            True,
        ),
        (
            "service/event-log/src/main/java/org/speckitty/missionstatus/adapter/out/ledger/FlockLedgerLock.java",
            True,
        ),
        (
            "service/src/main/java/org/speckitty/missionstatus/adapter/out/filesystem/Allowlist.java",
            True,
        ),
        (
            "service/command-cli/src/test/java/org/speckitty/commandcli/process/WriteProcessTest.java",
            True,
        ),
        ("service/src/test/resources/nativesmoke/requests.json", True),
        ("gradle/libs.versions.toml", True),
        ("build-logic/src/main/kotlin/events.service.gradle.kts", True),
        ("service/command-cli/build.gradle.kts", True),
        (".github/workflows/service.yml", True),
        (
            "service/command-cli/src/test/java/org/speckitty/commandcli/domain/authority/TransitionFoldTest.java",
            False,
        ),
        ("contracts/mission-status/openapi.yaml", False),
        ("docs/adr/0009-macos-runs-the-service-jars.md", False),
        ("src/spec_kitty_events/status.py", False),
    ],
)
def test_the_macos_sensitive_surface(path: str, sensitive: bool) -> None:
    # grep -E and Python's re agree on this pattern's syntax (anchors, alternation, groups, \.).
    import re

    assert bool(re.search(_macos_pattern(), path)) is sensitive


def test_release_runs_execute_no_core_code() -> None:
    # Both jobs run core's Python at the pinned SHA; a release run must not, so a compromised
    # peer cannot touch the artifacts the release attests.
    jobs = _load(SERVICE)["jobs"]
    for name in ("lock-interop", "write-core-parity"):
        assert "inputs.release-version == ''" in jobs[name]["if"]


def test_write_core_parity_checks_oracles_with_core_python() -> None:
    job = _load(SERVICE)["jobs"]["write-core-parity"]
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["timeout-minutes"] == 30
    assert "github.event_name != 'schedule'" in job["if"]
    # pipefail keeps tee from hiding a generator's non-zero exit status.
    assert job["defaults"]["run"]["shell"] == "bash"

    checkouts = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    assert len(checkouts) == 2
    assert all(s["with"]["persist-credentials"] is False for s in checkouts)
    runs = [s.get("run", "") for s in job["steps"]]
    # The oracles refuse any interpreter but core's own (.python-version), and the job-wide UV_PYTHON
    # from setup-uv would otherwise pick 3.12 for core's venv (#230, 7ae9dde9).
    core_pin = 'UV_PYTHON="$(cat .python-version)"'
    core_sync = [
        s
        for s in job["steps"]
        if s.get("working-directory") == "core" and "uv sync" in s.get("run", "")
    ]
    assert len(core_sync) == 1
    assert core_sync[0]["run"].startswith(f"{core_pin} uv sync")
    sync_packs = [s for s in job["steps"] if "sync_packs.py" in s.get("run", "")]
    assert len(sync_packs) == 1
    assert sync_packs[0]["run"].index(core_pin) < sync_packs[0]["run"].index("uv run")
    commands = [
        'SPEC_KITTY_CORE_CHECKOUT="$GITHUB_WORKSPACE/core" core/.venv/bin/python '
        "scripts/conformance/generate_status_append.py --check",
        'SPEC_KITTY_CORE_CHECKOUT="$GITHUB_WORKSPACE/core" core/.venv/bin/python '
        "scripts/conformance/generate_transition_parity.py --check",
        'SPEC_KITTY_CORE_CHECKOUT="$GITHUB_WORKSPACE/core" core/.venv/bin/python '
        "scripts/conformance/extract_ack_bytes.py --check",
        "core/.venv/bin/python scripts/conformance/generate_fromisoformat_vectors.py --check",
    ]
    for command in commands:
        assert any(command in run and 'tee -a "$GITHUB_STEP_SUMMARY"' in run for run in runs)


def test_release_runs_restore_no_gradle_cache() -> None:
    jobs = _load(SERVICE)["jobs"]
    gradle_steps = [
        step
        for job in jobs.values()
        for step in job.get("steps", [])
        if step.get("uses", "").startswith("gradle/actions/setup-gradle@")
    ]
    assert gradle_steps
    for step in gradle_steps:
        assert step["with"]["cache-disabled"] == "${{ inputs.release-version != '' }}"


def test_publish_uploads_only_the_listed_assets() -> None:
    publish = _load(RELEASE)["jobs"]["publish"]
    script = "\n".join(step.get("run", "") for step in publish["steps"])
    assert "dist/*" not in script
    assert "awk '{print $2}' dist/SHA256SUMS" in script
    assert "--signer-workflow" in script


def test_gate_needs_every_job_and_tolerates_skips() -> None:
    jobs = _load(SERVICE)["jobs"]
    gate = jobs["service-gate"]
    assert gate["if"] == "always()"
    assert set(gate["needs"]) == set(jobs) - {"service-gate"}
    script = gate["steps"][0]["run"]
    assert "success|skipped" in script


RELEASE_TARGETS = {
    ("linux-x64", "ubuntu-24.04", ""),
    ("linux-arm64", "ubuntu-24.04-arm", ""),
    ("windows-x64", "windows-2025", ".exe"),
}


def _native_targets(event: str, tmp_path: Path) -> set[tuple[str, str, str]]:
    """Run detect's "Choose the native targets" step for ``event``; the matrix it outputs."""
    import json

    steps = _load(SERVICE)["jobs"]["detect"]["steps"]
    step = next(s for s in steps if s.get("name") == "Choose the native targets")
    out = tmp_path / "github_output"
    out.write_text("", encoding="utf-8")
    script = tmp_path / "step.sh"
    script.write_text(step["run"], encoding="utf-8")
    env = {
        **os.environ,
        "EVENT": event,
        "GITHUB_OUTPUT": str(out),
        "GITHUB_STEP_SUMMARY": os.devnull,
    }
    subprocess.run(["bash", "--noprofile", "--norc", "-e", str(script)], env=env, check=True)
    line = next(
        ln
        for ln in out.read_text(encoding="utf-8").splitlines()
        if ln.startswith("native-targets=")
    )
    return {(i["target"], i["runner"], i["exe"]) for i in json.loads(line.split("=", 1)[1])}


@pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("jq") is None, reason="bash or jq missing"
)
@pytest.mark.parametrize("event", ["push", "workflow_dispatch", "schedule"])
def test_native_legs_cover_the_release_targets_outside_pull_requests(
    event: str, tmp_path: Path
) -> None:
    # The main push after a merge, a dispatch and the service-release call (its event is the tag
    # push) build every release target, so a release stays gated on every platform (#341).
    assert _native_targets(event, tmp_path) == RELEASE_TARGETS


@pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("jq") is None, reason="bash or jq missing"
)
def test_a_pull_request_builds_the_native_legs_on_linux_x64_only(tmp_path: Path) -> None:
    # Captain's ruling of 2026-12-17 (#341): platform-specific native regressions are caught on
    # main after the merge; the PR keeps one native leg so the image itself is still checked.
    assert _native_targets("pull_request", tmp_path) == {("linux-x64", "ubuntu-24.04", "")}


def test_both_native_jobs_take_their_matrix_from_detect() -> None:
    jobs = _load(SERVICE)["jobs"]
    assert jobs["detect"]["outputs"]["native-targets"] == (
        "${{ steps.targets.outputs.native-targets }}"
    )
    for name in ("native", "native-command-cli"):
        assert jobs[name]["strategy"]["matrix"]["include"] == (
            "${{ fromJSON(needs.detect.outputs.native-targets) }}"
        ), name
        assert "detect" in jobs[name]["needs"], name


def test_native_legs_enforce_the_tagged_test_floor() -> None:
    # Core's native-tag-floor gate: a native leg that executed no tagged test must not read as green.
    steps = _load(SERVICE)["jobs"]["native"]["steps"]
    floors = [s for s in steps if "native-tag-floor" in s.get("run", "")]
    assert len(floors) == 2  # python3 on Linux and macOS, python on Windows
    for step in floors:
        assert "scripts/ci/mission_status_gate_checks.py native-tag-floor" in step["run"]
        assert "--junit-dir service/build/test-results/test-native --floor 3" in step["run"]
        # the gate must stay free to fail its leg, never silently continue
        assert "continue-on-error" not in step
    # the two legs are mutually exclusive on OS, so every native runner is gated exactly once
    assert {s["if"] for s in floors} == {
        "${{ !cancelled() && runner.os != 'Windows' }}",
        "${{ !cancelled() && runner.os == 'Windows' }}",
    }
    assert (ROOT / "scripts/ci/mission_status_gate_checks.py").is_file()


def test_native_uploads_the_reachability_metadata_for_review() -> None:
    steps = _load(SERVICE)["jobs"]["native"]["steps"]
    uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
    metadata = [
        s for s in uploads if s["with"]["name"] == "reachability-metadata-${{ matrix.target }}"
    ]
    assert len(metadata) == 1
    step = metadata[0]
    assert step["with"]["if-no-files-found"] == "warn"
    paths = step["with"]["path"].split()
    assert "service/build/generated/aotResources/META-INF/native-image" in paths
    assert "service/build/generated/aotTestResources/META-INF/native-image" in paths


def test_release_calls_the_service_build_with_the_version() -> None:
    jobs = _load(RELEASE)["jobs"]
    assert jobs["build"]["uses"] == "./.github/workflows/service.yml"
    assert jobs["build"]["with"] == {"release-version": "${{ needs.gate.outputs.ver }}"}
    assert "workflow_call" in _on(_load(SERVICE))
    gate = "\n".join(s.get("run", "") for s in jobs["gate"]["steps"])
    assert "service-v* releases need the events-domain service tree" in gate
    assert 'git merge-base --is-ancestor "$GITHUB_SHA" origin/main' in gate


# --- the asset contract ---------------------------------------------------------------------------


def _adr_assets(ver: str) -> list[str]:
    """The backticked asset names of the ADR 0003 'Release assets' table, for <ver>."""
    section = ADR.read_text(encoding="utf-8").split("### Release assets", 1)[1]
    names = re.findall(r"^\| `([^`]+)` \|", section, flags=re.MULTILINE)
    assert names, "no asset table found in ADR 0003"
    return [n.replace("<ver>", ver) for n in names]


def _expected_files(ver: str) -> set[str]:
    rows = _adr_assets(ver)
    assert "<asset>.sha256" in rows and "SHA256SUMS" in rows
    assets = [r for r in rows if r not in {"<asset>.sha256", "SHA256SUMS"}]
    return set(assets) | {f"{a}.sha256" for a in assets} | {"SHA256SUMS"}


@needs_tools
def test_script_asset_list_equals_the_adr_table() -> None:
    listed = subprocess.run(
        [str(SCRIPT), "--list-assets", "1.2.3-rc.1"], capture_output=True, text=True, check=True
    ).stdout.split()
    adr = [r for r in _adr_assets("1.2.3-rc.1") if r not in {"<asset>.sha256", "SHA256SUMS"}]
    assert sorted(listed) == sorted(adr)


def _fake_tree(base: Path, ver: str) -> tuple[Path, Path, Path]:
    repo = base / "repo"
    tools = repo / "contracts" / "tools"
    tools.mkdir(parents=True)
    for name in ("bundle.py", "contract_resolver.py"):
        (tools / name).write_text(f"# {name}\n")
    (tools / "pins.json").write_text("{}\n")
    (tools / "enum_pins.json").write_text("{}\n")
    (tools / "fixtures").mkdir()
    (tools / "fixtures" / "not-shipped.json").write_text("{}\n")
    svc = repo / "service"
    files = {
        "src/test/resources/conformance/case-a/golden/project.json": "{}",
        "src/test/resources/conformance/case-a/kitty-specs/m/meta.json": "{}",
        "src/test/resources/artifact-conformance/cases.json": "[]",
        "src/test/resources/artifact-conformance/golden.json": "[]",
        "src/test/resources/nativesmoke/requests.json": "[]",
        "src/main/resources/leak-patterns.json": "[]",
        "event-log/src/test/resources/torn-tail/repair-cases.json": "[]",
    }
    for rel, text in files.items():
        (svc / rel).parent.mkdir(parents=True, exist_ok=True)
        (svc / rel).write_text(text + "\n")
    bundle_out = base / "bundle-out"
    for module in ("mission-status", "mission-write"):
        (bundle_out / "bundle" / module).mkdir(parents=True)
        (bundle_out / "bundle" / module / "openapi.yaml").write_text(f"openapi: 3.1.0 # {module}\n")
    natives = base / "natives"
    natives.mkdir()
    for deployable in DEPLOYABLES:
        for target in TARGETS:
            exe = ".exe" if target == "windows-x64" else ""
            (natives / f"{deployable}-{ver}-{target}{exe}").write_bytes(
                f"{deployable} {target}".encode()
            )
        (natives / f"{deployable}-{ver}.jar").write_bytes(f"{deployable} jar".encode())
    return repo, bundle_out, natives


def _run(repo: Path, bundle_out: Path, natives: Path, tag: str, out: Path) -> dict[str, str]:
    env = {
        **os.environ,
        "REPO_ROOT": str(repo),
        "BUNDLE_OUT": str(bundle_out),
        "SOURCE_DATE_EPOCH": "1761696000",
    }
    subprocess.run([str(SCRIPT), tag, str(out), str(natives)], env=env, check=True)
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}


@needs_tools
def test_script_builds_exactly_the_contract_set_deterministically(tmp_path: Path) -> None:
    ver = "0.1.0-rc.1"
    repo, bundle_out, natives = _fake_tree(tmp_path, ver)
    first = _run(repo, bundle_out, natives, f"service-v{ver}", tmp_path / "out1")
    # Touch every input: the mtimes must not reach the tarballs.
    for path in [*repo.rglob("*"), *bundle_out.rglob("*")]:
        os.utime(path, (1, 1))
    second = _run(repo, bundle_out, natives, f"service-v{ver}", tmp_path / "out2")
    assert set(first) == _expected_files(ver)
    assert first == second
    sums = (tmp_path / "out1" / "SHA256SUMS").read_text().splitlines()
    assert [line.split("  ", 1)[1] for line in sums] == sorted(
        n for n in first if not n.endswith(".sha256") and n != "SHA256SUMS"
    )
    tools = subprocess.run(
        ["tar", "-tzf", str(tmp_path / "out1" / f"contract-tools-{ver}.tar.gz")],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert "contracts/tools/fixtures/not-shipped.json" not in tools
    assert "contracts/tools/pins.json" in tools


@needs_tools
@pytest.mark.parametrize("tag", ["v1.0.0", "service-v1.0", "service-v1.0.0+build", "service-v1"])
def test_script_refuses_a_tag_outside_the_service_line(tmp_path: Path, tag: str) -> None:
    repo, bundle_out, natives = _fake_tree(tmp_path, "1.0.0")
    with pytest.raises(subprocess.CalledProcessError):
        _run(repo, bundle_out, natives, tag, tmp_path / "out")


@needs_tools
def test_script_refuses_a_missing_native(tmp_path: Path) -> None:
    repo, bundle_out, natives = _fake_tree(tmp_path, "1.0.0")
    (natives / "mission-status-api-1.0.0-linux-arm64").unlink()
    with pytest.raises(subprocess.CalledProcessError):
        _run(repo, bundle_out, natives, "service-v1.0.0", tmp_path / "out")


@needs_tools
@pytest.mark.parametrize(
    "missing",
    ["command-cli-1.0.0-windows-x64.exe", "command-cli-1.0.0-linux-arm64", "command-cli-1.0.0.jar"],
)
def test_script_refuses_a_missing_write_service_asset(tmp_path: Path, missing: str) -> None:
    repo, bundle_out, natives = _fake_tree(tmp_path, "1.0.0")
    (natives / missing).unlink()
    with pytest.raises(subprocess.CalledProcessError):
        _run(repo, bundle_out, natives, "service-v1.0.0", tmp_path / "out")


@needs_tools
def test_the_write_service_ships_three_natives_and_a_jar() -> None:
    # core pins the write service by the asset prefix command-cli (core src/kernel/service_pin.py)
    listed = subprocess.run(
        [str(SCRIPT), "--list-assets", "0.2.0"], capture_output=True, text=True, check=True
    ).stdout.split()
    assert sorted(n for n in listed if n.startswith("command-cli-")) == sorted(
        [
            "command-cli-0.2.0-linux-x64",
            "command-cli-0.2.0-linux-arm64",
            "command-cli-0.2.0-windows-x64.exe",
            "command-cli-0.2.0.jar",
        ]
    )


def test_command_cli_native_legs_never_fail_fast() -> None:
    assert _load(SERVICE)["jobs"]["native-command-cli"]["strategy"]["fail-fast"] is False


def test_command_cli_native_legs_test_smoke_and_upload_for_the_release() -> None:
    steps = _load(SERVICE)["jobs"]["native-command-cli"]["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    assert ":command-cli:nativeCompile :command-cli:nativeTest" in runs
    assert ":command-cli:nativeSmoke" in runs
    assert "-PnativeBinary=" in runs
    assert "-PreleaseVersion=$SERVICE_VERSION" in runs
    floors = [s for s in steps if "native-tag-floor" in s.get("run", "")]
    assert len(floors) == 1
    assert "--junit-dir service/command-cli/build/test-results/test-native" in floors[0]["run"]
    assert "continue-on-error" not in floors[0]
    assert 'name="command-cli-${SERVICE_VERSION}-${{ matrix.target }}${{ matrix.exe }}"' in runs
    uploads = [
        s["with"]["name"] for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")
    ]
    binary = "native-command-cli-${{ matrix.target }}"
    assert binary in uploads
    # service-release.yml collects the natives with the native-* pattern
    assemble = _load(RELEASE)["jobs"]["assemble"]["steps"]
    patterns = [s["with"]["pattern"] for s in assemble if "pattern" in s.get("with", {})]
    assert any(fnmatch.fnmatch(binary, pattern) for pattern in patterns)


def test_gradle_job_builds_both_jvm_fallback_jars() -> None:
    steps = _load(SERVICE)["jobs"]["gradle"]["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    assert ':command-cli:bootJar "-PreleaseVersion=$ver"' in runs
    assert '"$RUNNER_TEMP/service-jar/command-cli-${ver}.jar"' in runs
    assert '"$RUNNER_TEMP/service-jar/mission-status-api-${ver}.jar"' in runs


@pytest.mark.skipif(shutil.which("actionlint") is None, reason="actionlint is not installed")
def test_actionlint_accepts_both_workflows() -> None:
    subprocess.run(["actionlint", str(SERVICE), str(RELEASE)], check=True)
