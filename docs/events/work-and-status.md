---
title: Work and Status Events
description: The work-package lane-transition family and the append-only status diary reducer that together track where every work package sits on the kanban board.
doc_status: active
updated: 2026-12-17T00:00:00Z
type: Integration
kind: Reference
related:
  - events/mission-lifecycle
  - events/review-audit-decisions
---

# Work and Status Events

Work-and-status events record where each work package sits on the mission's
kanban board and how it got there. They are emitted by the Spec Kitty CLI as a
work package is claimed, worked, reviewed and finished, and are consumed by the
status snapshot (`status.json`), the mission dashboard, and the lifecycle
reducer.

Two modules cover this concern. `status.py` defines the single
`WPStatusChanged` event, the canonical lane vocabulary, transition validation
and a reference reducer. `diary.py` is the deterministic reducer over the
append-only `status.events.jsonl` diary — the on-disk log the CLI actually
writes and merges.

## Lane transitions — `status.py`

One event type carries every work-package lane change.

| Event type | Payload model | Meaning |
|---|---|---|
| `WPStatusChanged` | `StatusTransitionPayload` | A work package moves from one lane to another (`from_lane` → `to_lane`), with actor, optional force/reason and done-evidence. |

The canonical lane vocabulary is the `Lane` enum: `genesis`, `planned`,
`claimed`, `in_progress`, `for_review`, `in_review`, `approved`, `done`,
`blocked`, `canceled`. Two narrower sync projections exist for consumers that
need the coarser board — `SyncLaneV1` (`planned`, `doing`, `for_review`,
`done`) and `SyncLaneV2` (adds `approved`), reached through
`canonical_to_sync_v1` / `canonical_to_sync_v2`. `ExecutionMode` records
whether the transition happened in a `worktree` or `direct_repo`.
`StatusTransitionPayload` accepts a `doing` alias that resolves to
`in_progress`, and its `actor` may be a plain string or a structured
`{role, profile, tool, model}` dict, optionally with a fifth key `profile_source`
(`invocation`, `flag`, `agent_string`, `wp_frontmatter`, or null exactly when
`profile` is null; #263). Use `actor_label` for the canonical string form. See the [lane vocabulary](/api/lane-vocabulary/) for the full
transition semantics.

**Validation.** `validate_transition(payload)` returns a
`TransitionValidationResult` describing whether a `from_lane` → `to_lane` move
is permitted. Since 11.5.0 it checks core's lane machine (the unforced edges of
`wp_state.py` in spec-kitty, plus the package's initial `None` → `planned`
edge) and then the package's guard checks (`review_ref`, `reason` and evidence).
A move back to `planned` out of `in_progress`, `in_review` or `approved` (the
review-rejection family) needs no force; `for_review` → `planned` is not a core
edge and does. The write service is the write authority; the
package mirrors it. `force=True` bypasses the edge check, never the guards.

| from | unforced targets |
|---|---|
| `genesis` | `planned`, `canceled` |
| `planned` | `claimed`, `blocked`, `canceled` |
| `claimed` | `in_progress`, `blocked`, `canceled` |
| `in_progress` | `for_review`, `approved`, `planned`, `blocked`, `canceled` |
| `for_review` | `in_review`, `blocked`, `canceled` |
| `in_review` | `approved`, `done`, `in_progress`, `planned`, `blocked`, `canceled` |
| `approved` | `done`, `in_progress`, `planned`, `blocked`, `canceled` |
| `blocked` | `in_progress`, `canceled` |
| `done`, `canceled` | none (terminal) |

Moves off this graph, such as `for_review` → `done` or `for_review` →
`in_progress`, need `force=True` with a reason.

**Reducer.** `reduce_status_events` filters to `WPStatusChanged`, deduplicates,
applies rollback-aware ordering, and folds into a frozen `ReducedStatus` — a
`wp_states` map of `wp_id` → `WPState` (current lane, last event id, last
transition time, optional `DoneEvidence`), a list of `TransitionAnomaly`, an
`event_count` and `last_processed_event_id`. This is the reducer the mission
[lifecycle reducer](/events/mission-lifecycle/) delegates WP events to.

**Durability.** Journaled and reduced into durable work-package state.
`WPStatusChanged` is also projected onto the volatile Zeitgeist relay
(`VOLATILE_EVENT_TYPES` in `zeitgeist_attrs.py`) as a live lane moment.

