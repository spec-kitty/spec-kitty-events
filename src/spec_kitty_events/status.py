"""Status state model contracts for work-package lane transitions.

## Review-Rejection Transition Family

The **review-rejection transition family** is the named set of backward lane
transitions that return a work package to ``planned`` in WPStatusChanged
events:

    | from_lane    | to_lane | core edge | force     |
    |--------------|---------|-----------|-----------|
    | in_progress  | planned | yes       | not needed |
    | in_review    | planned | yes       | not needed |
    | approved     | planned | yes       | not needed |
    | for_review   | planned | no        | required  |

These transitions arise from user-deliberate rewinds in the work-package
lifecycle -- most commonly a review rejection that returns a WP to
``planned`` for re-implementation. They are not infrastructure events and
they are not graph errors.

### Wire requirements

Three members are edges of core's lane machine and are valid **without**
``force``, on the evidence core's own guards ask for:

* ``in_progress -> planned`` -- a non-empty ``reason``.
* ``in_review -> planned`` -- a non-empty ``review_ref``.
* ``approved -> planned`` -- a non-empty ``review_ref``.

``for_review -> planned`` is not a core edge. Unforced it is rejected, by the
family guard and by the edge check; the valid form is ``force = True`` with a
non-empty ``reason`` (the ``StatusTransitionPayload`` rule
``force=True requires a non-empty reason``).

A forced member needs a ``reason`` and no ``review_ref``. Forced events of
the three edge members stay valid, so logs written while every member needed
``force`` replay unchanged.

Recommended ``reason`` shape for a forced member::

    backward rewind: <from_lane> -> <to_lane>[: <feedback-ref>]

where ``<feedback-ref>`` is optional; the recommended URI shape is
``feedback://<mission-slug>/<wp-id>/<timestamp>-<hash>.md``.

The wire payload shape is otherwise unchanged from
``StatusTransitionPayload``. No new fields, no removed fields.

### Why force is not required for the edge members

``force`` is the break-glass override: it bypasses the edge check here, and
in the status diary (``spec_kitty_events.diary``) a forced transition also
skips the ``from_lane`` continuity check. Until this change every member
needed ``force``, so an ordinary rejection carried the override: a stale
``approved -> planned`` arriving after ``approved -> done`` reopened the
completed WP. Unforced, the same stale event is dropped as not continuing the
lane in force. Core's write authority has always accepted the three edges
unforced (the status-transition parity corpus acknowledges them); the
validator now agrees with it. Since 13.0.0 the diary also drops a rejection out
of ``in_review`` that does not continue the lane in force: no kind of move is
exempt from continuity. These semantics are an interim operational arrangement,
not a ruling that Events holds the authority over Mission transitions
(spec-kitty#8177).

### What validate_transition reports

This describes what the package's validator accepts and rejects; it does not
direct core or any consumer. Under the Operation Event Horizon allocation
(2026-12-17; open-kitty/wayfinder ADR-0008, proposed) core executes transitions and adjudicates their legality, and
this validation is an interim remnant due for retirement.

An unforced ``for_review -> planned`` is rejected with a violation naming
``force=True`` and the family name (``review-rejection``); both substrings
are stable parts of the violation text. An unforced edge member without its
evidence is rejected with ``requires review_ref`` or ``requires reason``.
The three edge members are accepted unforced with their evidence.

### Relationship to ReviewRollback

``ReviewRollbackPayload`` (declared in
``src/spec_kitty_events/lifecycle.py``) is a mission-level event
recording the higher-level intent of a review rejection
(``mission_id``, ``review_ref``, ``target_phase``, ``affected_wp_ids``,
``actor``). It is NOT a substitute for the per-WP WPStatusChanged events
in the family -- the two are complementary records:

* ``ReviewRollback`` = "the mission rolled back to phase X because of
  review Y, affecting WPs [A, B, C]".
* ``WPStatusChanged(force=True, ...)`` per affected WP = "WP-A moved from
  ``in_review`` to ``planned`` as part of that rollback".

A projection that wants both views reduces both event streams. A log can
hold only the per-WP WPStatusChanged events when no mission-level rollback
occurred (e.g. a single reviewer rejecting a single WP).

### Distinction from bootstrap-planned events

A forced ``* -> planned`` transition with ``from_lane = None`` is a
*bootstrap-planned event*, not a review-rejection. The contract
distinguishes them:

* Bootstrap-planned: ``from_lane is None``, ``to_lane = planned``,
  ``force = True``, ``reason`` typically explains initial seeding.
  Identified by ``is_bootstrap_planned_event()``.
* Review-rejection family member:
  ``from_lane in {in_progress, for_review, in_review, approved}``,
  ``to_lane = planned``; forced or, for the three core edges, unforced
  with its evidence.

``is_bootstrap_planned_event()`` tells the two apart; the package never
classifies one as the other.

### Forward-transition guards unaffected

Forward-transition guard semantics -- including but not limited to
``planned -> claimed``, ``in_progress -> for_review``,
``in_review -> approved`` -- are unchanged by this contract section.
``force = True`` bypasses only the edge check: ``validate_transition``
still applies the guards and evidence requirements to a forced event.

### Conformance fixtures

The conformance fixture set under
``src/spec_kitty_events/conformance/fixtures/`` includes (registered in
``manifest.json``):

* id ``wp-review-rejection-cycle-replay`` --
  full lifecycle replay stream including one review-rejection round-trip
  (path: ``edge_cases/replay/wp_review_rejection_cycle.jsonl``).
* id ``wp-status-changed-approved-rewind-valid`` --
  positive single-event forced ``approved -> planned``
  (path: ``edge_cases/valid/wp_status_changed_approved_rewind.json``).
* ids ``wp-status-changed-unforced-{in-progress,in-review,approved}-to-planned-valid`` --
  the three edge members, unforced with their evidence.
* id ``wp-status-changed-unforced-for-review-to-planned-invalid`` --
  the one member that still needs ``force``; the validator rejects it.

Sibling missions cite these by manifest id when authoring regression
tests.

### Cross-references

* Mirror section: ``docs/consumer-contract-dossier-v2.4.0.md`` --
  "Backward Transitions: The Review-Rejection Family".
* Pydantic model: ``StatusTransitionPayload``.
* Validator: ``validate_transition()``.
* Bootstrap discriminator: ``is_bootstrap_planned_event()``.
* Mission-level rollback event: ``ReviewRollbackPayload``
  (``src/spec_kitty_events/lifecycle.py``).
* Planning issue: ``Priivacy-ai/spec-kitty-planning#16``.

## Review-Ref-Gated Rewind Family

Three backward rewinds to ``in_progress`` form a second, separate family, gated
on ``review_ref``:

    | from_lane   | to_lane     | unforced edge in core? |
    |-------------|-------------|------------------------|
    | for_review  | in_progress | no (force required)    |
    | in_review   | in_progress | yes                    |
    | approved    | in_progress | yes                    |

Since 11.5.0 (maintainer ruling D4) the unforced edge graph is core's lane
machine (``src/specify_cli/status/wp_state.py`` at spec-kitty pin
``512567eee71e31bb39f580c4f7acf8b865e9d1b2``). ``for_review -> in_progress`` is
no longer an unforced edge there, so it needs ``force=True`` like any other
move off the graph. The write service is the write authority; this module
mirrors it.

### Wire requirements

* ``validate_transition`` requires a non-empty ``review_ref``, whether the
  event is forced or not: a missing or blank one is rejected even when
  ``force=True``.
* ``force`` is NOT required for ``in_review -> in_progress`` and
  ``approved -> in_progress`` (core edges). For ``for_review -> in_progress``
  an unforced event is rejected with ``Transition ... is not allowed``; the
  valid form is ``force=True`` with a non-empty ``reason`` (the payload rule
  ``force=True requires a non-empty reason``) and a ``review_ref``.

### Violation routing

A missing ``review_ref`` produces a violation containing
``requires review_ref``; the substring is a stable part of the violation
text.

### Rationale

``review_ref`` records which review sent the WP back
(spec-kitty-events#48). Forcing a rewind bypasses the edge check, so
``review_ref`` stays mandatory on forced events.

### Contrast with the review-rejection family

The review-rejection family (``* -> planned``) follows the same split: its
three core edges need no force and carry their evidence; ``for_review ->
planned`` needs ``force=True`` plus a non-empty ``reason``. Unlike this
family, a forced member needs no ``review_ref``.

### Conformance fixtures

Fixtures under ``edge_cases/valid/`` and ``edge_cases/invalid/`` pin the
family: for ``in_review`` and ``approved``, an unforced event with ``review_ref``
(valid), an unforced event without it (invalid), and a forced event without it
(invalid); for ``for_review``, a forced event with ``review_ref`` and ``reason``
(valid), an unforced event with ``review_ref`` (invalid, edge not allowed), and
the review_ref-less variants (invalid). Their manifest ids start with
``wp-status-changed-unforced-`` or ``wp-status-changed-forced-`` and end in
``-to-in-progress-...``.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from types import MappingProxyType
from typing import (
    Any,
    Dict,
    FrozenSet,
    List,
    Literal,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Diary-format contracts (issue #41): the CLI's ``status.events.jsonl`` ->
# kanban-state reducer moved to :mod:`spec_kitty_events.diary`; re-exported
# here so every consumer finds the shared entry point at
# ``spec_kitty_events.status.reduce``.
from spec_kitty_events.diary import DiaryError, State, parse_diary, reduce
from spec_kitty_events.models import Event, SpecKittyEventsError, ValidationError
from spec_kitty_events.ordering import canonical_order_key

logger = logging.getLogger(__name__)

#: Names re-exported from :mod:`spec_kitty_events.diary` (see the import
#: above): the shared ``status.events.jsonl`` -> kanban-state contract.
diary_reexports = (DiaryError, State, parse_diary, reduce)


class Lane(str, Enum):
    """Work-package lifecycle lanes.

    ``GENESIS`` is the non-display, pre-finalize origin lane: a work-package
    with no recorded lane events derives as ``genesis`` until ``finalize-tasks``
    seeds it to ``planned``. It is a producer-side state only — it is never a
    display/summary lane and the only legal edges out of it are
    ``genesis -> planned`` (the seed) and ``genesis -> canceled``.
    """

    GENESIS = "genesis"
    PLANNED = "planned"
    CLAIMED = "claimed"
    IN_PROGRESS = "in_progress"
    FOR_REVIEW = "for_review"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    DONE = "done"
    BLOCKED = "blocked"
    CANCELED = "canceled"


class SyncLaneV1(str, Enum):
    """V1 compatibility sync lanes for downstream consumers."""

    PLANNED = "planned"
    DOING = "doing"
    FOR_REVIEW = "for_review"
    DONE = "done"


class SyncLaneV2(str, Enum):
    """V2 sync lanes preserving the explicit approved review outcome."""

    PLANNED = "planned"
    DOING = "doing"
    FOR_REVIEW = "for_review"
    APPROVED = "approved"
    DONE = "done"


CANONICAL_TO_SYNC_V1: Mapping[Lane, SyncLaneV1] = MappingProxyType(
    {
        Lane.GENESIS: SyncLaneV1.PLANNED,
        Lane.PLANNED: SyncLaneV1.PLANNED,
        Lane.CLAIMED: SyncLaneV1.PLANNED,
        Lane.IN_PROGRESS: SyncLaneV1.DOING,
        Lane.FOR_REVIEW: SyncLaneV1.FOR_REVIEW,
        Lane.IN_REVIEW: SyncLaneV1.FOR_REVIEW,
        Lane.APPROVED: SyncLaneV1.DONE,
        Lane.DONE: SyncLaneV1.DONE,
        Lane.BLOCKED: SyncLaneV1.DOING,
        Lane.CANCELED: SyncLaneV1.PLANNED,
    }
)


CANONICAL_TO_SYNC_V2: Mapping[Lane, SyncLaneV2] = MappingProxyType(
    {
        Lane.GENESIS: SyncLaneV2.PLANNED,
        Lane.PLANNED: SyncLaneV2.PLANNED,
        Lane.CLAIMED: SyncLaneV2.PLANNED,
        Lane.IN_PROGRESS: SyncLaneV2.DOING,
        Lane.FOR_REVIEW: SyncLaneV2.FOR_REVIEW,
        Lane.IN_REVIEW: SyncLaneV2.FOR_REVIEW,
        Lane.APPROVED: SyncLaneV2.APPROVED,
        Lane.DONE: SyncLaneV2.DONE,
        Lane.BLOCKED: SyncLaneV2.DOING,
        Lane.CANCELED: SyncLaneV2.PLANNED,
    }
)


def canonical_to_sync_v1(lane: Lane) -> SyncLaneV1:
    """Apply the V1 canonical-to-sync lane mapping.

    Args:
        lane: A canonical Lane enum value.

    Returns:
        The corresponding SyncLaneV1 value.

    Raises:
        KeyError: If lane is not in the V1 mapping.
    """
    return CANONICAL_TO_SYNC_V1[lane]


def canonical_to_sync_v2(lane: Lane) -> SyncLaneV2:
    """Apply the V2 canonical-to-sync lane mapping."""
    return CANONICAL_TO_SYNC_V2[lane]


class ExecutionMode(str, Enum):
    """How a work-package is being executed."""

    WORKTREE = "worktree"
    DIRECT_REPO = "direct_repo"


TERMINAL_LANES: FrozenSet[Lane] = frozenset({Lane.DONE, Lane.CANCELED})

NON_DISPLAY_LANES: FrozenSet[Lane] = frozenset({Lane.GENESIS})

DISPLAY_LANES: Tuple[Lane, ...] = tuple(lane for lane in Lane if lane not in NON_DISPLAY_LANES)

LANE_ALIASES: Dict[str, Lane] = {"doing": Lane.IN_PROGRESS}

WP_STATUS_CHANGED: str = "WPStatusChanged"


def is_bootstrap_planned_event(payload: "StatusTransitionPayload") -> bool:
    """Return True for forced bootstrap-planned status events.

    A *bootstrap planned* event is a forced WPStatusChanged event whose
    declared transition seeds initial ``PLANNED`` state for a work-package:

    * ``force == True``
    * ``to_lane == Lane.PLANNED``
    * ``from_lane`` is ``None`` or ``Lane.PLANNED``

    These events are emitted by producers such as Spec Kitty's
    ``finalize-tasks`` bootstrap path when the local canonical event log is
    empty for a WP. They are **initialize-only**: when reduced against state
    that already records a later lane (claimed, in_progress, approved, done,
    etc.), the reducer must ignore them rather than regress the WP.

    Legitimate forced repair paths (e.g. ``approved -> planned`` with a real
    review_ref) are distinguished by carrying a non-PLANNED ``from_lane`` and
    are therefore *not* matched by this predicate.
    """
    return (
        payload.force
        and payload.to_lane == Lane.PLANNED
        and payload.from_lane in (None, Lane.PLANNED)
    )


def normalize_lane(value: str) -> Lane:
    """Resolve a string to a Lane, handling aliases.

    Args:
        value: A lane value string, either a canonical Lane member value
            or a known alias.

    Returns:
        The corresponding Lane enum member.

    Raises:
        ValidationError: If value is not a valid lane or alias.
    """
    # Check if value is already a Lane member value
    for member in Lane:
        if member.value == value:
            return member

    # Check aliases
    if value in LANE_ALIASES:
        return LANE_ALIASES[value]

    raise ValidationError(
        f"Unknown lane value: {value!r}. "
        f"Valid values: {[m.value for m in Lane]}. "
        f"Aliases: {list(LANE_ALIASES.keys())}"
    )


# ---------------------------------------------------------------------------
# Evidence models
# ---------------------------------------------------------------------------


class RepoEvidence(BaseModel):
    """Evidence of repository changes for a completed work-package."""

    model_config = ConfigDict(frozen=True)

    repo: str = Field(..., min_length=1, description="Repository identifier")
    branch: str = Field(..., min_length=1, description="Branch name")
    commit: str = Field(..., min_length=1, description="Commit SHA or reference")
    files_touched: Optional[List[str]] = Field(None, description="List of files modified")


class VerificationEntry(BaseModel):
    """A single verification step (e.g. test run, lint check)."""

    model_config = ConfigDict(frozen=True)

    command: str = Field(..., min_length=1, description="Command that was executed")
    result: str = Field(..., min_length=1, description="Outcome of the command")
    summary: Optional[str] = Field(None, description="Human-readable summary")


class ReviewVerdict(BaseModel):
    """Verdict from a human or automated reviewer."""

    model_config = ConfigDict(frozen=True)

    reviewer: str = Field(..., min_length=1, description="Who reviewed")
    verdict: str = Field(..., min_length=1, description="Verdict string")
    reference: Optional[str] = Field(None, description="URL or reference for the review")


class DoneEvidence(BaseModel):
    """Evidence bundle required when a WP transitions to DONE."""

    model_config = ConfigDict(frozen=True)

    repos: List[RepoEvidence] = Field(
        ..., min_length=1, description="At least one repo with changes"
    )
    verification: List[VerificationEntry] = Field(
        default_factory=list, description="Verification steps executed"
    )
    review: ReviewVerdict = Field(..., description="Review verdict")


# ---------------------------------------------------------------------------
# Transition models
# ---------------------------------------------------------------------------


class ForceMetadata(BaseModel):
    """Metadata attached when a transition is forced."""

    model_config = ConfigDict(frozen=True)

    force: Literal[True] = Field(True, description="Always True for forced transitions")
    actor: str = Field(..., min_length=1, description="Who forced the transition")
    reason: str = Field(..., min_length=1, description="Why the transition was forced")


class StatusTransitionPayload(BaseModel):
    """Payload for a WPStatusChanged event describing a lane transition."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mission_slug: str = Field(..., min_length=1, description="Mission identifier")
    mission_id: Optional[str] = Field(
        None,
        min_length=1,
        description=(
            "Canonical machine-facing mission identity (ULID); optional, rides "
            "alongside mission_slug so a consumer can join this moment against "
            "PhaseEntered (whose frame ref is mission_id) for the same mission "
            "aggregate (spec-kitty-events#69)"
        ),
    )
    wp_id: str = Field(..., min_length=1, description="Work-package identifier")
    from_lane: Optional[Lane] = Field(
        None, description="Lane the WP is transitioning from (None for initial)"
    )
    to_lane: Lane = Field(..., description="Lane the WP is transitioning to")
    actor: Union[str, Dict[str, Any]] = Field(
        ...,
        description=(
            "Who initiated the transition. Accepts either a plain string identifier "
            "(e.g. 'claude', 'user', 'migration') or a structured dict carrying "
            "richer audit fields such as {role, profile, tool, model}. Use "
            "``actor_label`` for a canonical string form. The status diary "
            "(``diary.decode_actor``) accepts exactly {role, profile, tool, model}, "
            "or those four plus profile_source (one of invocation, flag, "
            "agent_string, wp_frontmatter, or null; null exactly when profile is "
            "null)."
        ),
    )
    force: bool = Field(False, description="Whether this is a forced transition")
    reason: Optional[str] = Field(
        None, description="Reason for the transition (required when force=True)"
    )
    execution_mode: ExecutionMode = Field(..., description="How the work-package is being executed")
    review_ref: Optional[str] = Field(
        None,
        description=(
            "Reference to an external review — a pointer (review-cycle://…, "
            "feedback://…, auto-approval:…, a PR ref), never prose (#3954: the "
            "240-byte relay attr bound drops a prose-carrying ref whole)"
        ),
    )
    summary: Optional[str] = Field(
        None,
        description=(
            "One-line, human-readable gist of this transition for the NOW view "
            "(spec-kitty/spec-kitty#4327). Producer-supplied and producer-validated "
            "(the CLI bounds it to one printable line of at most 240 UTF-8 bytes "
            "at creation); the zeitgeist codec projects it as the bounded "
            "``summary`` attr and never broadcasts this raw field. The full "
            "note stays in ``reason``."
        ),
    )
    evidence: Optional[DoneEvidence] = Field(
        None, description="Evidence bundle (required when to_lane=DONE)"
    )

    @field_validator("from_lane", "to_lane", mode="before")
    @classmethod
    def _normalize_lane_aliases(cls, v: Optional[str]) -> Optional[str]:
        """Resolve lane aliases before Pydantic coerces to Lane enum."""
        if v is None:
            return v
        if isinstance(v, str) and v in LANE_ALIASES:
            return LANE_ALIASES[v].value
        return v

    @field_validator("actor", mode="after")
    @classmethod
    def _validate_actor(cls, v: Union[str, Dict[str, Any]]) -> Union[str, Dict[str, Any]]:
        """Ensure actor is a non-empty string or non-empty dict."""
        if isinstance(v, str):
            if not v.strip():
                raise ValueError("actor string must be non-empty")
            return v
        if isinstance(v, dict):
            if not v:
                raise ValueError("actor dict must be non-empty")
            return v
        raise ValueError("actor must be a string or dict")

    @property
    def actor_label(self) -> str:
        """Canonical string form of ``actor`` for reducers, logs, and display.

        Returns the string itself if ``actor`` is a string. For dict actors,
        prefers ``profile`` then ``role`` then ``display_name`` then ``actor_id``
        then the first non-empty string value, falling back to ``"unknown"``.

        Intentionally a plain ``@property`` rather than ``@computed_field`` so
        that the derived value is not round-tripped through ``model_dump()``
        (which would conflict with ``extra="forbid"`` on reload).
        """
        if isinstance(self.actor, str):
            return self.actor
        for key in ("profile", "role", "display_name", "actor_id"):
            value = self.actor.get(key)
            if isinstance(value, str) and value:
                return value
        for value in self.actor.values():
            if isinstance(value, str) and value:
                return value
        return "unknown"

    @model_validator(mode="after")
    def _check_business_rules(self) -> "StatusTransitionPayload":
        """Enforce business rules on the transition payload."""
        if self.force and (self.reason is None or self.reason.strip() == ""):
            raise ValueError("force=True requires a non-empty reason")
        if self.to_lane in {Lane.APPROVED, Lane.DONE} and self.evidence is None:
            raise ValueError("to_lane in {'approved', 'done'} requires evidence")
        return self


