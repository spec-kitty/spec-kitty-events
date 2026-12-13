"""Unit tests for status state model contracts."""

import uuid
from datetime import datetime, timezone, timedelta

import pydantic
import pytest
from ulid import ULID

from spec_kitty_events import (
    DoneEvidence,
    Event,
    ExecutionMode,
    ForceMetadata,
    Lane,
    RepoEvidence,
    ReviewVerdict,
    StatusTransitionPayload,
    TransitionError,
    TransitionValidationResult,
    VerificationEntry,
    dedup_events,
    normalize_lane,
    reduce_status_events,
    status_event_sort_key,
    validate_transition,
    DISPLAY_LANES,
    LANE_ALIASES,
    NON_DISPLAY_LANES,
    TERMINAL_LANES,
    WP_STATUS_CHANGED,
    SpecKittyEventsError,
    ValidationError,
)
from spec_kitty_events.status import (
    _ALLOWED_TRANSITIONS,
    _REVIEW_REJECTION_FAMILY,
    _is_review_rejection_pair,
)


# ---------------------------------------------------------------------------
# Fixtures / shared data
# ---------------------------------------------------------------------------

VALID_REPO_EVIDENCE: dict = {
    "repo": "org/my-repo",
    "branch": "feat/branch",
    "commit": "abc123def",
}

VALID_REVIEW_VERDICT: dict = {
    "reviewer": "alice",
    "verdict": "approved",
}

VALID_DONE_EVIDENCE: dict = {
    "repos": [VALID_REPO_EVIDENCE],
    "review": VALID_REVIEW_VERDICT,
}

VALID_TRANSITION_DATA: dict = {
    "mission_slug": "003-status",
    "wp_id": "WP01",
    "from_lane": "planned",
    "to_lane": "claimed",
    "actor": "agent-1",
    "execution_mode": "worktree",
}


# ---------------------------------------------------------------------------
# Lane enum
# ---------------------------------------------------------------------------


class TestLane:
    """Test Lane enum members and string behavior."""

    def test_planned_value(self) -> None:
        assert Lane.PLANNED.value == "planned"

    def test_claimed_value(self) -> None:
        assert Lane.CLAIMED.value == "claimed"

    def test_in_progress_value(self) -> None:
        assert Lane.IN_PROGRESS.value == "in_progress"

    def test_for_review_value(self) -> None:
        assert Lane.FOR_REVIEW.value == "for_review"

    def test_approved_value(self) -> None:
        assert Lane.APPROVED.value == "approved"

    def test_done_value(self) -> None:
        assert Lane.DONE.value == "done"

    def test_blocked_value(self) -> None:
        assert Lane.BLOCKED.value == "blocked"

    def test_canceled_value(self) -> None:
        assert Lane.CANCELED.value == "canceled"

    def test_in_review_value(self) -> None:
        assert Lane.IN_REVIEW.value == "in_review"

    def test_all_members(self) -> None:
        # IN_REVIEW was added to the canonical vocabulary in mission
        # teamspace-event-contract-foundation-01KQHDE4 (WP01).
        # GENESIS (non-display pre-finalize origin lane) was added in the 6.0.0
        # major release (mission wp-lane-state-machine-fsm-01KTGZAZ, WP04).
        assert len(Lane) == 10
        assert Lane.GENESIS.value == "genesis"

    def test_string_equality(self) -> None:
        assert Lane.PLANNED == "planned"
        assert Lane.DONE == "done"

    def test_iteration_yields_all(self) -> None:
        values = [m.value for m in Lane]
        assert "genesis" in values
        assert "approved" in values
        assert "planned" in values
        assert "canceled" in values
        assert "in_review" in values
        assert len(values) == 10

    def test_from_value(self) -> None:
        assert Lane("planned") is Lane.PLANNED
        assert Lane("in_progress") is Lane.IN_PROGRESS

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValueError):
            Lane("nonexistent")


# ---------------------------------------------------------------------------
# ExecutionMode enum
# ---------------------------------------------------------------------------


class TestExecutionMode:
    """Test ExecutionMode enum members."""

    def test_worktree_value(self) -> None:
        assert ExecutionMode.WORKTREE.value == "worktree"

    def test_direct_repo_value(self) -> None:
        assert ExecutionMode.DIRECT_REPO.value == "direct_repo"

    def test_from_value(self) -> None:
        assert ExecutionMode("worktree") is ExecutionMode.WORKTREE
        assert ExecutionMode("direct_repo") is ExecutionMode.DIRECT_REPO

    def test_two_members(self) -> None:
        assert len(ExecutionMode) == 2


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


class TestConstants:
    """Test module-level constants."""

    def test_terminal_lanes_contains_done(self) -> None:
        assert Lane.DONE in TERMINAL_LANES

    def test_terminal_lanes_contains_canceled(self) -> None:
        assert Lane.CANCELED in TERMINAL_LANES

    def test_terminal_lanes_size(self) -> None:
        assert len(TERMINAL_LANES) == 2

    def test_lane_aliases_doing(self) -> None:
        assert LANE_ALIASES["doing"] is Lane.IN_PROGRESS

    def test_wp_status_changed(self) -> None:
        assert WP_STATUS_CHANGED == "WPStatusChanged"


# ---------------------------------------------------------------------------
# normalize_lane
# ---------------------------------------------------------------------------


class TestNormalizeLane:
    """Test normalize_lane function."""

    @pytest.mark.parametrize(
        "value",
        [
            "planned",
            "claimed",
            "in_progress",
            "for_review",
            "in_review",
            "approved",
            "done",
            "blocked",
            "canceled",
        ],
    )
    def test_canonical_values(self, value: str) -> None:
        result = normalize_lane(value)
        assert result.value == value

    def test_alias_doing_maps_to_in_progress(self) -> None:
        result = normalize_lane("doing")
        assert result is Lane.IN_PROGRESS

    def test_unknown_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="Unknown lane value"):
            normalize_lane("nonexistent")

    def test_error_is_spec_kitty_events_error_subclass(self) -> None:
        with pytest.raises(SpecKittyEventsError):
            normalize_lane("bogus")

    def test_empty_string_raises(self) -> None:
        with pytest.raises(ValidationError):
            normalize_lane("")


# ---------------------------------------------------------------------------
# RepoEvidence
# ---------------------------------------------------------------------------


class TestRepoEvidence:
    """Test RepoEvidence model."""

    def test_construction(self) -> None:
        r = RepoEvidence(**VALID_REPO_EVIDENCE)
        assert r.repo == "org/my-repo"
        assert r.branch == "feat/branch"
        assert r.commit == "abc123def"
        assert r.files_touched is None

    def test_frozen(self) -> None:
        r = RepoEvidence(**VALID_REPO_EVIDENCE)
        with pytest.raises(pydantic.ValidationError):
            r.repo = "changed"  # type: ignore[misc]

    def test_files_touched_optional(self) -> None:
        r = RepoEvidence(**VALID_REPO_EVIDENCE, files_touched=["a.py", "b.py"])
        assert r.files_touched == ["a.py", "b.py"]

    def test_empty_repo_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            RepoEvidence(repo="", branch="b", commit="c")

    def test_empty_branch_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            RepoEvidence(repo="r", branch="", commit="c")

    def test_empty_commit_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            RepoEvidence(repo="r", branch="b", commit="")

    def test_round_trip(self) -> None:
        r = RepoEvidence(**VALID_REPO_EVIDENCE, files_touched=["x.py"])
        dumped = r.model_dump()
        reconstructed = RepoEvidence.model_validate(dumped)
        assert reconstructed == r


# ---------------------------------------------------------------------------
# VerificationEntry
# ---------------------------------------------------------------------------


class TestVerificationEntry:
    """Test VerificationEntry model."""

    def test_construction(self) -> None:
        v = VerificationEntry(command="pytest", result="passed")
        assert v.command == "pytest"
        assert v.result == "passed"
        assert v.summary is None

    def test_frozen(self) -> None:
        v = VerificationEntry(command="pytest", result="passed")
        with pytest.raises(pydantic.ValidationError):
            v.command = "changed"  # type: ignore[misc]

    def test_optional_summary(self) -> None:
        v = VerificationEntry(command="pytest", result="ok", summary="All green")
        assert v.summary == "All green"

    def test_empty_command_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            VerificationEntry(command="", result="ok")

    def test_empty_result_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            VerificationEntry(command="pytest", result="")

    def test_round_trip(self) -> None:
        v = VerificationEntry(command="mypy", result="clean", summary="No errors")
        dumped = v.model_dump()
        reconstructed = VerificationEntry.model_validate(dumped)
        assert reconstructed == v