## The status diary — `diary.py`

The diary reducer is the on-disk counterpart to `status.py`: it reads the
append-only `status.events.jsonl` log, one JSON object per line, and
materializes the kanban state the CLI writes as `status.json`. It is the module
with the most subtle ordering and merge rules, settling several precedence
corner cases for concurrent and rolled-back rows.

A diary file mixes two row shapes plus pass-through rows:

| Row shape | Discriminator | Parsed as | Meaning |
|---|---|---|---|
| Lane transition | no `kind`, no top-level `event_type` | `StatusEvent` | A work-package lane change (the diary form of `WPStatusChanged`). |
| Annotation | `kind: "annotation"` (`ANNOTATION_KIND`) | `InnerStateChanged` | A runtime-slot delta (`WPInnerStateDelta`) that does not move the lane. |
| Non-lane row | top-level `event_type`, or a retrospective lifecycle type | passed through | Protocol rows (e.g. `RetrospectiveCaptured`) carried unchanged, never folded. |

`parse_diary(rows)` partitions decoded rows into an `EventStream`
(`transitions` + `annotations`), raising `DiaryError` on a malformed row or an
unknown `kind`. `reduce(events)` is the entry point most consumers want; it
decodes, parses and folds in one call. `reduce_parsed(transitions, annotations)`
is the lower-level fold for callers that already hold parsed records (for
example a reader that resolves a legacy `mission_id` against `meta.json` first).

The fold is kind-partitioned, not a single timestamp-interleaved pass:
transitions are deduplicated by `event_id`, sorted by `(at, event_id)`, folded
with rollback-aware precedence, and annotations are applied as runtime-slot
deltas. The result is a `State` — `mission_slug`, `materialized_at`,
`event_count`, `last_event_id`, a `work_packages` map and a `summary` of lane
counts — which serializes via `to_dict()` to the exact `status.json` shape
(minus the CLI-side `retrospective` attachment).

An annotation's claim-triple writes are the exception to the annotations-after-transitions order. A `release_runtime_claim` never clears claim slots that a claim transition ordered after it by `(at, event_id)` wrote, and an `agent`, `shell_pid` or `shell_pid_created_at` replant never overwrites them: that later claim owns the whole triple, and the annotation's triple replants are skipped (a slot the claim did not write keeps the value the transitions left). An annotation ordered after the claim, or with no later claim, clears or replants as before. The annotation's other slots always fold after the transitions.

The fold reads only contract-typed scalars. A `wp_id` must be a JSON string on a transition and on an annotation. A `delta.release_runtime_claim` must be a JSON boolean or `null`: `true` releases the claim, and `false` or `null` does not. A JSON float in an `event_id`, `wp_id` or `at` is refused. Any other value makes the whole log unreducible (`DiaryError`) (#298).

Continuity, not lifecycle (13.0.0, spec-kitty#8177). A transition applies when its `from_lane` continues the lane in force; one that does not is dropped as inconsistent with the record, whatever kind of move it is, and a dropped real event is logged as a warning by the `spec_kitty_events.diary` logger (the row stays in the diary). Up to 12.0.0 a review rejection was exempt from continuity and won equal-`at` races (#69), so a stale rejection could reopen completed work; that ranking of a rejection above an approval is lifecycle semantics and is gone. A `migration:` seed never takes the lane from the recorded lifecycle, and a forced row is never dropped. This is an interim arrangement: Events records and keeps the record consistent, and does not decide which transitions are legitimate.

**Durability.** The diary is the durable, append-only source of truth for
work-package state; it is never rewritten, and rows for event types the reducer
does not know are passed through unchanged.

## See also

- [Lane vocabulary](/api/lane-vocabulary/) — the full lane set and permitted
  transitions.
- [Mission lifecycle events](/events/mission-lifecycle/) — the reducer that
  delegates WP reduction here.
- [Review, audit and decision events](/events/review-audit-decisions/) — the
  review events that drive backward lane transitions.
- [The Python package](/api/python-package/) — how to import, validate and
  reduce these events.
- [Ordering and reduction](/architecture/ordering-and-reduction/) — the ordering
  and dedup rules the reducers apply.

<!-- BEGIN GENERATED: schemas -->
## Schemas

- [Schema: status_transition_payload](/events/work-and-status/status_transition_payload/) — Payload for a WPStatusChanged event describing a lane transition.
<!-- END GENERATED: schemas -->