class TransitionError(SpecKittyEventsError):
    """Raised when a status transition violates business rules."""

    def __init__(self, violations: Tuple[str, ...]) -> None:
        self.violations = violations
        super().__init__(f"Invalid transition: {'; '.join(violations)}")


# ---------------------------------------------------------------------------
# Section 4: Validation
# ---------------------------------------------------------------------------

# Unforced edge graph. Mirrors core's lane machine: ``allowed_targets()`` per
# state in ``src/specify_cli/status/wp_state.py`` of spec-kitty at pin
# 512567eee71e31bb39f580c4f7acf8b865e9d1b2, plus the package-only initial edge
# ``(None, planned)`` (core has no ``None`` lane). Core's write service is the
# write authority; this table is a read-side mirror, so edges are listed
# explicitly per state (blocked/canceled included) rather than derived.
_ALLOWED_TRANSITIONS: FrozenSet[Tuple[Optional[Lane], Lane]] = frozenset(
    {
        # Initial (package only)
        (None, Lane.PLANNED),
        # genesis
        (Lane.GENESIS, Lane.PLANNED),
        (Lane.GENESIS, Lane.CANCELED),
        # planned
        (Lane.PLANNED, Lane.CLAIMED),
        (Lane.PLANNED, Lane.BLOCKED),
        (Lane.PLANNED, Lane.CANCELED),
        # claimed
        (Lane.CLAIMED, Lane.IN_PROGRESS),
        (Lane.CLAIMED, Lane.BLOCKED),
        (Lane.CLAIMED, Lane.CANCELED),
        # in_progress
        (Lane.IN_PROGRESS, Lane.FOR_REVIEW),
        (Lane.IN_PROGRESS, Lane.APPROVED),
        (Lane.IN_PROGRESS, Lane.PLANNED),
        (Lane.IN_PROGRESS, Lane.BLOCKED),
        (Lane.IN_PROGRESS, Lane.CANCELED),
        # for_review
        (Lane.FOR_REVIEW, Lane.IN_REVIEW),
        (Lane.FOR_REVIEW, Lane.BLOCKED),
        (Lane.FOR_REVIEW, Lane.CANCELED),
        # in_review
        (Lane.IN_REVIEW, Lane.APPROVED),
        (Lane.IN_REVIEW, Lane.DONE),
        (Lane.IN_REVIEW, Lane.IN_PROGRESS),
        (Lane.IN_REVIEW, Lane.PLANNED),
        (Lane.IN_REVIEW, Lane.BLOCKED),
        (Lane.IN_REVIEW, Lane.CANCELED),
        # approved
        (Lane.APPROVED, Lane.DONE),
        (Lane.APPROVED, Lane.IN_PROGRESS),
        (Lane.APPROVED, Lane.PLANNED),
        (Lane.APPROVED, Lane.BLOCKED),
        (Lane.APPROVED, Lane.CANCELED),
        # blocked
        (Lane.BLOCKED, Lane.IN_PROGRESS),
        (Lane.BLOCKED, Lane.CANCELED),
        # done, canceled: terminal, no outgoing edges
    }
)