# ---------------------------------------------------------------------------
# ReviewVerdict
# ---------------------------------------------------------------------------


class TestReviewVerdict:
    """Test ReviewVerdict model."""

    def test_construction(self) -> None:
        r = ReviewVerdict(**VALID_REVIEW_VERDICT)
        assert r.reviewer == "alice"
        assert r.verdict == "approved"
        assert r.reference is None

    def test_frozen(self) -> None:
        r = ReviewVerdict(**VALID_REVIEW_VERDICT)
        with pytest.raises(pydantic.ValidationError):
            r.reviewer = "changed"  # type: ignore[misc]

    def test_optional_reference(self) -> None:
        r = ReviewVerdict(reviewer="bob", verdict="approved", reference="PR#42")
        assert r.reference == "PR#42"

    def test_empty_reviewer_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ReviewVerdict(reviewer="", verdict="ok")

    def test_empty_verdict_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ReviewVerdict(reviewer="alice", verdict="")

    def test_round_trip(self) -> None:
        r = ReviewVerdict(reviewer="alice", verdict="approved", reference="url")
        dumped = r.model_dump()
        reconstructed = ReviewVerdict.model_validate(dumped)
        assert reconstructed == r


# ---------------------------------------------------------------------------
# DoneEvidence
# ---------------------------------------------------------------------------