_REVIEW_REJECTION_FAMILY: FrozenSet[Tuple[Lane, Lane]] = frozenset(
    {
        (Lane.IN_PROGRESS, Lane.PLANNED),
        (Lane.FOR_REVIEW, Lane.PLANNED),
        (Lane.IN_REVIEW, Lane.PLANNED),
        (Lane.APPROVED, Lane.PLANNED),
    }
)


# Review-ref-gated rewinds (review_ref is required even when forced; since 11.5.0
# for_review -> in_progress also needs force, as it is not a core edge); see the
# module docstring section "Review-Ref-Gated Rewind Family" (spec-kitty-events#48).
_REVIEW_REF_GATED_REWINDS: FrozenSet[Tuple[Lane, Lane]] = frozenset(
    {
        (Lane.FOR_REVIEW, Lane.IN_PROGRESS),
        (Lane.IN_REVIEW, Lane.IN_PROGRESS),
        (Lane.APPROVED, Lane.IN_PROGRESS),
    }
)


def _is_review_rejection_pair(from_lane: Optional[Lane], to_lane: Lane) -> bool:
    """Return True iff (from_lane, to_lane) is in the review-rejection family.

    Bootstrap-planned (``from_lane is None``) is intentionally False so
    initial WP creation is never misclassified as a rollback.
    """
    if from_lane is None:
        return False
    return (from_lane, to_lane) in _REVIEW_REJECTION_FAMILY