class TestDoneEvidence:
    """Test DoneEvidence model."""

    def test_construction(self) -> None:
        d = DoneEvidence(**VALID_DONE_EVIDENCE)
        assert len(d.repos) == 1
        assert d.repos[0].repo == "org/my-repo"
        assert d.verification == []
        assert d.review.reviewer == "alice"

    def test_repos_required_nonempty(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            DoneEvidence(repos=[], review=VALID_REVIEW_VERDICT)

    def test_verification_defaults_empty(self) -> None:
        d = DoneEvidence(**VALID_DONE_EVIDENCE)
        assert d.verification == []

    def test_verification_with_entries(self) -> None:
        d = DoneEvidence(
            repos=[VALID_REPO_EVIDENCE],
            verification=[{"command": "pytest", "result": "ok"}],
            review=VALID_REVIEW_VERDICT,
        )
        assert len(d.verification) == 1

    def test_round_trip(self) -> None:
        d = DoneEvidence(
            repos=[VALID_REPO_EVIDENCE],
            verification=[{"command": "pytest", "result": "ok"}],
            review=VALID_REVIEW_VERDICT,
        )
        dumped = d.model_dump()
        reconstructed = DoneEvidence.model_validate(dumped)
        assert reconstructed == d


# ---------------------------------------------------------------------------
# ForceMetadata
# ---------------------------------------------------------------------------


class TestForceMetadata:
    """Test ForceMetadata model."""

    def test_construction(self) -> None:
        f = ForceMetadata(actor="admin", reason="emergency fix")
        assert f.force is True
        assert f.actor == "admin"
        assert f.reason == "emergency fix"

    def test_actor_required_nonempty(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ForceMetadata(actor="", reason="reason")

    def test_reason_required_nonempty(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ForceMetadata(actor="admin", reason="")

    def test_frozen(self) -> None:
        f = ForceMetadata(actor="admin", reason="reason")
        with pytest.raises(pydantic.ValidationError):
            f.actor = "changed"  # type: ignore[misc]

    def test_force_must_be_true(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ForceMetadata(force=False, actor="admin", reason="reason")


# ---------------------------------------------------------------------------
# StatusTransitionPayload
# ---------------------------------------------------------------------------


class TestStatusTransitionPayload:
    """Test StatusTransitionPayload model."""

    def test_basic_construction(self) -> None:
        p = StatusTransitionPayload(**VALID_TRANSITION_DATA)
        assert p.mission_slug == "003-status"
        assert p.wp_id == "WP01"
        assert p.from_lane is Lane.PLANNED
        assert p.to_lane is Lane.CLAIMED
        assert p.actor == "agent-1"
        assert p.force is False
        assert p.reason is None
        assert p.execution_mode is ExecutionMode.WORKTREE
        assert p.review_ref is None
        assert p.evidence is None

    def test_alias_normalization_from_lane(self) -> None:
        data = {**VALID_TRANSITION_DATA, "from_lane": "doing"}
        p = StatusTransitionPayload(**data)
        assert p.from_lane is Lane.IN_PROGRESS

    def test_alias_normalization_to_lane(self) -> None:
        data = {**VALID_TRANSITION_DATA, "to_lane": "doing"}
        p = StatusTransitionPayload(**data)
        assert p.to_lane is Lane.IN_PROGRESS

    def test_from_lane_none_is_valid(self) -> None:
        data = {**VALID_TRANSITION_DATA, "from_lane": None}
        p = StatusTransitionPayload(**data)
        assert p.from_lane is None

    def test_force_requires_reason(self) -> None:
        data = {**VALID_TRANSITION_DATA, "force": True}
        with pytest.raises(pydantic.ValidationError, match="force=True requires"):
            StatusTransitionPayload(**data)

    def test_force_with_reason_valid(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "force": True,
            "reason": "emergency rollback",
        }
        p = StatusTransitionPayload(**data)
        assert p.force is True
        assert p.reason == "emergency rollback"

    def test_force_with_empty_reason_rejected(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "force": True,
            "reason": "  ",
        }
        with pytest.raises(pydantic.ValidationError, match="force=True requires"):
            StatusTransitionPayload(**data)

    def test_done_requires_evidence(self) -> None:
        data = {**VALID_TRANSITION_DATA, "to_lane": "done"}
        with pytest.raises(pydantic.ValidationError, match="requires evidence"):
            StatusTransitionPayload(**data)

    def test_approved_requires_evidence(self) -> None:
        data = {**VALID_TRANSITION_DATA, "to_lane": "approved"}
        with pytest.raises(pydantic.ValidationError, match="requires evidence"):
            StatusTransitionPayload(**data)

    def test_approved_with_evidence_valid(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "to_lane": "approved",
            "evidence": VALID_DONE_EVIDENCE,
        }
        p = StatusTransitionPayload(**data)
        assert p.to_lane is Lane.APPROVED
        assert p.evidence is not None

    def test_done_with_evidence_valid(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "to_lane": "done",
            "evidence": VALID_DONE_EVIDENCE,
        }
        p = StatusTransitionPayload(**data)
        assert p.to_lane is Lane.DONE
        assert p.evidence is not None
        assert len(p.evidence.repos) == 1

    def test_forced_done_still_requires_evidence(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "to_lane": "done",
            "force": True,
            "reason": "override",
        }
        with pytest.raises(pydantic.ValidationError, match="requires evidence"):
            StatusTransitionPayload(**data)

    def test_forced_done_with_evidence_valid(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "to_lane": "done",
            "force": True,
            "reason": "override",
            "evidence": VALID_DONE_EVIDENCE,
        }
        p = StatusTransitionPayload(**data)
        assert p.force is True
        assert p.to_lane is Lane.DONE

    def test_round_trip(self) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "to_lane": "done",
            "evidence": VALID_DONE_EVIDENCE,
        }
        p = StatusTransitionPayload(**data)
        dumped = p.model_dump()
        reconstructed = StatusTransitionPayload.model_validate(dumped)
        assert reconstructed == p

    def test_frozen(self) -> None:
        p = StatusTransitionPayload(**VALID_TRANSITION_DATA)
        with pytest.raises(pydantic.ValidationError):
            p.actor = "changed"  # type: ignore[misc]

    def test_empty_mission_slug_rejected(self) -> None:
        data = {**VALID_TRANSITION_DATA, "mission_slug": ""}
        with pytest.raises(pydantic.ValidationError):
            StatusTransitionPayload(**data)

    def test_empty_wp_id_rejected(self) -> None:
        data = {**VALID_TRANSITION_DATA, "wp_id": ""}
        with pytest.raises(pydantic.ValidationError):
            StatusTransitionPayload(**data)

    def test_empty_actor_rejected(self) -> None:
        data = {**VALID_TRANSITION_DATA, "actor": ""}
        with pytest.raises(pydantic.ValidationError):
            StatusTransitionPayload(**data)


# ---------------------------------------------------------------------------
# TransitionError
# ---------------------------------------------------------------------------


class TestTransitionError:
    """Test TransitionError exception."""

    def test_construction_with_violations(self) -> None:
        err = TransitionError(violations=("rule-1 violated", "rule-2 violated"))
        assert err.violations == ("rule-1 violated", "rule-2 violated")
        assert "rule-1 violated" in str(err)
        assert "rule-2 violated" in str(err)
        assert "Invalid transition" in str(err)

    def test_is_spec_kitty_events_error(self) -> None:
        err = TransitionError(violations=("oops",))
        assert isinstance(err, SpecKittyEventsError)

    def test_single_violation(self) -> None:
        err = TransitionError(violations=("only-one",))
        assert err.violations == ("only-one",)
        assert "only-one" in str(err)


# ---------------------------------------------------------------------------
# Helpers for validation tests
# ---------------------------------------------------------------------------


def _make_payload(
    from_lane: Lane | None = Lane.PLANNED,
    to_lane: Lane = Lane.CLAIMED,
    force: bool = False,
    reason: str | None = None,
    review_ref: str | None = None,
    evidence: DoneEvidence | None = None,
) -> StatusTransitionPayload:
    return StatusTransitionPayload(
        mission_slug="test-feature",
        wp_id="WP01",
        from_lane=from_lane,
        to_lane=to_lane,
        actor="test-actor",
        force=force,
        reason=reason,
        execution_mode=ExecutionMode.WORKTREE,
        review_ref=review_ref,
        evidence=evidence,
    )


def _make_evidence() -> DoneEvidence:
    return DoneEvidence(
        repos=[RepoEvidence(repo="test", branch="main", commit="abc123")],
        verification=[],
        review=ReviewVerdict(reviewer="alice", verdict="approved"),
    )


class TestGenesisLane:
    """The genesis non-display origin lane (added in 6.0.0).

    An unseeded work-package derives as ``genesis`` until ``finalize-tasks``
    seeds it to ``planned``. ``genesis`` is producer-side only; the only legal
    edges out of it are ``genesis -> planned`` (the seed) and
    ``genesis -> canceled``.
    """

    def test_genesis_is_an_enum_member(self) -> None:
        assert Lane.GENESIS.value == "genesis"
        assert Lane("genesis") is Lane.GENESIS

    def test_genesis_is_not_terminal(self) -> None:
        assert Lane.GENESIS not in TERMINAL_LANES

    def test_genesis_is_classified_non_display(self) -> None:
        assert NON_DISPLAY_LANES == frozenset({Lane.GENESIS})
        assert Lane.GENESIS not in DISPLAY_LANES
        assert DISPLAY_LANES == tuple(lane for lane in Lane if lane is not Lane.GENESIS)

    def test_genesis_to_planned_is_valid(self) -> None:
        """The finalize-tasks seed is a first-class allowed transition."""
        result = validate_transition(_make_payload(from_lane=Lane.GENESIS, to_lane=Lane.PLANNED))
        assert result.valid is True, result.violations
        assert (Lane.GENESIS, Lane.PLANNED) in _ALLOWED_TRANSITIONS

    def test_genesis_to_canceled_is_valid(self) -> None:
        result = validate_transition(_make_payload(from_lane=Lane.GENESIS, to_lane=Lane.CANCELED))
        assert result.valid is True, result.violations

    def test_genesis_to_claimed_is_rejected(self) -> None:
        """Genesis may only be seeded to planned, never claimed directly."""
        result = validate_transition(_make_payload(from_lane=Lane.GENESIS, to_lane=Lane.CLAIMED))
        assert result.valid is False

    def test_transition_into_genesis_is_rejected(self) -> None:
        """No lane transitions *into* genesis; it is an origin-only state."""
        result = validate_transition(_make_payload(from_lane=Lane.PLANNED, to_lane=Lane.GENESIS))
        assert result.valid is False

    def test_genesis_maps_to_planned_in_sync_v1_and_v2(self) -> None:
        from spec_kitty_events.status import (
            SyncLaneV1,
            SyncLaneV2,
            canonical_to_sync_v1,
            canonical_to_sync_v2,
        )

        assert canonical_to_sync_v1(Lane.GENESIS) is SyncLaneV1.PLANNED
        assert canonical_to_sync_v2(Lane.GENESIS) is SyncLaneV2.PLANNED


# ---------------------------------------------------------------------------
# TransitionValidationResult
# ---------------------------------------------------------------------------


class TestTransitionValidationResult:
    """Test TransitionValidationResult dataclass."""

    def test_valid_result(self) -> None:
        r = TransitionValidationResult(valid=True)
        assert r.valid is True
        assert r.violations == ()

    def test_invalid_result_with_violations(self) -> None:
        r = TransitionValidationResult(valid=False, violations=("bad",))
        assert r.valid is False
        assert r.violations == ("bad",)

    def test_frozen(self) -> None:
        r = TransitionValidationResult(valid=True)
        with pytest.raises(AttributeError):
            r.valid = False  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Transition matrix — legal transitions
# ---------------------------------------------------------------------------


class TestTransitionMatrix:
    """Every legal transition should be accepted."""

    @pytest.mark.parametrize(
        "from_lane,to_lane,kwargs",
        [
            (None, Lane.PLANNED, {}),
            (Lane.PLANNED, Lane.CLAIMED, {}),
            (Lane.CLAIMED, Lane.IN_PROGRESS, {}),
            (Lane.IN_PROGRESS, Lane.FOR_REVIEW, {}),
            (
                Lane.IN_PROGRESS,
                Lane.APPROVED,
                {"evidence": None},
            ),
            (Lane.FOR_REVIEW, Lane.IN_REVIEW, {}),
            (
                Lane.IN_REVIEW,
                Lane.APPROVED,
                {"evidence": None},
            ),
            (
                Lane.IN_REVIEW,
                Lane.DONE,
                {"evidence": None},  # placeholder, replaced below
            ),
            (
                Lane.APPROVED,
                Lane.DONE,
                {"evidence": None},
            ),
            (
                Lane.IN_REVIEW,
                Lane.IN_PROGRESS,
                {"review_ref": "PR#42"},
            ),
            # for_review -> in_progress is not an unforced core edge (D4); forced it is valid.
            (
                Lane.FOR_REVIEW,
                Lane.IN_PROGRESS,
                {"review_ref": "PR#42", "force": True, "reason": "rework needed"},
            ),
            (
                Lane.FOR_REVIEW,
                Lane.PLANNED,
                {
                    "review_ref": "feedback://WP01",
                    "force": True,
                    "reason": "backward rewind: for_review -> planned",
                },
            ),
            (
                Lane.APPROVED,
                Lane.IN_PROGRESS,
                {"review_ref": "feedback://WP01"},
            ),
            (
                Lane.APPROVED,
                Lane.PLANNED,
                {
                    "review_ref": "feedback://WP01",
                    "force": True,
                    "reason": "backward rewind: approved -> planned",
                },
            ),
            (
                Lane.IN_PROGRESS,
                Lane.PLANNED,
                {"force": True, "reason": "Reassigning"},
            ),
            (Lane.BLOCKED, Lane.IN_PROGRESS, {}),
            (Lane.PLANNED, Lane.BLOCKED, {}),
            (Lane.IN_PROGRESS, Lane.CANCELED, {}),
        ],
        ids=[
            "initial",
            "claim",
            "start",
            "submit",
            "approve-direct",
            "claim-review",
            "approve-from-review",
            "done-from-review",
            "merge-approved",
            "rollback",
            "rollback-forced-from-for-review",
            "reject-from-review",
            "reopen-approved",
            "reject-approved",
            "abandon",
            "unblock",
            "block",
            "cancel",
        ],
    )
    def test_legal_transition(
        self,
        from_lane: Lane | None,
        to_lane: Lane,
        kwargs: dict,  # type: ignore[type-arg]
    ) -> None:
        # Special handling for DONE which needs real evidence
        if to_lane in {Lane.APPROVED, Lane.DONE}:
            kwargs["evidence"] = _make_evidence()
        payload = _make_payload(from_lane=from_lane, to_lane=to_lane, **kwargs)
        result = validate_transition(payload)
        assert result.valid is True, f"Expected valid, got violations: {result.violations}"


# ---------------------------------------------------------------------------
# All illegal transitions
# ---------------------------------------------------------------------------


def _build_legal_set() -> set[tuple[Lane | None, Lane]]:
    """Build the full set of legal (from, to) pairs including dynamic ones."""
    legal: set[tuple[Lane | None, Lane]] = set(_ALLOWED_TRANSITIONS)
    non_terminal = [lane for lane in Lane if lane not in TERMINAL_LANES]
    for src in non_terminal:
        legal.add((src, Lane.BLOCKED))
        legal.add((src, Lane.CANCELED))
    return legal


class TestIllegalTransitions:
    """Every transition NOT in the legal set should be rejected."""

    def test_all_illegal_transitions(self) -> None:
        legal = _build_legal_set()
        all_sources: list[Lane | None] = [None] + list(Lane)
        illegal_count = 0
        for src in all_sources:
            for dst in Lane:
                if (src, dst) in legal:
                    continue
                # Build payload — some combos need special handling
                # Skip combos that would fail Pydantic validation
                # (e.g. force without reason, done without evidence)
                kwargs: dict[str, object] = {
                    "from_lane": src,
                    "to_lane": dst,
                }
                if dst in {Lane.APPROVED, Lane.DONE}:
                    kwargs["evidence"] = _make_evidence()
                payload = _make_payload(**kwargs)  # type: ignore[arg-type]
                result = validate_transition(payload)
                assert result.valid is False, (
                    f"Expected ({src} -> {dst}) to be rejected but it was accepted"
                )
                illegal_count += 1
        # Sanity: we tested at least some illegal combos
        assert illegal_count > 0


# ---------------------------------------------------------------------------
# Guard conditions
# ---------------------------------------------------------------------------


class TestGuardConditions:
    """Test guard conditions on transitions."""

    def test_for_review_to_in_progress_without_review_ref(self) -> None:
        payload = _make_payload(
            from_lane=Lane.FOR_REVIEW,
            to_lane=Lane.IN_PROGRESS,
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("review_ref" in v for v in result.violations)

    def test_for_review_to_in_progress_with_review_ref(self) -> None:
        payload = _make_payload(
            from_lane=Lane.FOR_REVIEW,
            to_lane=Lane.IN_PROGRESS,
            review_ref="PR#42",
            force=True,
            reason="rework needed",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_unforced_for_review_to_in_progress_reports_edge_violation(self) -> None:
        """D4: for_review -> in_progress is not a core edge; review_ref alone is not enough."""
        payload = _make_payload(
            from_lane=Lane.FOR_REVIEW,
            to_lane=Lane.IN_PROGRESS,
            review_ref="PR#42",
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert result.violations == (
            f"Transition {Lane.FOR_REVIEW} -> {Lane.IN_PROGRESS} is not allowed",
        )

    def test_unforced_for_review_to_planned_reports_edge_rejection_and_review_ref(self) -> None:
        """D4: unforced for_review -> planned reports the edge, the family and review_ref."""
        payload = _make_payload(
            from_lane=Lane.FOR_REVIEW,
            to_lane=Lane.PLANNED,
            reason="not ready",
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert result.violations == (
            "review-rejection rollback for_review -> planned requires force=True",
            f"Transition {Lane.FOR_REVIEW} -> {Lane.PLANNED} is not allowed",
            "for_review -> planned requires review_ref",
        )

    def test_for_review_to_in_progress_with_blank_review_ref(self) -> None:
        payload = _make_payload(
            from_lane=Lane.FOR_REVIEW,
            to_lane=Lane.IN_PROGRESS,
            review_ref="   ",
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("review_ref" in v for v in result.violations)

    def test_in_progress_to_planned_without_reason(self) -> None:
        payload = _make_payload(
            from_lane=Lane.IN_PROGRESS,
            to_lane=Lane.PLANNED,
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("reason" in v for v in result.violations)

    def test_approved_to_planned_without_review_ref(self) -> None:
        payload = _make_payload(
            from_lane=Lane.APPROVED,
            to_lane=Lane.PLANNED,
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("review_ref" in v for v in result.violations)

    def test_approved_to_in_progress_with_review_ref(self) -> None:
        payload = _make_payload(
            from_lane=Lane.APPROVED,
            to_lane=Lane.IN_PROGRESS,
            review_ref="feedback://WP01",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_in_progress_to_planned_with_reason(self) -> None:
        payload = _make_payload(
            from_lane=Lane.IN_PROGRESS,
            to_lane=Lane.PLANNED,
            force=True,
            reason="Reassigning to another agent",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_in_progress_to_planned_with_blank_reason(self) -> None:
        payload = _make_payload(
            from_lane=Lane.IN_PROGRESS,
            to_lane=Lane.PLANNED,
            reason="  ",
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("reason" in v for v in result.violations)

    def test_force_exit_from_done(self) -> None:
        payload = _make_payload(
            from_lane=Lane.DONE,
            to_lane=Lane.IN_PROGRESS,
            force=True,
            reason="Reopening",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_force_exit_from_canceled(self) -> None:
        payload = _make_payload(
            from_lane=Lane.CANCELED,
            to_lane=Lane.PLANNED,
            force=True,
            reason="Un-canceling",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_no_force_exit_from_done(self) -> None:
        payload = _make_payload(
            from_lane=Lane.DONE,
            to_lane=Lane.IN_PROGRESS,
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert any("terminal" in v for v in result.violations)

    def test_force_allows_nonstandard_transition(self) -> None:
        payload = _make_payload(
            from_lane=Lane.PLANNED,
            to_lane=Lane.FOR_REVIEW,
            force=True,
            reason="Skip",
        )
        result = validate_transition(payload)
        assert result.valid is True

    def test_multiple_violations_collected(self) -> None:
        # DONE -> IN_PROGRESS without force: terminal violation + matrix violation
        payload = _make_payload(
            from_lane=Lane.DONE,
            to_lane=Lane.IN_PROGRESS,
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert len(result.violations) > 1

    def test_self_transition_rejected(self) -> None:
        payload = _make_payload(
            from_lane=Lane.PLANNED,
            to_lane=Lane.PLANNED,
        )
        result = validate_transition(payload)
        assert result.valid is False


# ---------------------------------------------------------------------------
# Helpers for Section 5 & 6 tests
# ---------------------------------------------------------------------------

_PROJECT_UUID = uuid.UUID("12345678-1234-1234-1234-123456789012")


def _make_event(
    event_id: str,
    wp_id: str,
    from_lane: Lane | None,
    to_lane: Lane,
    lamport_clock: int,
    timestamp: datetime | None = None,
    **kwargs: object,
) -> Event:
    """Helper to create status events for testing."""
    payload = StatusTransitionPayload(
        mission_slug="test-feature",
        wp_id=wp_id,
        from_lane=from_lane,
        to_lane=to_lane,
        actor="test-actor",
        execution_mode=ExecutionMode.WORKTREE,
        **kwargs,  # type: ignore[arg-type]
    )
    return Event(
        event_id=event_id,
        event_type=WP_STATUS_CHANGED,
        aggregate_id=f"test-feature/{wp_id}",
        payload=payload.model_dump(),
        timestamp=timestamp or datetime.now(timezone.utc),
        build_id="test-build",
        node_id="test-node",
        lamport_clock=lamport_clock,
        project_uuid=_PROJECT_UUID,
        correlation_id=str(ULID()),
    )


# ---------------------------------------------------------------------------
# Section 5: Ordering tests
# ---------------------------------------------------------------------------


class TestStatusEventSortKey:
    """Test status_event_sort_key function."""

    def test_sort_by_lamport_clock(self) -> None:
        e1 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1)
        e2 = _make_event("01HV0000000000000000000002", "WP01", Lane.PLANNED, Lane.CLAIMED, 2)
        assert status_event_sort_key(e1) < status_event_sort_key(e2)

    def test_tiebreak_by_timestamp(self) -> None:
        t1 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 1, 1, 0, 0, 1, tzinfo=timezone.utc)
        e1 = _make_event("01HV0000000000000000000002", "WP01", None, Lane.PLANNED, 1, timestamp=t1)
        e2 = _make_event(
            "01HV0000000000000000000001", "WP01", Lane.PLANNED, Lane.CLAIMED, 1, timestamp=t2
        )
        assert status_event_sort_key(e1) < status_event_sort_key(e2)

    def test_tiebreak_by_event_id(self) -> None:
        t = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        e1 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=t)
        e2 = _make_event(
            "01HV0000000000000000000002", "WP01", Lane.PLANNED, Lane.CLAIMED, 1, timestamp=t
        )
        assert status_event_sort_key(e1) < status_event_sort_key(e2)


class TestDedupEvents:
    """Test dedup_events function."""

    def test_removes_duplicates(self) -> None:
        e1 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1)
        e2 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1)
        result = dedup_events([e1, e2])
        assert len(result) == 1
        assert result[0] is e1

    def test_preserves_first_occurrence(self) -> None:
        t1 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 1, 1, 0, 0, 1, tzinfo=timezone.utc)
        e1 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=t1)
        e2 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 2, timestamp=t2)
        result = dedup_events([e1, e2])
        assert len(result) == 1
        assert result[0].timestamp == t1

    def test_no_duplicates_passthrough(self) -> None:
        e1 = _make_event("01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1)
        e2 = _make_event("01HV0000000000000000000002", "WP01", Lane.PLANNED, Lane.CLAIMED, 2)
        result = dedup_events([e1, e2])
        assert len(result) == 2

    def test_empty_input(self) -> None:
        result = dedup_events([])
        assert result == []


# ---------------------------------------------------------------------------
# Section 6: Reducer tests
# ---------------------------------------------------------------------------


class TestReduceStatusEvents:
    """Test reduce_status_events function."""

    def test_happy_path_full_lifecycle(self) -> None:
        """planned -> claimed -> in_progress -> for_review -> in_review -> approved -> done."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = DoneEvidence(
            repos=[RepoEvidence(repo="test", branch="main", commit="abc123")],
            verification=[],
            review=ReviewVerdict(reviewer="alice", verdict="approved"),
        )
        events = [
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000002",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000000003",
                "WP01",
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000000004",
                "WP01",
                Lane.IN_PROGRESS,
                Lane.FOR_REVIEW,
                4,
                timestamp=base_t + timedelta(seconds=3),
            ),
            _make_event(
                "01HV0000000000000000000005",
                "WP01",
                Lane.FOR_REVIEW,
                Lane.IN_REVIEW,
                5,
                timestamp=base_t + timedelta(seconds=4),
            ),
            _make_event(
                "01HV0000000000000000000007",
                "WP01",
                Lane.IN_REVIEW,
                Lane.APPROVED,
                6,
                timestamp=base_t + timedelta(seconds=5),
                evidence=evidence,
            ),
            _make_event(
                "01HV0000000000000000000006",
                "WP01",
                Lane.APPROVED,
                Lane.DONE,
                7,
                timestamp=base_t + timedelta(seconds=6),
                evidence=evidence,
            ),
        ]
        result = reduce_status_events(events)
        assert "WP01" in result.wp_states
        state = result.wp_states["WP01"]
        assert state.current_lane == Lane.DONE
        assert state.last_event_id == "01HV0000000000000000000006"
        assert state.evidence is not None
        assert result.anomalies == []
        assert result.event_count == 7

    def test_unforced_for_review_to_done_in_log_becomes_anomaly(self) -> None:
        """D4: reduce_status_events follows core's edge graph; for_review -> done is not an edge."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = _make_evidence()
        steps = [
            (None, Lane.PLANNED),
            (Lane.PLANNED, Lane.CLAIMED),
            (Lane.CLAIMED, Lane.IN_PROGRESS),
            (Lane.IN_PROGRESS, Lane.FOR_REVIEW),
        ]
        events = [
            _make_event(
                f"01HV00000000000000000D000{i}",
                "WP01",
                f,
                t,
                i + 1,
                timestamp=base_t + timedelta(seconds=i),
            )
            for i, (f, t) in enumerate(steps)
        ]
        events.append(
            _make_event(
                "01HV00000000000000000D0009",
                "WP01",
                Lane.FOR_REVIEW,
                Lane.DONE,
                9,
                timestamp=base_t + timedelta(seconds=9),
                evidence=evidence,
            )
        )
        result = reduce_status_events(events)
        assert [a.event_id for a in result.anomalies] == ["01HV00000000000000000D0009"]
        assert "is not allowed" in result.anomalies[0].reason
        assert result.wp_states["WP01"].current_lane == Lane.FOR_REVIEW

    def test_reducer_preserves_approved_without_done(self) -> None:
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = _make_evidence()
        events = [
            _make_event(
                "01HV0000000000000000000101", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000102",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000000103",
                "WP01",
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000000104",
                "WP01",
                Lane.IN_PROGRESS,
                Lane.APPROVED,
                4,
                timestamp=base_t + timedelta(seconds=3),
                evidence=evidence,
            ),
        ]
        result = reduce_status_events(events)
        assert result.wp_states["WP01"].current_lane == Lane.APPROVED

    def test_multiple_wps(self) -> None:
        """Interleaved events for WP01 and WP02."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        events = [
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000002",
                "WP02",
                None,
                Lane.PLANNED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000000003",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000000004",
                "WP02",
                Lane.PLANNED,
                Lane.CLAIMED,
                4,
                timestamp=base_t + timedelta(seconds=3),
            ),
        ]
        result = reduce_status_events(events)
        assert len(result.wp_states) == 2
        assert result.wp_states["WP01"].current_lane == Lane.CLAIMED
        assert result.wp_states["WP02"].current_lane == Lane.CLAIMED

    def test_empty_events(self) -> None:
        result = reduce_status_events([])
        assert result.wp_states == {}
        assert result.anomalies == []
        assert result.event_count == 0
        assert result.last_processed_event_id is None

    def test_non_status_events_skipped(self) -> None:
        """Events with wrong event_type are ignored."""
        event = Event(
            event_id="01HV0000000000000000000001",
            event_type="SomethingElse",
            aggregate_id="test/WP01",
            payload={},
            timestamp=datetime.now(timezone.utc),
            build_id="test-build",
            node_id="test",
            lamport_clock=1,
            project_uuid=_PROJECT_UUID,
            correlation_id=str(ULID()),
        )
        result = reduce_status_events([event])
        assert result.wp_states == {}
        assert result.event_count == 0

    def test_invalid_transition_flagged(self) -> None:
        """Jump planned -> done without force/evidence -> anomaly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        # First set up WP01 at PLANNED
        e1 = _make_event(
            "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
        )
        # Try illegal jump: planned -> for_review (skipping claimed/in_progress)
        e2 = _make_event(
            "01HV0000000000000000000002",
            "WP01",
            Lane.PLANNED,
            Lane.FOR_REVIEW,
            2,
            timestamp=base_t + timedelta(seconds=1),
        )
        result = reduce_status_events([e1, e2])
        assert len(result.anomalies) == 1
        assert result.anomalies[0].wp_id == "WP01"
        assert result.wp_states["WP01"].current_lane == Lane.PLANNED

    def test_malformed_payload_records_anomaly(self) -> None:
        event = Event(
            event_id="01HV0000000000000000000007",
            event_type=WP_STATUS_CHANGED,
            aggregate_id="test-feature/WP01",
            payload={
                "mission_slug": "test-feature",
                "wp_id": "WP01",
                "from_lane": None,
                "to_lane": "planned",
                # Missing required fields like actor/execution_mode
            },
            timestamp=datetime.now(timezone.utc),
            build_id="test-build",
            node_id="test-node",
            lamport_clock=1,
            project_uuid=_PROJECT_UUID,
            correlation_id=str(ULID()),
        )
        result = reduce_status_events([event])
        assert result.event_count == 1
        assert len(result.anomalies) == 1
        assert result.anomalies[0].wp_id == "WP01"
        assert "payload validation failed" in result.anomalies[0].reason
        assert result.wp_states == {}

    def test_from_lane_mismatch_flagged(self) -> None:
        """Event claims from_lane=claimed when WP is in planned -> anomaly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        e1 = _make_event(
            "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
        )
        # Claims from_lane=claimed but WP is actually in planned
        e2 = _make_event(
            "01HV0000000000000000000002",
            "WP01",
            Lane.CLAIMED,
            Lane.IN_PROGRESS,
            2,
            timestamp=base_t + timedelta(seconds=1),
        )
        result = reduce_status_events([e1, e2])
        assert len(result.anomalies) == 1
        assert "mismatch" in result.anomalies[0].reason
        assert result.wp_states["WP01"].current_lane == Lane.PLANNED

    def test_rollback_precedence(self) -> None:
        """Two concurrent events (same lamport_clock) for same WP.

        One moves for_review -> done, other is rollback (for_review -> in_progress
        with review_ref). Final state should be in_progress because rollback
        is applied last.
        """
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = DoneEvidence(
            repos=[RepoEvidence(repo="test", branch="main", commit="abc123")],
            verification=[],
            review=ReviewVerdict(reviewer="alice", verdict="approved"),
        )
        # Build up to FOR_REVIEW
        events = [
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000002",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000000003",
                "WP01",
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000000004",
                "WP01",
                Lane.IN_PROGRESS,
                Lane.FOR_REVIEW,
                4,
                timestamp=base_t + timedelta(seconds=3),
            ),
        ]
        # Two concurrent events at same lamport_clock=5
        e_done = _make_event(
            "01HV0000000000000000000005",
            "WP01",
            Lane.FOR_REVIEW,
            Lane.DONE,
            5,
            timestamp=base_t + timedelta(seconds=4),
            evidence=evidence,
            force=True,
            reason="merge-time completion",
        )
        e_rollback = _make_event(
            "01HV0000000000000000000006",
            "WP01",
            Lane.FOR_REVIEW,
            Lane.IN_PROGRESS,
            5,
            timestamp=base_t + timedelta(seconds=4),
            review_ref="PR#42",
            force=True,
            reason="rework needed",
        )
        events.extend([e_done, e_rollback])
        result = reduce_status_events(events)
        assert result.wp_states["WP01"].current_lane == Lane.IN_PROGRESS

    def test_rollback_precedence_with_interleaved_other_wp(self) -> None:
        """Rollback still wins when same-key concurrent events are interleaved."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = DoneEvidence(
            repos=[RepoEvidence(repo="test", branch="main", commit="abc123")],
            verification=[],
            review=ReviewVerdict(reviewer="alice", verdict="approved"),
        )
        events = [
            _make_event(
                "01HV0000000000000000000010", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000011",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000000012",
                "WP01",
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000000013",
                "WP01",
                Lane.IN_PROGRESS,
                Lane.FOR_REVIEW,
                4,
                timestamp=base_t + timedelta(seconds=3),
            ),
            _make_event(
                "01HV0000000000000000000014",
                "WP01",
                Lane.FOR_REVIEW,
                Lane.DONE,
                5,
                timestamp=base_t + timedelta(seconds=4),
                evidence=evidence,
                force=True,
                reason="merge-time completion",
            ),
            _make_event(
                "01HV0000000000000000000015",
                "WP02",
                None,
                Lane.PLANNED,
                5,
                timestamp=base_t + timedelta(seconds=5),
            ),
            _make_event(
                "01HV0000000000000000000016",
                "WP01",
                Lane.FOR_REVIEW,
                Lane.IN_PROGRESS,
                5,
                timestamp=base_t + timedelta(seconds=6),
                review_ref="PR#42",
                force=True,
                reason="rework needed",
            ),
        ]
        result = reduce_status_events(events)
        assert result.wp_states["WP01"].current_lane == Lane.IN_PROGRESS

    def test_event_count_correct(self) -> None:
        """Verify count matches unique status events."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        events = [
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000002",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            # Duplicate of first event
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
        ]
        result = reduce_status_events(events)
        assert result.event_count == 2  # deduped

    def test_last_processed_event_id(self) -> None:
        """Verify it's the last event in sorted order."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        events = [
            _make_event(
                "01HV0000000000000000000001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000000002",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
        ]
        result = reduce_status_events(events)
        assert result.last_processed_event_id == "01HV0000000000000000000002"


# ---------------------------------------------------------------------------
# Section 6: Force=True bypasses from_lane mismatch (spec-kitty-saas#86)
# ---------------------------------------------------------------------------


class TestReduceStatusEventsForceBypass:
    """Force=True must bypass the from_lane-mismatch check.

    Historical/bootstrap migration events carry mid-lifecycle from_lane with
    force=true and a non-empty reason (enforced by StatusTransitionPayload).
    The reducer treats these as valid state-establishing transitions.
    """

    def test_force_true_bypasses_from_lane_mismatch(self) -> None:
        """Standalone forced event with mid-lifecycle from_lane emits no anomaly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        # No prior state for WP01. Forced event claims from_lane=IN_PROGRESS.
        e = _make_event(
            "01HV0000000000000000000F01",
            "WP01",
            Lane.IN_PROGRESS,
            Lane.FOR_REVIEW,
            1,
            timestamp=base_t,
            force=True,
            reason="historical_frontmatter_to_jsonl:v1",
        )
        result = reduce_status_events([e])
        assert result.anomalies == []
        assert result.wp_states["WP01"].current_lane == Lane.FOR_REVIEW

    def test_force_false_still_flags_mismatch(self) -> None:
        """Same scenario without force still emits a from_lane_mismatch anomaly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        e = _make_event(
            "01HV0000000000000000000F02",
            "WP01",
            Lane.IN_PROGRESS,
            Lane.FOR_REVIEW,
            1,
            timestamp=base_t,
        )
        result = reduce_status_events([e])
        assert len(result.anomalies) == 1
        assert "from_lane mismatch" in result.anomalies[0].reason

    @pytest.mark.parametrize(
        "reason",
        [
            "historical migration",
            "canonical bootstrap",
            "historical_frontmatter_to_jsonl:v1",
            "bootstrapped from legacy state",
            "bootstrap from frontmatter lane in_progress before move-task transition",
        ],
    )
    def test_force_true_accepts_known_bootstrap_reasons(self, reason: str) -> None:
        """All five bootstrap reasons observed in the field project cleanly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        e = _make_event(
            "01HV0000000000000000000F03",
            "WP01",
            Lane.PLANNED,
            Lane.IN_PROGRESS,
            1,
            timestamp=base_t,
            force=True,
            reason=reason,
        )
        result = reduce_status_events([e])
        assert result.anomalies == []


# ---------------------------------------------------------------------------
# Section 7: Structured actor support (spec-kitty-saas#86 R3)
# ---------------------------------------------------------------------------


class TestStatusTransitionPayloadActor:
    """StatusTransitionPayload.actor accepts string or dict with actor_label fallback."""

    def test_actor_accepts_string(self) -> None:
        p = StatusTransitionPayload(
            mission_slug="m",
            wp_id="WP01",
            from_lane=None,
            to_lane=Lane.PLANNED,
            actor="claude",
            execution_mode=ExecutionMode.WORKTREE,
        )
        assert p.actor == "claude"
        assert p.actor_label == "claude"

    def test_actor_accepts_dict_and_resolves_label(self) -> None:
        p = StatusTransitionPayload(
            mission_slug="m",
            wp_id="WP01",
            from_lane=None,
            to_lane=Lane.PLANNED,
            actor={"role": "implementer", "profile": "implementer", "tool": "claude-code"},
            execution_mode=ExecutionMode.WORKTREE,
        )
        assert p.actor_label == "implementer"

    def test_actor_label_prefers_profile_over_role(self) -> None:
        p = StatusTransitionPayload(
            mission_slug="m",
            wp_id="WP01",
            from_lane=None,
            to_lane=Lane.PLANNED,
            actor={"role": "a", "profile": "b"},
            execution_mode=ExecutionMode.WORKTREE,
        )
        assert p.actor_label == "b"

    def test_actor_label_fallback_to_first_string_value(self) -> None:
        p = StatusTransitionPayload(
            mission_slug="m",
            wp_id="WP01",
            from_lane=None,
            to_lane=Lane.PLANNED,
            actor={"tool": "cli", "model": "claude-sonnet"},
            execution_mode=ExecutionMode.WORKTREE,
        )
        assert p.actor_label in {"cli", "claude-sonnet"}

    def test_empty_dict_actor_rejected(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            StatusTransitionPayload(
                mission_slug="m",
                wp_id="WP01",
                from_lane=None,
                to_lane=Lane.PLANNED,
                actor={},
                execution_mode=ExecutionMode.WORKTREE,
            )


# ---------------------------------------------------------------------------
# Section 8: Bootstrap planned events are initialize-only (spec-kitty-events#25)
# ---------------------------------------------------------------------------


class TestBootstrapPlannedInitializeOnly:
    """Forced bootstrap planned events must never regress known later state.

    Producers (e.g. Spec Kitty's ``finalize-tasks`` bootstrap path) emit
    forced ``planned`` events to seed initial WP state when the local
    canonical event log is empty. When such an event arrives *late*,
    e.g. via a merged-in stream from another worktree, the reducer must
    treat it as initialize-only and leave already-known approved/done
    state intact.
    """

    @staticmethod
    def _approved_pair(
        wp_id: str = "WP01",
        base_t: datetime | None = None,
    ) -> list[Event]:
        base_t = base_t or datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = DoneEvidence(
            repos=[RepoEvidence(repo="r", branch="main", commit="abc")],
            verification=[],
            review=ReviewVerdict(reviewer="alice", verdict="approved"),
        )
        return [
            _make_event(
                "01HV0000000000000000B00001", wp_id, None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000B00002",
                wp_id,
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000B00003",
                wp_id,
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000B00004",
                wp_id,
                Lane.IN_PROGRESS,
                Lane.APPROVED,
                4,
                timestamp=base_t + timedelta(seconds=3),
                evidence=evidence,
            ),
        ]

    def test_late_bootstrap_planned_planned_does_not_regress_approved(self) -> None:
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        approved = self._approved_pair("WP01", base_t)
        # Late bootstrap event arriving with a higher lamport clock.
        late_bootstrap = _make_event(
            "01HV0000000000000000B00099",
            "WP01",
            Lane.PLANNED,
            Lane.PLANNED,
            10,
            timestamp=base_t + timedelta(hours=1),
            force=True,
            reason="canonical bootstrap",
        )
        result = reduce_status_events(approved + [late_bootstrap])
        assert result.wp_states["WP01"].current_lane == Lane.APPROVED
        assert result.wp_states["WP01"].last_event_id == "01HV0000000000000000B00004"
        # The ignored bootstrap is surfaced as an anomaly for observability.
        assert any(
            a.event_id == "01HV0000000000000000B00099" and "bootstrap planned ignored" in a.reason
            for a in result.anomalies
        )

    def test_late_bootstrap_none_planned_does_not_regress_approved(self) -> None:
        """A forced bootstrap that uses ``from_lane=None`` is also initialize-only."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        approved = self._approved_pair("WP01", base_t)
        late_bootstrap = _make_event(
            "01HV0000000000000000B0009A",
            "WP01",
            None,
            Lane.PLANNED,
            11,
            timestamp=base_t + timedelta(hours=1),
            force=True,
            reason="canonical bootstrap",
        )
        result = reduce_status_events(approved + [late_bootstrap])
        assert result.wp_states["WP01"].current_lane == Lane.APPROVED

    def test_late_bootstrap_does_not_regress_done(self) -> None:
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evidence = DoneEvidence(
            repos=[RepoEvidence(repo="r", branch="main", commit="abc")],
            verification=[],
            review=ReviewVerdict(reviewer="alice", verdict="approved"),
        )
        prior = [
            _make_event(
                "01HV0000000000000000C00001", "WP01", None, Lane.PLANNED, 1, timestamp=base_t
            ),
            _make_event(
                "01HV0000000000000000C00002",
                "WP01",
                Lane.PLANNED,
                Lane.CLAIMED,
                2,
                timestamp=base_t + timedelta(seconds=1),
            ),
            _make_event(
                "01HV0000000000000000C00003",
                "WP01",
                Lane.CLAIMED,
                Lane.IN_PROGRESS,
                3,
                timestamp=base_t + timedelta(seconds=2),
            ),
            _make_event(
                "01HV0000000000000000C00004",
                "WP01",
                Lane.IN_PROGRESS,
                Lane.FOR_REVIEW,
                4,
                timestamp=base_t + timedelta(seconds=3),
            ),
            _make_event(
                "01HV0000000000000000C00005",
                "WP01",
                Lane.FOR_REVIEW,
                Lane.DONE,
                5,
                timestamp=base_t + timedelta(seconds=4),
                evidence=evidence,
                force=True,
                reason="merge-time completion",
            ),
        ]
        late_bootstrap = _make_event(
            "01HV0000000000000000C00099",
            "WP01",
            Lane.PLANNED,
            Lane.PLANNED,
            20,
            timestamp=base_t + timedelta(hours=1),
            force=True,
            reason="canonical bootstrap",
        )
        result = reduce_status_events(prior + [late_bootstrap])
        assert result.wp_states["WP01"].current_lane == Lane.DONE

    def test_initial_bootstrap_still_establishes_planned_when_no_prior_state(self) -> None:
        """When the WP has no prior state, the bootstrap seeds PLANNED cleanly."""
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        bootstrap = _make_event(
            "01HV0000000000000000D00001",
            "WP02",
            Lane.PLANNED,
            Lane.PLANNED,
            1,
            timestamp=base_t,
            force=True,
            reason="canonical bootstrap",
        )
        result = reduce_status_events([bootstrap])
        assert result.wp_states["WP02"].current_lane == Lane.PLANNED
        assert result.anomalies == []

    def test_initial_bootstrap_none_to_planned_establishes_planned(self) -> None:
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        bootstrap = _make_event(
            "01HV0000000000000000D00002",
            "WP03",
            None,
            Lane.PLANNED,
            1,
            timestamp=base_t,
            force=True,
            reason="canonical bootstrap",
        )
        result = reduce_status_events([bootstrap])
        assert result.wp_states["WP03"].current_lane == Lane.PLANNED
        assert result.anomalies == []

    def test_legitimate_forced_repair_from_approved_to_planned_still_applies(self) -> None:
        """Forced rollback from APPROVED to PLANNED is not 'bootstrap planned'.

        The distinguishing feature is ``from_lane != PLANNED``. A forced
        rollback that knowingly cites the WP's real prior lane is a
        legitimate repair path and the reducer applies it.
        """
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        approved = self._approved_pair("WP01", base_t)
        forced_repair = _make_event(
            "01HV0000000000000000E00001",
            "WP01",
            Lane.APPROVED,
            Lane.PLANNED,
            10,
            timestamp=base_t + timedelta(hours=1),
            force=True,
            reason="reviewer requested redo",
            review_ref="PR#42",
        )
        result = reduce_status_events(approved + [forced_repair])
        assert result.wp_states["WP01"].current_lane == Lane.PLANNED

    def test_bootstrap_to_intermediate_lane_still_applies(self) -> None:
        """A forced bootstrap to IN_PROGRESS (frontmatter migration) still applies.

        Only PLANNED bootstraps are initialize-only. Forced events that
        migrate a WP to a mid-lifecycle lane (e.g. ``planned -> in_progress``
        with ``force=True``) remain legitimate state-establishing events,
        even when prior state exists, because they explicitly carry the
        intended lane.
        """
        base_t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        approved = self._approved_pair("WP01", base_t)
        forced_mid = _make_event(
            "01HV0000000000000000E00002",
            "WP01",
            Lane.PLANNED,
            Lane.IN_PROGRESS,
            10,
            timestamp=base_t + timedelta(hours=1),
            force=True,
            reason="historical_frontmatter_to_jsonl:v1",
        )
        result = reduce_status_events(approved + [forced_mid])
        assert result.wp_states["WP01"].current_lane == Lane.IN_PROGRESS

    def test_predicate_signatures(self) -> None:
        """is_bootstrap_planned_event matches structural discriminator only."""
        from spec_kitty_events import is_bootstrap_planned_event

        def _p(from_lane: Lane | None, to_lane: Lane, force: bool) -> StatusTransitionPayload:
            return StatusTransitionPayload(
                mission_slug="m",
                wp_id="WP01",
                from_lane=from_lane,
                to_lane=to_lane,
                actor="test",
                execution_mode=ExecutionMode.WORKTREE,
                force=force,
                reason="canonical bootstrap" if force else None,
            )

        assert is_bootstrap_planned_event(_p(None, Lane.PLANNED, True))
        assert is_bootstrap_planned_event(_p(Lane.PLANNED, Lane.PLANNED, True))
        assert not is_bootstrap_planned_event(_p(None, Lane.PLANNED, False))
        assert not is_bootstrap_planned_event(_p(Lane.CLAIMED, Lane.PLANNED, True))
        assert not is_bootstrap_planned_event(_p(Lane.PLANNED, Lane.CLAIMED, True))


# ---------------------------------------------------------------------------
# Review-rejection family (force-required-review-rejection-01KRWWVJ)
# ---------------------------------------------------------------------------


_REVIEW_REJECTION_FAMILY_LANES = ["in_progress", "for_review", "in_review", "approved"]


@pytest.mark.parametrize("from_lane", _REVIEW_REJECTION_FAMILY_LANES)
class TestReviewRejectionFamily:
    """Contract behavior for the review-rejection transition family.

    See: src/spec_kitty_events/status.py module docstring
         docs/consumer-contract-dossier-v2.4.0.md § "Backward Transitions: The Review-Rejection Family"
         kitty-specs/backward-transition-contract-01KRV52C/contracts/backward-transition-family.md
    """

    def test_forced_backward_with_reason_accepted(self, from_lane: str) -> None:
        """force=True + non-empty reason MUST yield a valid transition result.

        ``review_ref`` is optional for the force-required review-rejection
        family when ``force=True`` and ``reason`` is populated.
        """
        payload = StatusTransitionPayload(
            **{
                **VALID_TRANSITION_DATA,
                "from_lane": from_lane,
                "to_lane": "planned",
                "force": True,
                "reason": f"backward rewind: {from_lane} -> planned",
            }
        )
        result = validate_transition(payload)
        assert result.valid is True, (
            f"Expected forced {from_lane} -> planned to be valid; violations: {result.violations}"
        )
        assert result.violations == ()

    def test_unforced_backward_rejected(self, from_lane: str) -> None:
        """force=False backward into planned MUST be rejected by validate_transition()."""
        payload = StatusTransitionPayload(
            **{
                **VALID_TRANSITION_DATA,
                "from_lane": from_lane,
                "to_lane": "planned",
                "force": False,
                "reason": None,
            }
        )
        result = validate_transition(payload)
        assert result.valid is False
        assert len(result.violations) >= 1
        assert any("force" in v or from_lane in v for v in result.violations), (
            f"Expected violation to mention 'force' or '{from_lane}'; got: {result.violations}"
        )

    def test_forced_backward_without_reason_rejected(self, from_lane: str) -> None:
        """force=True + reason=None MUST raise Pydantic ValidationError at model time."""
        with pytest.raises(pydantic.ValidationError, match="force=True requires"):
            StatusTransitionPayload.model_validate(
                {
                    **VALID_TRANSITION_DATA,
                    "from_lane": from_lane,
                    "to_lane": "planned",
                    "force": True,
                    "reason": None,
                }
            )

    def test_forced_backward_with_empty_reason_rejected(self, from_lane: str) -> None:
        """force=True + reason="" MUST raise Pydantic ValidationError at model time."""
        with pytest.raises(pydantic.ValidationError, match="force=True requires"):
            StatusTransitionPayload.model_validate(
                {
                    **VALID_TRANSITION_DATA,
                    "from_lane": from_lane,
                    "to_lane": "planned",
                    "force": True,
                    "reason": "",
                }
            )

    def test_unforced_rollback_with_evidence_needs_force_only_off_the_core_edges(
        self, from_lane: str
    ) -> None:
        """With ``reason`` and ``review_ref`` populated, the three members that are
        core edges are valid unforced. ``for_review -> planned`` is not a core edge:
        it is rejected, and its violation names ``force=True`` AND the family name
        ``review-rejection`` so consumers can route on either substring.
        """
        payload = StatusTransitionPayload(
            **{
                **VALID_TRANSITION_DATA,
                "from_lane": from_lane,
                "to_lane": "planned",
                "force": False,
                "reason": f"backward rewind: {from_lane} -> planned",
                "review_ref": (
                    f"feedback://mission-review-rejection-family/WP01/"
                    f"20260518T120000Z-{from_lane}.md"
                ),
            }
        )
        result = validate_transition(payload)
        if from_lane == "for_review":
            assert result.valid is False
            assert any("force=True" in v and "review-rejection" in v for v in result.violations), (
                f"Expected a violation containing both 'force=True' and "
                f"'review-rejection'; got: {result.violations}"
            )
        else:
            assert result.valid is True, (
                f"Expected unforced {from_lane} -> planned with evidence to be valid; "
                f"violations: {result.violations}"
            )

    def test_unforced_rollback_without_its_evidence_is_rejected(self, from_lane: str) -> None:
        """Dropping ``force`` did not drop the evidence: an unforced rejection out of
        a review lane needs ``review_ref``, and out of ``in_progress`` a ``reason``.
        """
        payload = StatusTransitionPayload(
            **{
                **VALID_TRANSITION_DATA,
                "from_lane": from_lane,
                "to_lane": "planned",
                "force": False,
                "reason": None,
                "review_ref": None,
            }
        )
        result = validate_transition(payload)
        assert result.valid is False
        needed = "requires reason" if from_lane == "in_progress" else "requires review_ref"
        assert any(needed in v for v in result.violations), result.violations

    def test_forced_rollback_with_reason_is_accepted(self, from_lane: str) -> None:
        """force=True + reason + review_ref is valid for every family member."""
        payload = StatusTransitionPayload(
            **{
                **VALID_TRANSITION_DATA,
                "from_lane": from_lane,
                "to_lane": "planned",
                "force": True,
                "reason": f"backward rewind: {from_lane} -> planned",
                "review_ref": (
                    f"feedback://mission-review-rejection-family/WP01/"
                    f"20260518T120000Z-{from_lane}.md"
                ),
            }
        )
        result = validate_transition(payload)
        assert result.valid is True, (
            f"Expected forced {from_lane} -> planned to be valid; violations: {result.violations}"
        )


def test_bootstrap_planned_is_not_review_rejection() -> None:
    """Bootstrap-planned (from_lane=None, to_lane=planned, force=True) MUST
    remain valid and MUST NOT surface a ``force=True`` family-guard violation.
    """
    payload = StatusTransitionPayload(
        **{
            **VALID_TRANSITION_DATA,
            "from_lane": None,
            "to_lane": "planned",
            "force": True,
            "reason": "bootstrap-planned: initial seeding",
        }
    )
    result = validate_transition(payload)
    assert result.valid is True, f"Bootstrap-planned must validate; violations: {result.violations}"
    assert not any("force=True" in v for v in result.violations), (
        f"Bootstrap-planned must not surface a force=True family violation; "
        f"got: {result.violations}"
    )


def test_is_review_rejection_pair_helper() -> None:
    """Predicate sanity: family members True, bootstrap and forward pairs False."""
    assert _is_review_rejection_pair(None, Lane.PLANNED) is False
    assert _is_review_rejection_pair(Lane.PLANNED, Lane.CLAIMED) is False
    assert _is_review_rejection_pair(Lane.IN_PROGRESS, Lane.PLANNED) is True
    assert _is_review_rejection_pair(Lane.FOR_REVIEW, Lane.PLANNED) is True
    assert _is_review_rejection_pair(Lane.IN_REVIEW, Lane.PLANNED) is True
    assert _is_review_rejection_pair(Lane.APPROVED, Lane.PLANNED) is True


def test_review_rejection_family_has_exactly_four_pairs() -> None:
    """FR-004: the family is exactly these four ordered pairs, no more, no fewer.

    A new pair being added without explicit spec amendment widens the
    contract silently; this assertion makes that drift visible at test time.
    """
    assert len(_REVIEW_REJECTION_FAMILY) == 4, (
        f"FR-004 says exactly 4 pairs; got {len(_REVIEW_REJECTION_FAMILY)}: "
        f"{sorted(_REVIEW_REJECTION_FAMILY)}"
    )
    assert _REVIEW_REJECTION_FAMILY == frozenset(
        {
            (Lane.IN_PROGRESS, Lane.PLANNED),
            (Lane.FOR_REVIEW, Lane.PLANNED),
            (Lane.IN_REVIEW, Lane.PLANNED),
            (Lane.APPROVED, Lane.PLANNED),
        }
    )


class TestReviewRefGatedRewindFamily:
    """Pin validate_transition() outcomes against the pre-#48 guard expression."""

    @pytest.mark.parametrize("force", [False, True])
    @pytest.mark.parametrize("review_ref", [None, "ref://x"])
    @pytest.mark.parametrize("to_lane", list(Lane))
    @pytest.mark.parametrize("from_lane", [None, *Lane])
    def test_review_ref_guard_matches_frozen_rule(
        self, from_lane: Lane | None, to_lane: Lane, review_ref: str | None, force: bool
    ) -> None:
        data = {
            **VALID_TRANSITION_DATA,
            "from_lane": from_lane.value if from_lane else None,
            "to_lane": to_lane.value,
            "force": force,
            "reason": "r",
            "review_ref": review_ref,
        }
        try:
            payload = StatusTransitionPayload(**data)
        except pydantic.ValidationError:
            pytest.skip("payload rejected by model")

        # Frozen copy of the pre-#48 review_ref guard.
        rejection = {
            (Lane.IN_PROGRESS, Lane.PLANNED),
            (Lane.FOR_REVIEW, Lane.PLANNED),
            (Lane.IN_REVIEW, Lane.PLANNED),
            (Lane.APPROVED, Lane.PLANNED),
        }
        frozen_required = (
            from_lane in {Lane.FOR_REVIEW, Lane.IN_REVIEW, Lane.APPROVED}
            and to_lane in {Lane.IN_PROGRESS, Lane.PLANNED}
            and not (force and (from_lane, to_lane) in rejection)
        )
        expected = (
            f"{from_lane.value if from_lane else 'None'} -> {to_lane.value} requires review_ref"
        )
        has_violation = expected in validate_transition(payload).violations
        assert has_violation == (frozen_required and review_ref is None)