@dataclass(frozen=True)
class TransitionValidationResult:
    """Result of validating a proposed status transition."""

    valid: bool
    violations: Tuple[str, ...] = ()


def validate_transition(payload: StatusTransitionPayload) -> TransitionValidationResult:
    """Validate a proposed status transition against business rules.

    This function NEVER raises exceptions for business rule violations.
    It always returns a TransitionValidationResult.

    Args:
        payload: The transition payload to validate.

    Returns:
        A TransitionValidationResult indicating whether the transition is valid,
        and any violations found.
    """
    violations: List[str] = []

    # Terminal lane check
    if payload.from_lane is not None and payload.from_lane in TERMINAL_LANES and not payload.force:
        violations.append(f"{payload.from_lane.value} is terminal; requires force=True to exit")

    # Review-rejection family guard. Force is required only for the family
    # member that is not an edge of core's lane machine (for_review -> planned).
    # The three edge members are valid unforced on their evidence, checked
    # below: force is an override, and an ordinary rejection must not carry it.
    # The message isolates ``force=True`` so consumers do not have to infer it.
    if (
        not payload.force
        and payload.from_lane is not None
        and _is_review_rejection_pair(payload.from_lane, payload.to_lane)
        and (payload.from_lane, payload.to_lane) not in _ALLOWED_TRANSITIONS
    ):
        violations.append(
            f"review-rejection rollback {payload.from_lane.value} -> "
            f"{payload.to_lane.value} requires force=True"
        )

    # Force check — if force is True, skip the edge check
    if not payload.force:
        if (payload.from_lane, payload.to_lane) not in _ALLOWED_TRANSITIONS:
            violations.append(f"Transition {payload.from_lane} -> {payload.to_lane} is not allowed")

    # Guard conditions (checked regardless of force). A forced review-rejection
    # family member needs no review_ref; an unforced one out of a review lane
    # does. The -> in_progress rewinds require review_ref either way.
    review_ref_required = (payload.from_lane, payload.to_lane) in _REVIEW_REF_GATED_REWINDS or (
        payload.from_lane in {Lane.FOR_REVIEW, Lane.IN_REVIEW, Lane.APPROVED}
        and payload.to_lane is Lane.PLANNED
        and not payload.force
    )
    if review_ref_required and (payload.review_ref is None or payload.review_ref.strip() == ""):
        violations.append(
            f"{payload.from_lane.value if payload.from_lane is not None else 'None'} "
            f"-> {payload.to_lane.value} requires review_ref"
        )

    if (
        payload.from_lane is Lane.IN_PROGRESS
        and payload.to_lane is Lane.PLANNED
        and (payload.reason is None or payload.reason.strip() == "")
    ):
        violations.append("in_progress -> planned requires reason")

    return TransitionValidationResult(
        valid=len(violations) == 0,
        violations=tuple(violations),
    )


# ---------------------------------------------------------------------------
# Section 5: Ordering
# ---------------------------------------------------------------------------


def status_event_sort_key(event: Event) -> Tuple[int, int, str, str]:
    """Deterministic sort key for status events.

    Delegates to :func:`spec_kitty_events.ordering.canonical_order_key`:
    ``(1 if clocked else 0, clock or 0, utc_timestamp_iso, event_id)``.
    """
    return canonical_order_key(event)


def dedup_events(events: Sequence[Event]) -> List[Event]:
    """Remove duplicate events by event_id, preserving first occurrence."""
    seen: Set[str] = set()
    result: List[Event] = []
    for event in events:
        if event.event_id not in seen:
            seen.add(event.event_id)
            result.append(event)
    return result


# ---------------------------------------------------------------------------
# Section 6: Reducer
# ---------------------------------------------------------------------------


class WPState(BaseModel):
    """Per-work-package current state from reducer."""

    model_config = ConfigDict(frozen=True)

    wp_id: str = Field(..., min_length=1)
    current_lane: Lane
    last_event_id: str = Field(..., min_length=1)
    last_transition_at: datetime
    evidence: Optional[DoneEvidence] = None


class TransitionAnomaly(BaseModel):
    """Records an invalid transition encountered during reduction."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(..., min_length=1)
    wp_id: str = Field(..., min_length=1)
    from_lane: Optional[Lane] = None
    to_lane: Optional[Lane] = None
    reason: str = Field(..., min_length=1)


class ReducedStatus(BaseModel):
    """Output of the reference reducer."""

    model_config = ConfigDict(frozen=True)

    wp_states: Dict[str, WPState] = Field(default_factory=dict)
    anomalies: List[TransitionAnomaly] = Field(default_factory=list)
    event_count: int = Field(default=0, ge=0)
    last_processed_event_id: Optional[str] = None


def _rollback_aware_order(
    group: List[Tuple[Event, StatusTransitionPayload]],
) -> List[Tuple[Event, StatusTransitionPayload]]:
    """Within a concurrent group, ensure reviewer rollbacks are applied last."""

    def _is_rollback(payload: StatusTransitionPayload) -> bool:
        return (
            payload.from_lane in {Lane.FOR_REVIEW, Lane.IN_REVIEW}
            and payload.to_lane == Lane.IN_PROGRESS
            and payload.review_ref is not None
        )

    non_rollbacks: List[Tuple[Event, StatusTransitionPayload]] = [
        (e, p) for e, p in group if not _is_rollback(p)
    ]
    rollbacks: List[Tuple[Event, StatusTransitionPayload]] = [
        (e, p) for e, p in group if _is_rollback(p)
    ]
    return non_rollbacks + rollbacks


def reduce_status_events(events: Sequence[Event]) -> ReducedStatus:
    """Reduce status events to per-WP current lane state.

    Pipeline: filter -> sort -> dedup -> rollback-aware reduce.
    Pure function, no I/O. Deterministic for any permutation.
    """
    # 1. Filter: keep only WPStatusChanged events
    status_events = [e for e in events if e.event_type == WP_STATUS_CHANGED]

    # 2. Sort: deterministic ordering
    sorted_events = sorted(status_events, key=status_event_sort_key)

    # 3. Dedup
    unique_events = dedup_events(sorted_events)

    if not unique_events:
        return ReducedStatus()

    anomalies: List[TransitionAnomaly] = []

    def _safe_lane(raw_lane: object) -> Optional[Lane]:
        if isinstance(raw_lane, Lane):
            return raw_lane
        if isinstance(raw_lane, str):
            try:
                return normalize_lane(raw_lane)
            except ValidationError:
                return None
        return None

    # 4. Parse payloads
    parsed: List[Tuple[Event, StatusTransitionPayload]] = []
    for event in unique_events:
        try:
            payload = StatusTransitionPayload.model_validate(event.payload)
            parsed.append((event, payload))
        except Exception as exc:
            payload_dict = event.payload if isinstance(event.payload, dict) else {}
            wp_id_raw = payload_dict.get("wp_id")
            wp_id = wp_id_raw if isinstance(wp_id_raw, str) and wp_id_raw else "<unknown>"
            anomalies.append(
                TransitionAnomaly(
                    event_id=event.event_id,
                    wp_id=wp_id,
                    from_lane=_safe_lane(payload_dict.get("from_lane")),
                    to_lane=_safe_lane(payload_dict.get("to_lane")),
                    reason=f"payload validation failed: {exc}",
                )
            )
            continue

    if not parsed:
        return ReducedStatus(
            anomalies=anomalies,
            event_count=len(unique_events),
            last_processed_event_id=unique_events[-1].event_id,
        )

    # 5. Rollback-aware reordering: group by (wp_id, lamport_clock); unclocked = singleton
    # Use insertion-order dict grouping to handle interleaving keys correctly.
    grouped: List[List[Tuple[Event, StatusTransitionPayload]]] = []
    grouped_by_key: Dict[
        Tuple[str, Optional[int], str], List[Tuple[Event, StatusTransitionPayload]]
    ] = {}
    for event, payload in parsed:
        # An unclocked event is never concurrent: it forms its own singleton group.
        key = (
            payload.wp_id,
            event.lamport_clock,
            event.event_id if event.lamport_clock is None else "",
        )
        grouped_by_key.setdefault(key, []).append((event, payload))
    for group in grouped_by_key.values():
        grouped.append(_rollback_aware_order(group))

    # 6. Sequential reduce with concurrent-group awareness
    wp_states: Dict[str, WPState] = {}

    for group in grouped:
        # Snapshot state at the start of each concurrent group.
        # Within a group, all events are validated against the snapshot,
        # and the last valid transition wins (overwriting earlier ones).
        snapshot: Dict[str, Optional[WPState]] = {}
        for _evt, p in group:
            if p.wp_id not in snapshot:
                snapshot[p.wp_id] = wp_states.get(p.wp_id)

        for event, payload in group:
            wp_id = payload.wp_id
            snapped = snapshot[wp_id]

            # Bootstrap-planned events are initialize-only. They may seed
            # initial PLANNED state but must never regress a WP that already
            # has a later lane recorded (issue spec-kitty-events#25).
            if is_bootstrap_planned_event(payload) and snapped is not None:
                current_lane_value = (
                    snapped.current_lane.value
                    if isinstance(snapped.current_lane, Lane)
                    else str(snapped.current_lane)
                )
                anomalies.append(
                    TransitionAnomaly(
                        event_id=event.event_id,
                        wp_id=wp_id,
                        from_lane=payload.from_lane,
                        to_lane=payload.to_lane,
                        reason=(
                            "bootstrap planned ignored: WP already "
                            f"initialized at {current_lane_value}"
                        ),
                    )
                )
                continue

            # Check from_lane matches state at group start
            expected_lane = snapped.current_lane if snapped else None
            if payload.from_lane != expected_lane:
                if payload.force:
                    # Historical/bootstrap migration events (e.g. frontmatter-to-JSONL
                    # backfill) legitimately carry mid-lifecycle from_lane values.
                    # StatusTransitionPayload requires a non-empty reason when
                    # force=true (see validator below), which provides the audit trail.
                    logger.warning(
                        "forced transition bypassing from_lane mismatch: "
                        "wp=%s event=%s expected=%s got=%s reason=%s",
                        wp_id,
                        event.event_id,
                        expected_lane,
                        payload.from_lane,
                        payload.reason,
                    )
                else:
                    anomalies.append(
                        TransitionAnomaly(
                            event_id=event.event_id,
                            wp_id=wp_id,
                            from_lane=payload.from_lane,
                            to_lane=payload.to_lane,
                            reason=(
                                f"from_lane mismatch: expected {expected_lane}, "
                                f"got {payload.from_lane}"
                            ),
                        )
                    )
                    continue

            # Validate transition
            validation = validate_transition(payload)
            if not validation.valid:
                anomalies.append(
                    TransitionAnomaly(
                        event_id=event.event_id,
                        wp_id=wp_id,
                        from_lane=payload.from_lane,
                        to_lane=payload.to_lane,
                        reason="; ".join(validation.violations),
                    )
                )
                continue

            # Apply transition (last valid in group wins)
            evidence = payload.evidence if payload.to_lane == Lane.DONE else None
            wp_states[wp_id] = WPState(
                wp_id=wp_id,
                current_lane=payload.to_lane,
                last_event_id=event.event_id,
                last_transition_at=event.timestamp,
                evidence=evidence,
            )

    # 7. Return
    return ReducedStatus(
        wp_states=wp_states,
        anomalies=anomalies,
        event_count=len(unique_events),
        last_processed_event_id=unique_events[-1].event_id,
    )
