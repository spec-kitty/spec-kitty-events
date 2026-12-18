# Compatibility Guide

**Current package version**: `13.0.0`

The on-wire envelope schema version is `3.0.0` and has been unchanged since
the cutover. The package version and the envelope schema version move
independently — see
[`contracts/versioning-and-compatibility.md`](contracts/versioning-and-compatibility.md).

`spec-kitty-events` is a fail-closed contract package. Released sections
below are ordered newest-first by the release that introduced them. An
unreleased `## Known gap (not yet closed)` section documents a gap no
release has closed yet; it carries no version number and precedes every
released section, regardless of when the gap it describes will close.

> The single declaration above is the only place this document states the
> package version; `tests/test_compatibility_doc.py` pins it to
> `spec_kitty_events.__version__`. Do not restate it in prose.

This document is the public compatibility policy for consumers of:

- `spec-kitty-events`
- `spec-kitty-saas`
- `spec-kitty`


## `13.0.0` — review rejections need no force; the status fold judges continuity, not lifecycle (breaking accept/reject and fold boundary)

`13.0.0` (spec-kitty#8177, spec-kitty-events#331) is a SemVer major under
`contracts/versioning-and-compatibility.md`: an event `12.0.0` rejected is now accepted, and the
status diary fold reduces some recorded logs differently. The envelope `schema_version` is
unchanged (`3.0.0`), as are the payload fields, the edge table and the `Lane` values.

**Interim arrangement.** Events records outcomes and keeps the record consistent; it does not
decide which Mission transitions are legitimate. The architectural disposition "Operation Event
Horizon" (the Captain, 2026-12-17) points to that allocation, which open-kitty/wayfinder ADR-0008
(proposed; not this repository's ADR-0008) carries: Charter supplies the lifecycle definitions,
Core executes transitions and adjudicates their legality and authority, Events records, and
projections interpret without re-adjudicating. Until ADR-0008 is accepted, wayfinder ADR-0006
(active) stands. `13.0.0` is a bounded interim correction in that direction (operator direction of
2026-12-18; earlier direction relayed by K4::Navigator, 2026-12-17). It reduces Events'
transition-legality role: it removes the fold's ranking of a rejection above an approval and adds
no rule about which moves may happen. The rules it leaves or adds in the fold are stated below:
the force exemption, the seed rules, the lane-named `approved -> X` ordering, and a
verdict-consistency rule that compares lanes only for equality. The transition validation still
held here is a remnant due for retirement, which a separate undertaking addresses.

### What changed

Breaking, accept boundary widened (`validate_transition`, and through it
`conformance.validate_event("WPStatusChanged", ...)` and `reduce_status_events`):

- `in_progress -> planned` (with a `reason`), `in_review -> planned` and `approved -> planned`
  (each with a `review_ref`) are valid **without** `force`. They are edges of core's lane
  machine; an ordinary review rejection no longer carries the break-glass override.
- `for_review -> planned` is not a core edge and still needs `force=True` with a `reason`.
- Forced events of all four moves stay valid, so recorded logs validate as before.

Breaking, fold boundary (`spec_kitty_events.diary.reduce` / `reduce_parsed`, the reducer core
uses, and both Java ports of it):

- **No kind of move is exempt from `from_lane` continuity.** A transition applies when its
  `from_lane` continues the lane in force; one that does not is dropped as inconsistent with the
  record, whatever its `at`. Of two transitions leaving the same lane, the one folded first in
  `(at, event_id)` order applies. Up to `12.0.0` the fold ranked a review rejection
  (`in_review -> planned | claimed | in_progress`, or a `for_review` exit with a `review_ref`) above
  a forward move: it was exempt from continuity and won equal-`at` races (#69). That ranking is
  lifecycle semantics and is gone. Consequences:
  - a stale rejection arriving after the WP reached `done` or `canceled` no longer reopens it;
  - a rejection racing an approval from the same `in_review` no longer wins by kind: the one folded
    first holds, and the other is dropped;
  - a `for_review` exit with a `review_ref` that does not continue the lane is dropped, as it would
    be without one.
- **A reconstruction seed has no lifecycle authority.** A `migration:` seed restating a rejection no
  longer holds the lane against the real approval that left the same `in_review` (spec-kitty#4941,
  spec-kitty-events#81, `10.4.3`; reversed by operator decision, 2026-12-18). The recorded event
  outranks the best-effort restatement in any order, as it already did for every other seed (#5967, #6061). The seed row stays in the log and
  still fills, per slot, the payload no real event wrote. A losing seed never writes its verdict
  over that of a seed holding the lane by a different move, so the lane and the verdict in force
  come from one recorded exit.
- **A dropped real event is logged.** The `spec_kitty_events.diary` logger emits a `WARNING` naming
  the `event_id`, the WP, the move and the lane in force. `State`'s shape is unchanged. A dropped
  seed is not logged, as losing to the recorded lifecycle is its expected outcome.
- Unchanged: a forced row is never dropped, and a real event may break continuity against a lane
  a seed set (a seed never may). Both exceptions wait on the semantics of exceptional records.

**Outcome to note: a recorded rejection can be dropped after an approval.** This is stated
whatever the operator rules on it; the ruling is pending.
- When a rejection and an approval left the same `in_review` and the approval is folded first, an
  **unforced** rejection no longer continues the lane. It is dropped, and the WP stays `approved`.
  Rework built on it (`planned -> claimed`, ...) drops in turn.
- Core's accept gate reads the folded lane, so it passes.
- A **forced** rejection still applies.
- Recovery needs no `force`. Once every clone reads with `13.0.0`, an unforced
  `approved -> planned` carrying a `review_ref` (valid since this release) continues the
  `approved` lane and re-applies the rejection. This is verified on the fold and the validator;
  core's write path for it is not verified.
- `12.0.0` gave `planned` in both cases.
- Once core writes rejections unforced on `13.0.0`, no rejection carries that exemption.
- Such a log needs two clones forking from one `in_review`. Within one clone core derives
  `from_lane` under its status lock. Core's merge driver turns the fork into a conflict whose text
  says to keep the rejection and redo the other line. The safeguard therefore sits with core's
  write and merge path, which is where wayfinder ADR-0008 (proposed) places it, and no longer in
  the fold. At core `56cfbeab` that safeguard has limits:
  - only the merge-driver path checks for forks (`consolidation/drivers.py`,
    `detect_concurrent_fork`). The stale-lane auto-rebase (`lanes/auto_rebase.py:386`) and the
    bookkeeping projection (`consolidation/bookkeeping_projection.py`) union the logs through
    `merge_event_log_texts` without that check;
  - the driver is defined in each clone's git config, so a clone without it falls back to git's
    own merge;
  - a refusal raises before the driver writes, so the conflicted file holds our side only. A plain
    `git add` and commit then drops the other clone's rejection.

  These are conditions on core's move to `13.0.0`, for core to meet: the fork check on every
  path that unions status logs, and a refusal that leaves both sides visible.
- Core's history holds no such case.

The first draft of this release instead added two lifecycle rules: "only `force` leaves `done` or
`canceled`", and a force condition on the `for_review -> planned` rollback. They were withdrawn
before release, in favour of removing the ranking they compensated for.

Fixtures:
- `wp-status-changed-unforced-{in-review,in-progress,approved}-to-planned-invalid` are replaced by
  `...-valid` ids (same payloads, moved to `edge_cases/valid/`, `min_version` `13.0.0`).
- New replay golden `status-diary-replay-terminal-lane-holds` (and its `-output`): stale rejections
  after `done` and `canceled` are dropped. The upcast corpus now also covers it.
- `status-diary-replay-seed-lane-authority-output` changes for WP04, WP06 and WP07, a rejection seed
  beside a real approval: `in_progress`/`changes_requested` becomes `approved`/`approved`
  (`min_version` `13.0.0`).
- `reduce_status_events` no longer records a `TransitionAnomaly` for the three unforced edges; its
  strict `from_lane` check is unchanged.

**Replay evidence.** The 874 `status.events.jsonl` logs in spec-kitty (core `87a8ee0a`, 4268 work
packages; four fixture logs that `12.0.0` already refuses excluded) reduce to the same state for
every work package under `12.0.0` and `13.0.0`. The new warning fires 20 times across 6 of those
logs, for rows `12.0.0` already dropped silently. The independent review of #331 reproduced the
equivalence on core `09c76ee6` for the first draft, and showed that un-forcing all 663 forced
`{in_progress,in_review,approved} -> planned` rows changes no lane. Of the 56 readable conformance
ledgers of the services (12 more are malformed by design), one reduces differently:
`interleaved/reconstruction-seeds` (a rejection seed beside a real approval).

### Migration

- **spec-kitty (core).** Core `main` pins `spec-kitty-events>=11.5.0,<12`; core #8319 (open)
  moves it to `>=12.0.0,<13`. Adopting `13.0.0` is core's own change, made deliberately, and
  needs:
  - **Core keeps forcing rejections for now** (the Captain, 2026-12-18): "Retain Core's current
    forcing behaviour for now. This is an interim implementation arrangement, not a ratification
    of the long-term semantics of force." Core's forcing currently follows `validate_transition`
    (`_wire_contract_allows_force_free`), which accepts the three edges unforced on `13.0.0`, so
    keeping it is part of core's move;
  - a pin across the second major (`>=13.0.0,<14`);
  - when the interim arrangement ends, a decision to write the three rejection edges unforced.
    Until then, the tests that assert `emit_force is True` on these edges keep holding only if
    core keeps forcing; otherwise they change too
    (`tests/specify_cli/cli/commands/agent/test_tasks_transition_core.py`,
    `tests/specify_cli/cli/commands/agent/test_tasks_backward_emit.py`);
  - updated docstrings in `tasks_transition_core.py` that justify the forcing by the wire
    contract (#3307);
  - a design decision on a second queued rejection (below).

  Measured impact: the independent review of #331 ran core's status, review, acceptance, migration
  and agent suites against `13.0.0` (via `PYTHONPATH`, core `09c76ee6`). 16 failures come from this
  release:
  - 13 from the unforced rejection edges, among them
    `tests/specify_cli/cli/commands/agent/test_2684_force_provenance.py` (3) and
    `test_move_task_durability.py::test_two_queued_rejections_preserve_each_exact_cycle_and_event`
    (2);
  - 3 from the seed reversal, which pin spec-kitty#4941: `tests/migration/test_verdict_provenance_backfill.py`
    and `tests/status/test_seed_lane_authority_consumer.py`.

  The queued-rejection case is a behaviour change, not only a test pin. Two `move-task` rejections
  of one `in_review` are serialised, so the second becomes `planned -> planned`. On `12.0.0` core
  forces it; on `13.0.0` it is written unforced, core's lane machine refuses it, and the command
  exits 1 with "Illegal transition planned -> planned". Core decides what a second rejection of an
  already-rejected WP should do: force it, skip it as already done, or refuse it with a clearer
  message. These numbers come from the reviewer's delegate; this release does not change core.
  The 13 failures from the unforced edges, and the queued-rejection change, assume core stops
  forcing. While it keeps forcing under the interim arrangement they do not arise; the 3 from the
  seed reversal do.

  Core's forcing exists for the SaaS ingestion endpoint (`spec-kitty-saas`, #3307), which dropped
  `force=False` rows. No server-side SaaS read or ingestion is planned as an open-kitty repository
  (operator, 2026-12-18); others may build one. The remaining readers on `12.x` are older core
  installs, which call the unforced rows invalid. The order in which core installs move to `13.0.0`
  is core's to settle.
- **Conformance consumers:** the three fixture ids above change, and the seed-lane-authority golden
  changes; register the new replay pair.
- **Events services (`service-v*`).** Both Java ports of the fold make the same removal (see
  `docs/changelog/unreleased-service/`): the read service's `StatusReducer` (`service/event-log`)
  and the write service's `TransitionFold` (`service/command-cli`).
  `StatusReducer.PORTED_EVENTS_VERSION` and the conformance manifest move to `13.0.0`, so the
  release gate (`scripts/release/check_service_events_version.py`) accepts a `service-v*` tag cut
  against this package. The write service's transition rules (`LaneMachine`, `Guards`) are
  unchanged: they copy core's lane machine and already accepted the three edges unforced.

Unaffected: the envelope and its `schema_version` (`3.0.0`), the payload fields, the edge table,
the `Lane` values, `reduce_status_events`' strict `from_lane` check, the Java binding's code, and
every log in which no transition breaks `from_lane` continuity.

### Remaining limitations

- A forced row is never dropped, so a forced late rejection still reopens a WP. What continuity
  means for an override, and for a `migration:` seed, needs the semantics of those exceptional
  records first; fully strict continuity is not attempted here. Measured on core's logs, it would
  change 50 work packages, through 1505 seed rows and 137 forced rows that do not continue the lane.
- The fold still drops rather than reports: a dropped real event is logged, not surfaced in
  `State`. The warning is a library-logger `WARNING`:
  - core's `--json` mode, which agents use, silences it;
  - in human mode it repeats on every fold, and core folds a log many times per command.
    Measured by the independent review: one human-mode `spec-kitty agent tasks status` on one
    real mission folded 37 times and printed each of its 11 warnings 37 times. All 11 concern rows
    `12.0.0` already dropped silently, so an upgrader sees them for history it cannot change.

  The package adds no suppression: a consumer that wants fewer lines filters the
  `spec_kitty_events.diary` logger, for example by level or by deduplicating on the `event_id`.
  A surfaced inconsistency report is left to the separate undertaking.
- Only the Python fold warns. Both Java folds (`StatusReducer`, `TransitionFold`) drop a row that
  does not continue the lane with no log at all, as they did before `13.0.0`.
- Rows that build on a dropped event fail continuity in turn, each with its own warning in the
  Python fold.
- `validate_transition` still decides transition legality (edges, guards, the review-rejection
  family), and the fold still orders a real `approved -> X` after its approval by lane name. Both
  are part of the retirement undertaking.

## `12.0.0` — event identifiers move to `org.open-kitty` (breaking, no alias)

`12.0.0` (spec-kitty-events#334; operator decision 2026-12-15) is a SemVer major. The
`spec-kitty.ai` domain is gone and the project moved to the Open Kitty organisation, so the two
domain-derived identifiers of the CloudEvents contract move to `org.open-kitty`. The envelope
`schema_version` is unchanged (`3.0.0`). The release also ships `11.5.1` (#298), which was set on
`main` but never tagged: read the `11.5.1` section below as well if you move from `11.5.0`.

### What changed

Breaking:

- **Event `type`s.** Every registered CloudEvents `type` `ai.spec-kitty.<name>.v<N>` is now
  `org.open-kitty.<name>.v<N>`, and the registry's `type_prefix` is `org.open-kitty`.
- **The `dataschema` base.** `urn:ai.spec-kitty:schema:` is now `urn:org.open-kitty:schema:`, in
  the registry, the composed row schemas and the `type`/`dataschema` patterns of the write and
  read envelope profiles (`envelope.schema.json`, `envelope.read.schema.json`).
- **No alias.** The decoder and validators refuse an event carrying an `ai.spec-kitty.*` type:
  `validate_cloudevent` reports `UNREGISTERED_TYPE`, and the Java binding's `Contract.entry`
  finds no entry. The bare envelope profiles reject the old `type` and `dataschema` by pattern.
- **The legacy `3.0.0` upcast** now produces `org.open-kitty.*` types and
  `urn:org.open-kitty:schema:` URNs; its input lines carry no prefix, so they upcast unchanged.

Unchanged: the payload (`data`) contracts and their field names, the event names and versions
after the prefix, the envelope `schema_version`, the legacy `3.0.0` row format that core's local
ledgers hold, and the Java package names.

### Why major

The `type` and `dataschema` values are the contract's identity: a consumer routes and validates
by them. Every producer and every consumer of the CloudEvents profile moves its accept/reject
boundary, and an event that `11.5.0` accepted is refused by `12.0.0`. The operator chose a clean
swap for this release, with no read-time alias or upcaster for the old values.

### Migration

- **Producers** emit `org.open-kitty.<name>.v<N>` and `urn:org.open-kitty:schema:<name>.v<N>` in
  the same release as their move to `12.0.0`.
- **Consumers** pinned below `12` (core pins `spec-kitty-events>=11.5.0,<12`) are not moved by
  this release; moving the pin is a deliberate change, made together with the producers it reads.
- **Stored CloudEvents** carrying the old identifiers fail closed under `12.0.0`. Rewrite each
  stored event's `type` and `dataschema` prefix before reading it with this version. Core's local
  ledgers hold legacy `3.0.0` rows without a prefix and need no rewrite.
- **Validators of the bare envelope profiles** take the new files from this release.

### Unaffected

Code that reads core's legacy `3.0.0` ledger rows through `diary.reduce`, `status.reduce` or the
upcaster's input side; the payload models and their schemas; and the services, whose assets
carry no event identifiers (`service-v0.1.0-rc.4` is consistent with this release).

## `11.5.1` — `diary.reduce` reads only contract-typed `wp_id`, `release_runtime_claim` and scalars (patch by operator ruling)

`11.5.1` (spec-kitty-events#298; operator rulings 2026-11-29 and 2026-12-01) is a **patch**
release. `diary.reduce` (and `parse_diary`, `StatusEvent.from_dict`,
`InnerStateChanged.from_dict`) now refuses, with `DiaryError` or `ValueError`, rows the Events
contract does not type:

- a `wp_id` that is not a string, on a transition or an annotation (a number, boolean,
  `null`, list or object). `11.5.0` keyed a transition by the raw value and an annotation
  by `str(wp_id)`;
- a `delta.release_runtime_claim` that is not a boolean (`1`, `"yes"`, `0`, `""`).
  `11.5.0` read it with `bool()`. `true` releases the claim; `false` and `null` (read as
  absent) do not;
- a JSON float in a transition's `event_id`, `wp_id` or `at`, or an annotation's `wp_id` or
  `at`.

No conformant row reduces differently, so the operator ruled it a patch. A writer that emits
such rows breaks the contract and fixes its writer. A log that already holds such a row, which
`11.5.0` read, now fails as a whole with `DiaryError`: repair the row (write `wp_id` as a string
and `release_runtime_claim` as a boolean) before upgrading. The folds read `false` as no
release, although the `wp.innerstate.changed.v1` schema narrows the field to `const: true`. The write service's fold
(`command-cli`) refuses the same rows, so the two read identical logs.

## `11.5.0` — `validate_transition` and `reduce_status_events` follow core's edge graph (minor by ruling D4; breaking accept/reject boundary)

`11.5.0` (spec-kitty-events#237; #231 item 4.6; maintainer ruling D4) is a **minor** release.
`validate_transition()` and, through it, `reduce_status_events()` now admit exactly the
unforced edges of core's lane machine (`src/specify_cli/status/wp_state.py` at spec-kitty
`512567eee71e31bb39f580c4f7acf8b865e9d1b2`) plus the package's own initial edge
`None -> planned`. Force semantics and the guard checks (`review_ref`, `reason`, evidence,
the review-rejection family) are unchanged; `force=True` still bypasses the edge check.

Unforced edges removed from the package (each is now reported as
`Transition X -> Y is not allowed` and, in a log, recorded as a `TransitionAnomaly`):

- `for_review -> approved`
- `for_review -> done`
- `for_review -> in_progress`
- `for_review -> planned`
- `in_review -> for_review`
- `genesis -> blocked`
- `blocked -> blocked`

Blocked and canceled are now explicit per-state edges, as in core. Producers must force the
removed moves with a non-empty `reason`, and with a `review_ref` where required
(`for_review -> in_progress`), as core does; or route through `in_review` for approval and
completion. The write service is the write authority; the package mirrors it.

Three packaged conformance fixtures changed to stay core-valid:

- `wp-status-changed-unforced-for-review-to-in-progress-with-review-ref-valid` and
  `lifecycle-wp-status-changed-summary-done-valid` keep their ids and stay valid, but the
  events are now forced (with a reason).
- `zeitgeist_attrs/valid/wp_status_changed_done_drops_evidence.json` (manifest id
  `wp_status_changed_done_drops_evidence`) is rerouted: `payload.from_lane` and
  `expected_attrs.from_lane` change from `for_review` to `in_review`; same id, still valid
  and unforced. Zeitgeist consumers' golden `expected_attrs` change with it.
- The unforced forms of the first two are registered as invalid, `min_version` `11.5.0`:
  `wp-status-changed-unforced-for-review-to-in-progress-with-review-ref-invalid` and
  `wp-status-changed-unforced-for-review-to-done-invalid`.

Also additive: `spec_kitty_events.status_log` exports the encoder refusal classes
`IntegerTooLarge`, `NonStringKey` and `UnsupportedValue` (subclasses of `StatusRowRefused`).

**Release classification.** Minor by ruling D4, although the unforced edge set narrows.
This is a **breaking accept/reject boundary**: envelopes that `11.4.0` accepted (for
example an unforced `for_review -> done`) are now rejected. It is a recorded exception to
`contracts/versioning-and-compatibility.md` (which classifies "previously-accepted envelope
rejected" as breaking), approved by the maintainer (ruling D4, 2026-11-09) and the operator
(DM-01M758AR, "Full D4"). Reason: the package mirrors core's write authority, and core
requires `force` on these edges (cf. core #6514). It supersedes the `10.5.2` "consumers MUST
NOT require force" guarantee for `for_review -> in_progress`. The changelog fragment is filed
under `Breaking`; precedent: `8.2.1` shipped a breaking entry without a major.

**Consumer impact beyond writers.**

- `spec_kitty_events.conformance.validate_event("WPStatusChanged", ...)` runs
  `validate_transition` and now rejects these unforced moves.
- `reduce_lifecycle_events` delegates to `reduce_status_events` and is affected too.
- Historical append-only logs that hold these unforced moves (they exist in real mission
  logs) now reduce differently in `reduce_status_events`: the event becomes a
  `TransitionAnomaly` and the WP stays in its earlier lane. `diary.reduce` /
  `spec_kitty_events.status.reduce` (the reducer core uses) applies no edge check and is
  unchanged, so the two package reducers can now disagree on such history. `force=True`
  applies to new events only; existing history cannot be rewritten.
- Whether spec-kitty-saas ingress validates `WPStatusChanged` with `validate_event` or reduces
  with `reduce_status_events` is not verifiable from this repo. Consumers must pin `11.5.0`
  deliberately, and the central CLI-SaaS contract
  (`spec-kitty-saas/contracts/cli-saas-current-api.yaml`) must record the narrowed
  acceptance (follow-up: #258).
- Encoder (`spec_kitty_events.status_log`): oversized integers now raise `IntegerTooLarge`
  instead of `NonFiniteNumber`; `NonStringKey` is a deliberate narrowing (core's
  `serialize_event_line` coerces `int`/`float`/`bool`/`None` keys through `json.dumps` and
  writes the row, as the `11.4.0` encoder did; unreachable from `json.loads`); and on 3.11+
  the session-duration bytes for some malformed timestamps change (the 3.11 `fromisoformat`
  port is used everywhere, core-exact).

### Also in 11.5.0: the optional `profile_source` key on the structured status actor (additive)

`diary.decode_actor`, which every status read goes through (`parse_diary`, `reduce`,
`reduce_parsed`, `materialize`, `StatusEvent` / `InnerStateChanged` `from_dict`), accepts
the structured actor `{role, profile, tool, model}` as before, **or** those four keys plus
`profile_source` (spec-kitty-events#263; core spec-kitty/spec-kitty#6721, #6400).
`profile_source` says where `profile` came from: one of `invocation`, `flag`,
`agent_string`, `wp_frontmatter`, or `null`, and it is `null` exactly when `profile` is
`null`. The rule is core's `specify_cli.status.models.decode_actor`. Everything else stays
fail-closed: an unknown key, an unknown source, a non-string source, a source without a
profile and a `null` source with a profile raise `ValueError` (a `DiaryError` in a
reduction). The decoded 5-key dict keeps all five keys; the reduced snapshot still records
the actor's `tool` (else `role`), so a 5-key row reduces exactly like its 4-key form.

The producer contract follows: the `actorbinding` member of `lane.transitioned.v1` and
`wp.innerstate.changed.v1`, and the registry's lifted `actor` `legacy_schema` of both
types, gain the optional `profile_source` member with the same vocabulary and the same
null rule (`dependentSchemas`); the composed write, read and legacy schemas are
regenerated. The Python and Java CloudEvents validators read these files, so both
bindings accept an upcast 5-key row. The `dataschema` URNs and `registry_version` (`1.1.0`)
are unchanged: the member is optional and a 4-key binding is valid as before.
`StatusTransitionPayload.actor` stays an open `Union[str, Dict]` (its description now names
the fifth key); tightening it would refuse dict actors it accepts today.

New fixtures: the producer rows `rows/valid/lane.transitioned.v1.profile_source.json` and
`rows/valid/wp.innerstate.changed.v1.profile_source.json`;
`rows/invalid/lane.transitioned.v1.profile_source_unknown.json` (`enum`),
`…profile_source_without_profile.json` and `…profile_source_null_with_profile.json`
(`anyOf`); `rows/invalid/wp.innerstate.changed.v1.profile_source_without_profile.json`
(`anyOf`); `rows/legacy_invalid/lane.transitioned.v1.profile_source_unknown.json`; the
status-diary replay golden `status-diary-replay-with-profile-source` (and `-output`),
`min_version` `11.5.0`; and eleven upcast corpus cases (`edge/structured-actor-profile-source*`,
`cli/lane.transitioned.v1.profile_source`, `cli/wp.innerstate.changed.v1.profile_source`, `diary/status_diary_with_profile_source.00[1-6]`).
No existing fixture or corpus case changes. The packaged gate
`spec_kitty_events.conformance.test_status_actor` pins that the decoder and the
`actorbinding` and legacy actor schemas give the same verdict on every structured actor in those fixtures.

**Release classification.** Additive: every actor `11.4.0` accepted is still accepted with
the same result; only actors it refused are now accepted. It is a **forward-compatibility
boundary for logs**, though: a reader on `11.4.0` or earlier (or on an older copy of the
producer-contract schemas) refuses a 5-key row and fails the whole reduction. Committed
status logs are shared across clones, so a writer must not emit `profile_source` until
every reader of those logs is on `11.5.0`; core does this with an explicit
`spec-kitty-events` floor bump in #6721 rather than a capability probe. The events-domain
services (`service-v*`) mirror core's decoder at `service/core-pin.json` and keep their
own gate (`command-cli` refuses to write the 5-key actor, `event-log` reads only the
4-key one); they move on their own line.

### Also in 11.5.0: a `ledger_append` refusal over an existing ledger (additive)

New fixture: `ledger_append/invalid/invalid_payload_existing_ledger.json` (manifest id
`ledger-append-invalid-payload-existing-ledger`, `min_version` `11.5.0`, the release that adds it;
the behaviour it pins has held since `append_event` shipped in `10.8.0`). It appends the
`invalid_payload` input over the well-formed ledger `{"prior": 1}\n` and pins
`LedgerValidationError` with the ledger left byte-identical (#279). Until now every validation
refusal started from an absent file, so a binding that opened, truncated or rewrote the ledger
before validating passed them all. The packaged runner `test_ledger_append` also checks each
document's keys against the fixture README and that every `LedgerTornTailError` document carries
a torn ledger (#280).

**Release classification.** Additive: no validator, schema or accept/reject boundary moves, and
the Python reference already behaves this way. A second binding that writes before it validates
now fails the new document; that is the contract it was already held to.

### Also in 11.5.0: a later claim owns the claim triple over any earlier annotation (behavioural fix)

`diary.reduce_parsed` folds annotations after every transition. Since spec-kitty#7794 (#299),
an earlier `release_runtime_claim` has not cleared the slots a later real `planned -> claimed`
wrote. Since #297, no earlier annotation of any kind overrides them, and the rule covers
every claim-triple write (`agent`, `shell_pid`, `shell_pid_created_at`).

The order is `(at, event_id)`. On an equal `at` only a string transition id is compared, and
any other id orders before the annotation. When a real (non-seed) transition after the
annotation wrote any slot of the triple, the annotation's own triple replants are skipped,
and that later claim owns the triple. Example: `{agent: stale}` at t4, then a claim by codex
with pid 222 at t5. This reduced to `agent=stale, shell_pid=222` and now reduces to
`agent=codex, shell_pid=222`.

Unchanged:
- An annotation ordered after the claim.
- An annotation with no later claim.
- Every slot outside the triple.
- Seed restatements, which never take ownership.

A slot that a partial later claim did not write keeps the value the transitions left (#316).

New and changed fixtures:
- The `status-diary-replay-claim-release-order` replay and its golden output gain WP03, an
  agent replant before a later claim (`codex`/444).
- Upcast cases `status_diary_claim_release_order.008` and `.009`.
- The service's fold-differential corpus now also compares claim slots. It is not packaged.

**Release classification.** This is a fix with no schema, envelope or accept/reject change.
The reduced claim triple changes only for logs where an annotation's claim-triple write is
ordered before a later claim. The old result paired one claimant's agent with another's pid.
Core's tested flows write no such log (#313), though the shape is reachable through
`move-task --agent/--shell-pid` and the runtime-state backfill.

**Second bindings.** A reducer binding must order every annotation's claim-triple writes
against the claim writes, as `_later_claim_writes` and `_apply_annotation_delta` do. The
write service's `AnnotationFold` is the Java reference. Such a binding must pass the updated
replay golden.

### Adopting 11.5.0

- **Writers and replayers of status events:** audit moves out of `for_review` other than
  `-> in_review`, `-> blocked` and `-> canceled`, and `genesis -> blocked`/`blocked -> blocked`;
  send them with `force=True` and a reason, or fix the lane path.
- **Status readers (core, SaaS, tools that reduce `status.events.jsonl`):** take `11.5.0`
  before any writer emits `profile_source`; a reader that inspects the actor dict must
  allow the fifth key. **Writers:** emit `profile_source` only once every reader of the log
  has `11.5.0` as its floor, and never a source without a profile.
- **Conformance consumers:** refresh the three fixtures above (including the Zeitgeist golden `expected_attrs`) and register the two new invalid
  ones; the Java binding has no transition validator and is unaffected beyond its version.
  Also register the #263 fixtures listed above (seven producer rows, the
  `status-diary-replay-with-profile-source` pair and the eleven upcast corpus cases); the Java
  binding runs the corpus cases. A `ledger_append` binding registers
  `ledger-append-invalid-payload-existing-ledger` (#279).
- **Status readers that inspect `agent` / `shell_pid`:** a claim-triple annotation ordered before
  a later claim no longer shows through it (#7794, #297). Refresh the
  `status-diary-replay-claim-release-order` pair and the two new upcast cases.

## `11.4.0` — the events-side write core: status-row encoding and status-transition parity (minor)

**Never tagged.** `11.4.0` was set on `main` but never tagged or published; its changes first
ship in a release as `11.5.0`, together with the `11.5.0` entry above (#196). A consumer that
pinned a `main` SHA at `11.4.0` under the programme's SHA pins already has them. The
`min_version` `11.4.0` fixtures are unchanged.

`11.4.0` (spec-kitty-events#160, #161 and #155, the events-side write core) is a
**minor** release, and it is **additive**: no existing model, envelope, schema, fixture or
reducer changes its accept or reject boundary. Every envelope that was accepted before is
still accepted and every one that was rejected is still rejected. The on-wire envelope
schema stays `3.0.0`, `validate_strict_envelope` still requires it, and the
`status.py` and `diary.py` modules are unchanged since `11.3.0`, so the status diary's
order and folding are unchanged.

What is new:

- **`spec_kitty_events.status_log`**, the public Python reference for one
  `status.events.jsonl` row: `sanitize_status_row()` (recursive PII removal, then session
  timestamps replaced by their integer-second duration) and `encode_status_row()` (the
  sanitized row as core-compatible ASCII JSON plus one LF). Two protocol rules deliberately
  diverge from core: a non-finite number is refused instead of being written as
  `NaN`/`Infinity`, and mixed naive/aware session times are refused with a named error
  instead of leaking core's `TypeError`. The refusals are `StatusRowRefused`,
  `NonFiniteNumber` and `SessionTimesNotSubtractable`.
- **Interpreter-independent session-timestamp parsing.** `status_log` parses
  session timestamps with CPython 3.11's exact `datetime.fromisoformat` grammar on
  every supported interpreter. Python 3.11+ calls `fromisoformat` after the shared
  shape normaliser, exactly as before; Python 3.10 (the declared floor) uses an
  internal port of that grammar whose oracle is the same CPython 3.11 vector set as
  the Java `PyIsoDateTime` binding
  (`service/domain-model/src/test/resources/pyisodatetime/vectors.json`). On 3.10,
  basic-format dates (`20260101`), ISO week dates (`2026-W01-1`), hour-only (`+05`)
  and second/fraction offsets, reduced precision, comma fractions and any
  single-character date/time separator now yield the same `session_duration_s` that
  core's 3.11 interpreter writes, so the encoded bytes no longer depend on the
  interpreter version.
- **The `status_append` conformance family**
  (`conformance/fixtures/status_append/`, 20 valid and 5 invalid cases): each document pairs
  an input row with the exact line the writer must produce, or with the refusal it must
  raise and the core behaviour the protocol deliberately diverges from.
  `scripts/conformance/generate_status_append.py` generates the lines from the pinned core
  commit and `--check`s the committed cases without writing.
- **The status-transition parity corpus**
  (`conformance/status_transition_parity/`, 266 cases): language-neutral `(prior log,
  tasks files, request) -> outcome` documents for the lane authority (`domain`), the edge
  write bodies (`edge`) and replay, fold, persistence and acknowledgement over HTTP
  (`service`). `oracle: core` documents are generated by running core at pinned
  `512567eee71e31bb39f580c4f7acf8b865e9d1b2`; the hand-written documents are
  `oracle: protocol`. `unreachable.json` records the guard reasons no wire request can
  reach. `scripts/conformance/generate_transition_parity.py` regenerates the corpus and
  `--check`s it, and `service.yml`'s `write-core-parity` job runs that drift check.
  A unit may carry the optional `implementationEvidencePresent` (boolean or null), and the
  packaged `case.schema.json` is closed (`additionalProperties: false`) on the unit, so a
  consumer that validates against its own copy of the schema from an earlier release rejects
  the five cases that use the key: refresh that copy from this release. `unreachable.json` no
  longer carries a `partial` entry for `implementation_evidence_required`; the `partial`
  object may be empty or absent.
  Eight `wp-window-*` cases (`oracle: protocol`, #229) carry `policy_metadata.wp_window`, the
  window-opening record of core's `status-event-wp-window` contract: they pin that the write
  service appends the value as sent and never refuses on it, and that a retry whose value differs
  conflicts on its event id. They use only fields the case
  schema already allows; the package's event schemas keep `policy_metadata` an open object.

**Release classification.** Minor, because everything is additive: a new public module, a
new fixture family and a new corpus. Nothing is removed, renamed or retyped, so no consumer
of the existing event contracts needs a code change.

### Adopting 11.4.0

- **spec-kitty (core):** nothing is required for the event contracts. Widen the pin to
  `11.4.0` within the existing `<12` range when the write core's service is adopted; core
  keeps writing `status.events.jsonl` itself until then.
- **The write service and other writers of `status.events.jsonl`:** produce rows with
  `encode_status_row()` (or an equivalent port), and check them against the `status_append`
  family; the Java encoder in `service/command-cli` is held to the same bytes. On Python
  3.10 the encoder accepts core's 3.11 session-timestamp grammar, so rows written there
  carry the same `session_duration_s` as rows written on 3.11 and later. The
  status-transition parity corpus is the language-neutral acceptance set for the lane
  authority and its edge and service layers.
- **Java binding consumers:** the package version tracks the binding through
  `checkVersionMatchesPyproject`; rebuild `java/` against the version you pin. No binding
  contract changed.
- **Read-only consumers of envelopes and reducers:** nothing changes; the envelope profile,
  the strict schema version and the reduced shapes are the same as `11.3.0`.

## `11.3.0` — CloudEvents envelope profiles, the full type registry, the legacy-row upcaster and a Java binding (minor)

`11.3.0` (spec-kitty-events#92, step 2 of the Mission Write API, spec-kitty/spec-kitty#6117)
is a **minor** release. It completes the non-normative CloudEvents contract that `10.5.0`
started. Every existing 3.0.0 envelope, payload and fixture that was accepted before is
still accepted, and every one that was rejected is still rejected. The on-wire envelope
schema stays `3.0.0`, `validate_strict_envelope` still requires it, producers keep
emitting it, and the status-diary reducer's order and folding are unchanged. ADR 0001 is
now Accepted with every question decided (2026-10-27).

What is new:

- **The full type registry.** Every type in `STRICT_EVENT_TYPES` (26) now has exactly one
  entry with a `transport` mapping from the 3.0.0 envelope. Eight types have no CLI legacy
  form and are new: `mission.started.v1`, `mission.completed.v1`, `mission.cancelled.v1`,
  `mission.closed.v1`, `mission.phase.entered.v1`, `wp.review.rolledback.v1`,
  `harness.observed.v1` and `work.observed.v1`. Their `data` schemas are pinned to the
  payload models. The lane type lifts its repeated members and publishes the `doing` to
  `in_progress` mapping. The registry now has 36 entries, and its `INTERIM` markers are
  lifted.
- **Two envelope profiles.** `envelope.schema.json` is the write profile: a ULID `id`, with
  `lamportclock` and `nodeid` required. The new `envelope.read.schema.json` is the read
  profile. It accepts clockless rows and legacy UUID ids, and it declares the 3.0.0
  envelope's remaining fields as extensions (`buildid`, `causationid`, `correlationid`,
  `projectuuid`, `projectslug`, `datatier`). `row_schema(type, profile=...)` and the
  committed `composed/read/` schemas compose the read profile.
- **`spec_kitty_events.cloudevents`.** It provides:
  - `upcast()` and `upcast_line()`, which read a legacy row as a CloudEvent. The supported
    forms are the 3.0.0 envelope, the diary lane and annotation rows, and the CLI
    lifecycle, decision, journal and retrospective rows.
  - `canonical_bytes()`.
  - `validate_cloudevent()`, a non-normative validator beside `validate_strict_envelope`.
  - `diary_row()`, the lane and annotation decode.

  The upcaster is deterministic, invents nothing and never rewrites a row. In permissive
  use, an unmappable row passes through with a named issue; in strict use, it raises
  `UpcastError`. The row-level contract is in `docs/architecture/cloudevents-envelope.md`,
  section 9.
- **The upcast corpus** (`producer_contract/fixtures/upcast/`). It holds 363 legacy lines,
  each with its context, expected outcome, issue codes and golden canonical CloudEvent. The
  packaged gate runs it, including equal reduced state for every status-diary replay
  fixture.
- **A Java binding** (`java/`, Java 25, not published). It reads the same registry, schemas
  and corpus in place and reproduces every golden byte for byte. `make test-java` runs it
  as part of `make test-full`.

**What moves inside the non-normative contract.** `10.5.0` allowed this contract to change
in a minor release. Three things change:

- The `dataschema` base is now `urn:ai.spec-kitty:schema:`, replacing the placeholder
  `https://schemas.example.invalid/spec-kitty/`. This changes every `dataschema`, every data
  schema `$id`, and the write profile's `dataschema` pattern.
- The lane data schema gains an optional `summary` member, which the 3.0.0 `WPStatusChanged`
  payload carries.
- `legacy_row_form_schema()` raises `RegistryError` for a type with no CLI legacy form.

This package knows of no released producer that writes the placeholder base. `10.5.0` required
producers to keep emission gated until each consumer validates, and no `4.0.0` row is
accepted on a live path. That is why the change is minor. A producer that does write the
placeholder base must switch to the URN.

`registry.json` moves from `registry_version` `1.0.0` to `1.1.0`. It gains `envelope_schemas`,
a `transport` block on every entry and the `transport_envelope` shape, and an entry's `legacy`
may now be `null`. A registry reader that assumed `legacy` is always an object must handle
`null`.

**Java binding note.** It uses Jackson 3 (`tools.jackson`), because json-schema-validator
3.x is built on it; the plan named Jackson 2.

**Release classification.** This is a minor release because the new types, schemas,
functions and corpus are additive, and only non-normative artifacts change. The major
release is the ADR 0001 Phase 4b cutover (`12.0.0`, in which strict accepts `4.0.0` beside
`3.0.0`). It is a separate change, and the later retirement of `3.0.0` is another major
(ADR question 3b).

### Adopting 11.3.0

- **spec-kitty (core):** bump the lock to `11.3.0` within the existing `<12` range (cf.
  spec-kitty/spec-kitty#6602). No code change is needed until core adopts the shared
  reader. The core merge-driver change (ADR 0001, "Compatibility") still has to ship before
  any writer emits CloudEvents.
- **spec-kitty-saas:** nothing changes, because ingress still validates `3.0.0`.
- **Java consumers (Mission Status Read API, the write core):** build `java/` from source,
  and run its corpus test against the package version you pin.
- **Producers writing CloudEvents rows:** validate against `composed/rows/` (the write
  profile) and use the URN `dataschema`.

## `11.2.1` — one schema-version source, gate and build invalid fixtures (patch)

`11.2.1` changes no accept or reject boundary. `strict._REQUIRED_SCHEMA_VERSION` now reads
`lifecycle.SCHEMA_VERSION` (same value), and `GatePassed`, `BuildRegistered` and
`BuildHeartbeat` gain invalid conformance fixtures that pin behaviour the models already had.

### Adopting 11.2.1

- Nothing to change. Widen the pin to `spec-kitty-events>=11.2.1,<12` to run the new fixtures.

## `11.2.0` — decision-timeout producer row and RACI actor-id sentinels (minor)

`11.2.0` is additive. It adds one producer-row kind, `run.decision.timeoutexpired.v1`, and
exports two RACI actor-id sentinel constants; no existing accept boundary moves. The envelope
`schema_version` stays `3.0.0`, and the payload model `DecisionTimeoutExpired` is unchanged.

### What changed

- New producer-row registry entry, `data` schema, composed row and legacy schemas, and row
  fixtures for `ai.spec-kitty.run.decision.timeoutexpired.v1` (legacy discriminator
  `DecisionTimeoutExpired`).
- The row accepts what core's `TimeoutExpiredPayload` writes, so it is wider than the package
  payload in two places: `actor_id` may be null or absent (in `actor` and in each
  `escalation_targets` item), and `raci_snapshot` is any object. Both are pinned by a test;
  converging `actor_id` is #131, gated on core always setting it (spec-kitty/spec-kitty#6445).
- New constants `HUMAN_IN_CHARGE_ACTOR_ID = "human-in-charge"` and
  `UNKNOWN_ACTOR_ID = "UNKNOWN"` (module `decision_significance`, re-exported from the package),
  with valid fixtures `significance_evaluated_sentinel_actor` and
  `decision_timeout_expired_sentinel_actors` (`min_version` `11.2.0`).

### Mapping rule for producers

R2 still refuses a null, empty or absent `actor_id`. A producer that resolves a RACI binding
with no `actor_id` maps it before emitting (operator ruling 2026-10-19):

- an inferred `human` binding gets `HUMAN_IN_CHARGE_ACTOR_ID` (the built-in `human-in-charge`
  agent profile, the human operator);
- any binding that cannot reasonably be attributed to the human operator (`llm` or `service`
  with no id) gets `UNKNOWN_ACTOR_ID`.

The sentinels are conventions, not validation: any other non-empty `actor_id` stays valid.

### Adopting 11.2.0

- Widen the pin to `spec-kitty-events>=11.2.0,<12`. Nothing else is needed unless you
  validate producer rows of this kind or import the sentinels.
- Producers writing the timeout row validate against
  `producer_contract/composed/rows/run.decision.timeoutexpired.v1.row.schema.json`.

## `11.1.0` — decision-significance events and lifecycle conformance breadth (minor)

`11.1.0` is additive. It adds two event types and fixtures; no existing accept boundary
moves, following the `6.1.0` new-event-type precedent. The envelope `schema_version` stays
`3.0.0`. `STRICT_EVENT_TYPES`, `MISSION_NEXT_EVENT_TYPES` and the support matrix are unchanged.

### What changed

- New event types `SignificanceEvaluated` and `DecisionTimeoutExpired`, with the models
  `RaciRoleBinding` and `ResolvedRaciSnapshot` (module `decision_significance`).
- New fixture categories `decision_significance` and `lifecycle` (valid, invalid, replay),
  with `min_version` `11.1.0` on the new decision fixtures.
- Test and fixture coverage: lifecycle invalid fixtures, a lifecycle replay golden, and
  `WPStatusChanged` lane and `summary` breadth (#62).
- The lifecycle replay golden pins existing reducer behaviour: an unknown event type is counted in `event_count` and changes no state.

### Adopting 11.1.0

- Widen the pin to `spec-kitty-events>=11.1.0,<12`. Nothing else is needed if you do not use the new types.
- Import the new types from `spec_kitty_events.decision_significance`.
- Every `RaciRoleBinding` needs a non-empty `actor_id`: the top-level `actor` and the nested bindings in `raci_snapshot` and `escalation_targets`. Null, absent or empty is refused (operator ruling; narrower than core's `RACIRoleBinding`, which allows None, e.g. inferred RACI defaults).
- `raci_snapshot` is typed as `ResolvedRaciSnapshot`, so a dict that is not a resolved RACI binding is refused (core types it `dict[str, Any]`).
- Consumers of the producer row `run.significance.evaluated.v1` see no change.
- The new types are not in `STRICT_EVENT_TYPES`, so `validate_strict_envelope` still rejects them as unknown (same as `ReviewerSelfApproval`).

### Deliberate difference from the producer row and core (R2)

The package requires a non-empty `actor_id` on `RaciRoleBinding`. Core's `RACIRoleBinding`
and the `run.significance.evaluated.v1` producer row both allow a null or absent `actor_id`.
A payload that core emits with a null `actor_id` is refused by this package. The producer row
is unchanged. A core follow-up must make core always set `actor_id` before adopting these models.

## `11.0.0` — decision reopen, core-shaped glossary contracts, optional envelope clock (breaking)

`11.0.0` is a SemVer major. It reconciles the package with what core actually writes
into its local ledgers (spec-kitty/spec-kitty-events#120). The envelope `schema_version`
is unchanged (`3.0.0`); the wire envelope did not move, only what the package accepts and
how it folds. Fixtures added or rewritten for this release carry `min_version` `11.0.0`.

### What changed

Breaking:

- **Glossary payloads adopt core's emitted shapes.** All seven existing glossary payload
  models were renamed, retyped or reshaped. Old field names are not accepted beside the
  new ones (no aliases). See the field map below.
- **`SemanticConflictEntry` is removed** and `semantic_conflict_entry.schema.json` is
  deleted. `GlossaryFinding` (with `GlossaryConflictType`, `SenseRef`) replaces it.
  `ReducedGlossaryState` is re-keyed: term candidates by `term`, senses by
  `(scope, term_surface)`, clarifications correlated by `conflict_id`; the old
  conflict list is replaced by `semantic_checks` and `generation_blocks`.
- **`LOCAL_ONLY_EVENT_TYPES` is removed** from the package root and `__all__`, as 10.8.0
  announced. `from spec_kitty_events import LOCAL_ONLY_EVENT_TYPES` now raises `ImportError`.
- **`Event.lamport_clock` is optional** (`Optional[int]`, default `None`, `>= 0` when
  present), and `schemas/event.schema.json` no longer lists it as required. Code that
  reads `event.lamport_clock` as an `int` must handle `None`.
- **The DecisionPoint reducer allows the reopen deferred -> resolved** (an `invalid_transition`
  before). A reduced state now always carries `reopened_from_deferred` (a bool).

Additive:

- `StepCheckpointed` is registered (payload `StepCheckpointedPayload`, committed schema,
  conformance maps, member of `GLOSSARY_EVENT_TYPES`). The package now has one more event type.
- `spec_kitty_events.ordering.canonical_order_key` and `node_order_key`: one deterministic
  key `(1 if clocked else 0, clock or 0, timestamp, event_id)` for mixed clocked and
  unclocked streams. Every in-package ordering site uses it.
- `reduce_decision_point_records(records, *, strict=True)`, `DECISION_POINT_TERMINAL_REOPEN`
  (`{(deferred, resolved)}`) and `DecisionPointFoldError`: a read-side fold over the ledger
  records `append_event` writes.
- New anomaly kind `unfoldable_terminal_combination`.
- New packaged fixtures: core-shaped glossary records, `StepCheckpointed`, DecisionPoint reopen
  streams, `ordering/`, unclocked envelopes and `ledger_append` cases for full
  DecisionPoint envelopes and glossary records.
- Packaging fix: conformance fixtures that earlier wheels omitted (`ordering/`,
  `timestamp_semantics/`, `dossier/replay/canonical_output_snapshot.json`,
  `zeitgeist_attrs/README.md`) are now shipped, and `tests/test_wheel_contents.py` guards it.

### Why major

The glossary renames and type changes flip the accept/reject boundary for every glossary
producer and reader. The `lamport_clock` change widens the envelope contract. The reopen
changes what a previously-`invalid_transition` stream reduces to. The removal of
`LOCAL_ONLY_EVENT_TYPES` breaks every importer. No committed replay behaviour changed:
existing reducer goldens differ only by the added `reopened_from_deferred: false` key.

### Unaffected

Consumers that never touch glossary events, `lamport_clock` as a required int, the
reopen path or `LOCAL_ONLY_EVENT_TYPES`; the envelope wire format (`schema_version`
`3.0.0`); the strict profile, which still requires `lamport_clock`; every non-glossary
payload contract; and `GlossaryStrictnessSet`, which is unchanged.

### Unclocked envelopes

An envelope with `lamport_clock = None` is valid for local ledgers. It orders before all
clocked envelopes, by `(timestamp, event_id)`, matching ADR 0001's total order
(`total_order.order_key`, `contracts/total-order.md`), where every clockless row sorts
first. It is never concurrent with another envelope
and always forms a singleton group. It is **not** valid for the durable journal or
TeamSpace ingress: `validate_strict_envelope` still requires `lamport_clock`, and the
clock-required surfaces (`work_replay`, `WorkObservation`, `HarnessObservation`) refuse an
unclocked envelope with a clear error. `merge` raises on unclocked input. The exported
`status_event_sort_key` now returns the 4-tuple
`(1 if clocked else 0, lamport_clock or 0, utc_timestamp_iso, event_id)`, where the time part is the instant in UTC, instead of a 3-tuple.
`project_uuid` stays required.

### Decision reopen

One Resolved(deferred) plus one Resolved(resolved) for a decision fold to RESOLVED in
either file order, using the resolved event's answer and time. The reduced state sets
`reopened_from_deferred = True` and emits no anomaly. An Overridden is legal only after
the effective resolve. Any other multi-Resolved set (two deferred, deferred plus
canceled, three Resolved) reports `unfoldable_terminal_combination` for each extra, and
the first Resolved by the canonical key stands. An Overridden before the effective resolve
reports `invalid_transition`.
`reduce_decision_point_records` raises `DecisionPointFoldError` on the latter under
`strict=True`.

### Migration

**Producer (including core).**
- Write the full `Event` envelope for DecisionPoint events. `lamport_clock` may be omitted
  for local ledgers; keep it for the journal and TeamSpace.
- Build glossary records in the new shapes (field map below).
- Import glossary names from the flat `spec_kitty_events.glossary` module (there is no
  `glossary.events` submodule), using the `*Payload` names.
- Drop any `LOCAL_ONLY_EVENT_TYPES` import. Raise the pin to `>=11,<12`.

**Reader / projector.**
- Treat `lamport_clock` as optional; order with `canonical_order_key`. Update any code that
  unpacks `status_event_sort_key`, which now returns 4 elements.
- Do not pass unclocked envelopes to `merge` or `work_replay`.
- Read `ReducedGlossaryState` through its new keys:
  - `term_candidates[term]`
  - `term_senses[(scope, term_surface)]`
  - `checkpoints[step_id]`
- Read `ClarificationRecord.conflict_id`; its `semantic_check_event_id` may be `None`.
- Fold ledger records with `reduce_decision_point_records`. Accept `reopened_from_deferred`
  and the new anomaly kind.

**Binding author.** Implement the ordering key and the unclocked rules, then run the new
`ordering`, `decisionpoint` reopen, `glossary` and `ledger_append` fixtures.

### Glossary field map (old 10.8.0 -> new 11.0.0)

| Model | Old -> new |
|---|---|
| `GlossaryScopeActivatedPayload` | remove `scope_type`; add `run_id` |
| `TermCandidateObservedPayload` | `term_surface` -> `term`; `step_id` -> `source_step`; `actor` -> `actor_id`; remove `scope_id`, `step_metadata`; add `extraction_method`, `context`, `run_id` |
| `SemanticCheckEvaluatedPayload` | `conflicts` -> `findings` (`GlossaryFinding`); `severity` -> `overall_severity`; recommended action `pass` -> `proceed`; remove `scope_id`, `step_metadata`; add `run_id`, `blocked` |
| `GenerationBlockedBySemanticConflictPayload` | remove `conflict_event_ids`, `blocking_strictness`, `step_metadata`; add `conflicts` (`GlossaryFinding`), `strictness_mode`, `effective_strictness`, `run_id` |
| `GlossaryClarificationRequestedPayload` | remove `scope_id`, `actor`; add `run_id`, `conflict_id`; `semantic_check_event_id` is optional but never empty |
| `GlossaryClarificationResolvedPayload` | remove `mission_id`, `clarification_event_id`, `selected_meaning`; add `conflict_id`, `term_surface`, `selected_sense` (`SenseRef`), `resolution_mode`, `provenance`; `actor` is now an object (`actor_id`, `actor_type`, `display_name`) |
| `GlossarySenseUpdatedPayload` | remove `mission_id`, `scope_id`, `before_sense`, `after_sense`, `reason`; add `scope`, `new_sense`, `update_type`, `provenance`; `actor` is now an object |
| `StepCheckpointedPayload` | new: `mission_id`, `run_id`, `step_id`, `strictness`, `scope_refs`, `input_hash`, `cursor`, `retry_token` |
| `GlossaryStrictnessSetPayload` | unchanged |

The envelope `schema_version` is unchanged (`3.0.0`).

## `10.8.0` — local-ledger write contract; `LOCAL_ONLY_EVENT_TYPES` deprecated

`10.8.0` is a SemVer minor, additive. A new module, `spec_kitty_events.persistence`,
exports `append_event(event, path)`, the reference write path for a local JSONL ledger,
along with `build_record`, `serialize_record` and the `LedgerAppendError` /
`LedgerValidationError` / `LedgerTornTailError` refusals.
- It accepts a canonical `Event`, a flat dict carrying `event_type`, or a registered
  payload model.
- It validates fail-closed (`strict=True`) and refuses unknown types.
- It appends `json.dumps(record, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"`
  with one `O_APPEND` write. For JSON-native records these bytes are identical to
  core's local fallback append.
- The new `ledger_append` conformance fixtures (min_version `10.8.0`) pin those bytes,
  so every binding is held to the same lines.

`LOCAL_ONLY_EVENT_TYPES` was **deprecated** in 10.8.0 and is removed in `11.0.0`. It stayed
exported, empty and silent (no runtime warning) through 10.x. `MissionReopened`,
`FollowUpRecorded` and `GlossarySenseUpdated` are canonical. The envelope
`schema_version` is unchanged. No existing export, schema or fixture changed, and
consumers that do not import `persistence` are unaffected.

**Core adoption:** core's guard also imports `spec_kitty_events.glossary.events`, which this
package does not provide, so core's `EVENTS_AVAILABLE` stays `False`. Core keeps its local
fallback until it drops or rewrites that import. The fallback's line bytes already equal
`append_event`'s for JSON-native records, and core's existing call shape `(event, path)` is
unchanged. This follow-up belongs to core.
(ledger-write-contract-seam; spec-kitty/spec-kitty-events#118)

## `10.7.0` — mission-lifecycle event schema + fixture reconciliation

`10.7.0` is a SemVer minor, additive. Three mission-lifecycle events core emits now
have committed JSON Schemas and conformance fixtures: `MissionReopened` and
`FollowUpRecorded` (previously model-layer-only — no schema, no fixtures) are now
schema-backed, and a new `ReviewerSelfApproval` payload is modelled in the lifecycle
layer (`project_lifecycle`), mirroring the committed `producer_contract` row. No existing
event type, model, schema, or fixture changed; the package adds nothing it imports from
`spec-kitty`/`-saas`/`-tracker`/`-runtime`. Consumers on `10.6.0` are unaffected; the new
contracts gate from `10.7.0`. (mission-lifecycle-reconciliation; spec-kitty/spec-kitty-events#119)

## `10.6.0` — subtask status vocabulary with terminal `skipped`

`10.6.0` is a SemVer minor, additive. `WPInnerStateDelta.subtasks` is now typed
`Mapping[str, SubtaskStatus]`, where `SubtaskStatus` is the active `Lane` values plus
`skipped` (the vocabulary the `wp.innerstate.changed.v1` schema already declared).
Readers that previously raised on a `skipped` subtask now parse and re-serialize it.
`not_applicable` is an input alias normalized to `skipped` at parse and never emitted.
`Status` now aliases `SubtaskStatus` (it aliased `Lane`); every previous value still
parses. `is_terminal_subtask()` treats `done` and `skipped` as terminal. The on-wire
envelope version stays `3.0.0`; no schema file changed.

## `10.5.3` — packaged total-order contract copy re-synced

`10.5.3` (spec-kitty-events#110) is a packaging patch. The total-order contract
shipped inside the wheel (`spec_kitty_events/producer_contract/total-order.md`) is a
byte-for-byte copy of the canonical `contracts/total-order.md`; a documentation fold
(#108) updated the canonical file's ADR-0001 back-reference to "Accepted" but not the
packaged copy, so the two drifted. This release re-syncs the copy. No validator,
schema, fixture or behaviour change; the envelope schema stays `3.0.0`.

## `10.5.2` — review-ref-gated rewinds documented in the status contract

> Partly superseded by `11.5.0`: `for_review -> in_progress` is no longer force-exempt and
> now needs `force=True` (with a reason and a `review_ref`). `in_review -> in_progress` and
> `approved -> in_progress` are unchanged.

`10.5.2` (spec-kitty-events#48) is a documentation and contract-clarification patch.
The `-> in_progress` rewinds from `for_review`, `in_review` and `approved` form a
second family, separate from the review-rejection family (`* -> planned`). They are
force-exempt: `force` is neither required nor needed, and consumers MUST NOT require
it. They are gated on a non-empty `review_ref`, which is required whether or not the
event is forced. A missing or blank `review_ref` yields a violation containing
`requires review_ref`. Forcing a rewind skips the status diary's `from_lane`
continuity check, so a stale forced `approved -> in_progress` could reopen a WP that
is already `done`; keeping the edges unforced keeps that check in force.

No validator change and no reducer behaviour change; the envelope schema stays
`3.0.0`. Nine conformance fixtures pin the family. The `10.5.1`, `10.4.x` and `#69`
rulings, `force`, and the Lamport `reduce_status_events` path are unchanged.

## `10.5.1` — status-diary reducer: a real departure from `approved` outranks a clock-ahead approval

`10.5.1` (spec-kitty-events#101, for spec-kitty/spec-kitty#4941) is a patch-level
behaviour change to `spec_kitty_events.diary.reduce` / `reduce_parsed`. The
snapshot shape and the envelope schema `3.0.0` are unchanged; only lane and
verdict values on certain clock-skewed logs differ. When a WP's real
`approved -> …` departure (a reviewer's `approved -> in_progress` rejection, or
an `approved -> done`) carried an earlier `at` than the `in_review -> approved`
approval it left — a reviewer whose clock ran ahead, or a teammate's approval row
arriving through `git pull` and the status-log union merge driver, which also
orders by `at` — the reducer sorted the departure before its own approval. At
that position the WP was still `in_review`, so arm-(ii) `from_lane` continuity
dropped the departure as causally stale and the stale-looking approval won: a
rejection recorded after an approval was silently lost and the WP stayed
`approved`. Now a non-seed departure from `approved` has its **sort** `at` lifted
to the `at` of the approval it followed (`_order_transitions` /
`_approved_departure_sort_at`), pairing each WP's departures to its approvals in
`(at, event_id)` order, so the departure sorts after its approval and arm (ii)
applies it. The stored `at` is never changed.

This generalises the `10.4.6` (spec-kitty-events#87) equal-`at` tie-break to the
later-`at` case; the equal-`at` behaviour and the un-skewed case are unchanged
(the lift is a no-op whenever no approval is later than its departure). The
`10.4.5` (spec-kitty#6061), `10.4.4` (spec-kitty#6058), `10.4.3`
bare-sibling (spec-kitty-events#81) and `#69` `from_lane`-continuity rulings,
real-against-real arbitration, `force`, seedless logs and the Lamport
`reduce_status_events` path are all unchanged. Consumers whose logs contain a
departure from `approved` recorded under clock skew may need to re-materialize
snapshots to pick up the corrected lanes.

## `10.5.0` — producer row schemas, the producer registry and the total order

`10.5.0` (spec-kitty-events#92, step 2 of the Mission Write API; spec-kitty/spec-kitty#6185
needs it) is a **minor**, additive release. No existing contract changes: every envelope,
payload and fixture that was accepted before is accepted now, and every one that was
rejected is rejected. The on-wire envelope schema `3.0.0` is unchanged, and
`validate_strict_envelope` still requires it. Nothing here is a reducer change.

What is new:

- **`spec_kitty_events.producer_contract`**: a registry of the 27 row kinds the Spec Kitty
  producer emits (`ai.spec-kitty.<name>.v1`), one self-contained JSON Schema (2020-12) per
  kind for the CloudEvents `data` member, a minimal envelope schema for rows the producer
  writes, and loaders. `row_schema()` composes the schema of a whole CloudEvents line of one
  type; `legacy_row_form_schema()` composes the schema of the persisted legacy line from the
  same data schema and the registry's lifted members, so no schema is authored twice.
- **Producer conformance fixtures** under `producer_contract/fixtures/rows/`: valid
  CloudEvents lines with their legacy rows, invalid lines that each pin the path and keyword
  they must fail on, and invalid legacy lines.
- **`spec_kitty_events.total_order`** and `contracts/total-order.md`: the total order over
  rows in CloudEvents form (Lamport clock, then time, then id, then source; clockless rows
  first), a reference implementation, and thirteen fixtures (the nine worked examples of
  #6185 and four edge cases).
- Packaged tests, so `pytest --pyargs spec_kitty_events.conformance` runs both fixture sets.

What this release does not do, and #92 keeps: the envelope validator and the upcaster for
legacy rows, the legacy fixture corpus, the full type registry, a Java binding, the reducer
sort-key switch, and the `3.0.0` to `4.0.0` envelope cutover with its major release.

**Status: non-normative.** The schemas, the registry and the order are published ahead of
the cutover release of ADR 0001 (Accepted 2026-10-15; the cutover is not yet released). No consumer or producer gates on them:
`schemaversion` `4.0.0` is the CloudEvents form and the strict profile does not accept it.
Per the versioning contract a new event type is additive, and a minor version does not
make an unknown type safe for every consumer: a producer must keep emission of these types
gated until each intended consumer can validate it.

**Interim choices, awaiting maintainer confirmation.** They come from the spec-kitty
operator for #6185: the type prefix `ai.spec-kitty`; ordering option C with `source` as the
final tie-break; ULID-only ids for new events; snake_case `data` members; `actor` and
`executionmode` as extension attributes; `.vN` new-type versioning; the type names and
lifted members; and a placeholder `dataschema` base URI
(`https://schemas.example.invalid/spec-kitty/`) kept in one registry field until a domain
the project controls is named. The prefix and the base are part of every type string and
`dataschema`, so changing either after emission is breaking.

**Between this release and the cutover** the schemas, the registry and the order are
non-normative and may change in a minor release, announced in `CHANGELOG.md`; only the
cutover release fixes them. Consumers should pin the exact version they validated against.

**Roles.** Producers: nothing changes until you choose to emit; the schemas are the
contract to write against. Consumers: nothing changes; the `3.0.0` and diary readers and
the reducer are untouched. Local-CLI compatibility is not weakened.

## `10.4.6` — status-diary reducer: an equal-`at` `approved -> done` settles its approval

`10.4.6` (spec-kitty-events#87) is a patch-level behaviour change to
`spec_kitty_events.diary.reduce` / `reduce_parsed`. The snapshot shape and the
envelope schema `3.0.0` are unchanged; only lane and verdict values on certain
migrated logs differ. When a WP's real `in_review -> approved` and its
`approved -> done` shared the same `at` and the `done` sorted before the
approval by `event_id`, the reducer dropped the `done` (arm-(ii) continuity saw
it leave `approved` while the WP was still `in_review`) and did not count it as
building upon the approval, so the approval was judged bare and a later
rollback-shaped `migration:` seed reopened the WP. Now a real `approved -> …`
sorts after its same-`at`, same-WP approval (`_order_transitions`), so arm (ii)
continuity applies the `done` and the WP's final setter is the `done` event
rather than a bare approval; the later rollback-shaped seed then has no
bare-sibling approval to contest — the WP stays `done`/`approved`. The sort
tie-break is the whole fix; `_is_bare_sibling` is unchanged (it still returns
`False` for a non-approval setter like the `done`).

Ordering changes only when a same-WP, same-`at` real approval exists; the
`10.4.5` (spec-kitty#6061), `10.4.4` (spec-kitty#6058) and `10.4.3`
bare-sibling (spec-kitty-events#81) rulings, real-against-real arbitration,
`force`, seedless logs and the Lamport `reduce_status_events` path are
unchanged. Consumers with non-terminal migrated missions whose approval/done
pairs share a timestamp may need to re-materialize snapshots to pick up the
corrected lanes.

## `10.4.5` — status-diary reducer: a rollback-shaped seed never takes a lane against the real lifecycle

`10.4.5` (spec-kitty/spec-kitty#6061) is a patch-level behaviour change to
`spec_kitty_events.diary.reduce` / `reduce_parsed`. The snapshot shape and the
envelope schema `3.0.0` are unchanged; only lane, actor and verdict values on
migrated logs differ. A rollback-shaped `migration:` seed (a restatement of a
rejection, e.g. `in_review -> in_progress` with a `changes_requested` verdict)
used to take the lane through the rollback exemption whatever the WP's real
lifecycle, reopening a `done` WP or overriding a later compatibility repair.
Now:

- **R1, arriving.** A rollback seed applies only when its `from_lane` continues
  the lane in force. Exceptions: its bare sibling approval (a non-rollback
  `-> approved` from the same lane that no real event left `approved` after),
  an earlier rollback seed in force, and `force`. A rollback seed that loses is
  a continuity loser, so its payload still folds (`10.4.4`), also at an equal
  `at`.
- **R2, setter.** An applied rollback seed yields the lane to a real event, as a
  forward seed does, except to its bare sibling approval. The WP is no longer
  stranded at the seed's lane by a later real claim or `done`.
- **R3.** A seed never uses the forward-seed-setter exemption.
- Equal `at` follows from R1 and R2: the outcome no longer depends on which
  `event_id` sorts first. Real-against-real arbitration, `force` and logs with
  no seeds are unchanged, as are the `10.4.3` bare-sibling ruling and the
  `10.4.4` seed-owns-its-verdict ruling.

Verdict change in the losing-seed pair: a rejection seed that loses, then an
approval seed that loses (a synthetic case: the 079 setup followed by a later
approval seed; no mission in the spec-kitty corpus has it, and the real 079
keeps `changes_requested`), now records `approved` (the later
cycle's verdict folds); `10.4.4` recorded `changes_requested` because the
rejection seed had taken the lane and owned the verdict.

Consumers with non-terminal migrated missions may need to re-materialize their
snapshots to pick up the corrected lanes. New golden replay
`status-diary-replay-seed-lane-authority`.

## `10.4.4` — status-diary reducer: a reconstruction seed that loses the lane contest still folds its unwritten payload

`10.4.4` (spec-kitty/spec-kitty#6058) is a patch-level behaviour change to
`spec_kitty_events.diary.reduce` / `reduce_parsed`. The snapshot shape is
unchanged; only slot values on migrated logs differ. A `migration:`
reconstruction seed whose `from_lane` does not continue the lane in force used
to be dropped whole, losing the claim attribution (`agent`, `shell_pid`,
`shell_pid_created_at`) and the backfilled `review_result` the migration was
minted to preserve. Now:

- A seed dropped by the `from_lane` continuity rule folds each claim slot that
  no real event has written, using the same acceptance as an applied
  `planned -> claimed` (`shell_pid` and `shell_pid_created_at` when not `None`,
  `agent` when non-empty), and folds its `review_result` when no real event has
  written one (a real verdict, or the explicit `None` of a verdict-less
  `in_review` exit, counts as written).
- A real event's value always stands for its slot, whichever side of the seed it
  sorts. A real write of `shell_pid` voids a seed-supplied
  `shell_pid_created_at`, so a live pid is never paired with a legacy baseline.
- A seed that loses a same-timestamp contest to a rollback folds nothing, and a
  losing seed never changes `lane`, `actor`, `last_event_id`,
  `last_transition_at` or `force_count`.
- Real events in a log with no seeds are unchanged from `10.4.2`. A seed that is
  applied behaves as in `10.4.2` too, with one exception (I3): a real `shell_pid`
  write voids a seed-supplied `shell_pid_created_at`, whether the seed was applied
  or folded, so a later real claim carrying a pid but no baseline no longer keeps
  the seed's baseline.
- Two seeds sharing an `event_id` with different content resolve by content (the
  canonical-minimum row) rather than by file order. Real events keep
  first-occurrence deduplication.

Out of scope at `10.4.4`: a rollback-shaped seed such as
`in_review -> in_progress` still applied through the rollback exemption. Closed
in `10.4.5` (spec-kitty/spec-kitty#6061).

## `10.4.3` — status-diary reducer: a backfilled rejection is never overwritten by a bare concurrent approval

`10.4.3` (spec-kitty/spec-kitty#4941) closes the remaining `approval after
rejection` sibling of the `10.4.0` (#69) / `10.4.1` (#5967) reducer fixes
(`spec_kitty_events.diary.reduce` / `reduce_parsed`). `10.4.1` added a seed
exemption so a reconstruction seed (`migration:` actor) as current setter does
not reject a WP's later real lifecycle. That exemption was unconditional: it
also lifted arm (ii)'s `from_lane`-continuity drop when the seed was itself a
committed **rejection**. The hazard: a backfilled rejection cycle leaves the WP
in `in_progress` (the rejection branched off `in_review`), then a bare
`in_review -> approved` approval carrying **no rework** between it and the
rejection branches off that same `in_review` state. It is causally concurrent
with the rejection, not a rework following it, yet the seed exemption let it
win — the WP resolved to `approved` with verdict `approved` when it should have
stayed in the reclaimed lane with verdict `changes_requested`. The fix narrows
the seed exemption: it lifts the drop only for a seed that is a forward
restatement, never for a seed that is a rollback/rejection. A seed restating a
rejection keeps the rejection's authority (arm (ii) still drops the concurrent
approval, regardless of its wall-clock `at`); only a non-rejection seed (e.g.
`planned -> claimed`) still yields to the real lifecycle. The `10.4.1` #5967
cases are unaffected — their seeds are not rollbacks and their real setters (a
cancel, a rework claim) are not seeds. Like its predecessors this corrects a
**defect** in the `reduce()`/`reduce_parsed()` consumer role — a rejected WP
silently resurfacing as `approved` was never a contracted outcome — so it is a
bug fix, not a promised-behavior change. The envelope contract is untouched (no
wire shape, required field, or forbidden-key change), so the on-wire schema
version stays `3.0.0`; the patch bump conservatively flags the corrected
reducer output for consumers that pin conformance goldens. Exemptions are
otherwise unchanged: a rollback event is authoritative and always applies, and
`force=True` is the deliberate break-glass override.

## `10.4.1` — status-diary reducer: `from_lane` continuity now holds for every current setter, not only a rollback

`10.4.1` (spec-kitty/spec-kitty#5967) completes the `10.4.0` (#69)
`status.events.jsonl` reducer fix (`spec_kitty_events.diary.reduce` /
`reduce_parsed`). `10.4.0` dropped a causally-stale forward transition (whose
`from_lane` did not match the lane in force) **only while the current lane had
been set by a review rollback**. Two further split-brain shapes escaped that
narrow gate because the current setter was itself a forward transition: a
lead's pushed `in_progress -> canceled` overwritten by a teammate's stale
`in_progress -> for_review` (current setter = the cancel), and a reviewer's
pushed `in_review -> planned` rejection the implementer had already reclaimed
(`planned -> claimed -> in_progress`) overwritten by a second reviewer's stale
`in_review -> approved` (current setter = the rework claim). In both the stale
event's `from_lane` does not match the lane in force, so arm (ii) of
`_should_apply_event` now enforces `from_lane` continuity for **all**
non-rollback setters rather than special-casing a rollback setter. This is a
strict superset of the `10.4.0` rule: every verdict it produced is preserved,
and the delta is exactly the newly-dropped stale non-rollback-setter cases.
The change also shifts the tie-break for any two divergent transitions that
fork from a common base lane toward causal continuity (the first-sorted fork
wins, a concurrent later-`at` fork off the same base is dropped), consistent
with the module's Lamport/causal direction and still fully deterministic under
the total `(at, event_id)` sort. Like `10.4.0` this corrects a **defect** in
the `reduce()`/`reduce_parsed()` consumer role — a pushed cancel or rejection
silently reverting was never a contracted outcome — so it is a bug fix, not a
promised-behavior change. The envelope contract is untouched (no wire shape,
required field, or forbidden-key change), so the on-wire schema version stays
`3.0.0`; the patch bump conservatively flags the corrected reducer output for
consumers that pin conformance goldens. Exemptions are unchanged: a rollback
event is authoritative and always applies, and `force=True` is the deliberate
break-glass override.

## `10.4.0` — status-diary reducer: a causally-concurrent rejection is never overwritten by a later approval

`10.4.0` (spec-kitty/spec-kitty-events#69) fixes the `status.events.jsonl`
reducer's (`spec_kitty_events.diary.reduce`) rollback-precedence
arbitration. Before this release, a reviewer's `in_review -> planned`
rejection could be silently overwritten by a stale `in_review -> approved`
approval that carried a later wall-clock `at` -- the arbitration only
compared timestamps that were EXACTLY equal, so any later-`at` forward
transition won unconditionally regardless of which branch it causally
followed. Two defects, both closed: (1) `_is_rollback_event` recognized only
`-> in_progress` as a rollback target, missing the canonical
`move-task --to planned` rejection shape; (2) the precedence check never
fired for a later (non-equal) timestamp. The fix adds a from-lane-continuity
rule: a forward transition never overwrites an already-applied rollback
unless its `from_lane` matches the lane the rollback left the WP in --
i.e. it must have causally followed the rollback, not branched off the same
prior `in_review` state. A genuine rework chain after a rejection (e.g.
`planned -> claimed -> ... -> approved`, each step's `from_lane` matching the
prior `to_lane`) is unaffected and still reaches `approved`. This corrects a
**defect** in the `reduce()`/`reduce_parsed()` consumer role: a rejected WP
silently reverting to `approved` was never an intended, contracted outcome a
consumer could rely on, so restoring the correct precedence is a bug fix, not
a change to a promised behavior. The envelope contract is untouched (no wire
shape, required field, or forbidden-key change), so the on-wire schema version
stays `3.0.0` per
[`contracts/versioning-and-compatibility.md`](contracts/versioning-and-compatibility.md);
the package minor bump conservatively flags the corrected reducer output for
consumers that pin conformance goldens. Every downstream consumer of the
reducer (the CLI's `status.reducer`, the SaaS repo dossier) inherits the
corrected precedence automatically; the new packaged conformance fixture
pair `status-diary-replay-concurrent-reject-beats-approve[-output]` pins the
corrected outcome for consumers that verify against the conformance suite.

## `10.3.0` — bounded cross-mission coordination messages (new volatile family)

`10.3.0` (spec-kitty/spec-kitty-events#54) adds one volatile event type,
`CoordinationMessage`, to the `zeitgeist_attrs` vocabulary: the bounded
cross-mission message contract the planning#2163 spike demonstrated, over
the existing relay transport. Additive for every existing consumer: no
existing event type, payload field, or frame shape changes, and consumers
that do not know the new type treat it exactly as they treat any
`UnknownVolatileEventTypeError` today. Consumers that pin the volatile
vocabulary by name (SaaS attr-key validation, Slack rendering) must adopt
this version (or later) before any producer sends the type — the same
rollout order rule as `10.2.0`'s `summary` attr. `contract_version` rides
as an explicit attr and both codec directions reject an unknown version
with a named error, so a future revision of this payload shape can never
be silently misinterpreted. `sender_agent_id` is an untrusted
logical-agent label; the authenticated principal stays server-derived and
`FORBIDDEN_COORDINATION_KEYS` fails closed on any payload that claims it.
Payload contract only — no runtime send tool exists or is advertised
(spec-kitty#4269 is the future producer). `10.3.0` rather than an
in-place `10.2.0` amendment because `scripts/check_version_not_amended.py`
spends a version once it has been declared on main, adopted or not.

## `10.2.0` — dedicated inline `summary` attr for `WPStatusChanged`

`10.2.0` (spec-kitty/spec-kitty#4327, events#60) gives a WP transition's
moment a bounded, human-readable gist: `StatusTransitionPayload` gains an
optional `summary` field — a producer-supplied one-line gist of the
transition — and `WPStatusChanged` joins `SUMMARY_SOURCE_EVENT_TYPES`, so
its zeitgeist projection carries the bounded derived `summary` attr (the
same pattern the `*Completed` and Ops invocation kinds already use).
Additive in both directions: old producers omit the field and old frames
still decode (the attr key is optional on decode, like every derived
summary; the payload field is optional, `extra="forbid"` unchanged). The
raw `summary` field is `UNBROADCAST_FIELDS`-local alongside `reason`, so
no frame shape that was accepted or rejected before changes behavior.
Producers (the CLI) MUST validate the gist at creation (one printable
line, at most 240 UTF-8 bytes) and keep `review_ref` a pointer; the codec
still bounds the derived attr independently of whatever the producer
validated. SaaS consumers that reject unknown attr keys must adopt this
version (or later) before the CLI sends the field — see
spec-kitty/spec-kitty-saas#1863. `10.2.0` rather than an in-place `10.1.0`
amendment because `scripts/check_version_not_amended.py` spends a version
once it has been declared on main, adopted or not.

## `10.1.0` — durable live-work contracts land before producer enablement

`10.1.0` adds the `WorkObservation` event type (25 durable kinds,
`contracts/durable-work-observation.md`) — an additive change: every
existing event contract keeps its accept/reject boundary. Tool/test
actions carry a typed lifecycle `state` (started/running/result/cancelled;
outcome and counts only at `result`), file actions carry a typed
`operation` (read/edit/create/delete/rename, with rename
`destination_path` and a repository-relative path grammar accepting spaces
and Unicode), mission binding is conditional on semantic kind (required
for the six lifecycle kinds only), and an `agent_profile` combines with a
`factory_attempt` — all within the still-unreleased 10.1.0 contract, so no
adopted version is amended. Producers MUST
capability-gate `WorkObservation` emission until each intended consumer
(SaaS durable ingestion, Zeitgeist relay fan-out, SaaS projections) can
validate it; the `10.1.0` `min_consumer_package` on the 25 new
support-matrix rows is that floor. Consumers that pin
`declared_dependency_contracts` by digest must re-pin against the new
`support_matrix.json` deliberately, not silently.

## `10.0.6` — contract-version table synchronization is pinned

`10.0.6` keeps the contract-version event registration and known-version
mapping in sync, and clarifies that both projection directions reject an
unknown Ops Invocation contract version.

## `10.0.5` — contributor metadata and release hygiene

`10.0.5` contains no compatibility-boundary changes. It retires the "known gap"
framing for the encode-side control-character rejection now that
EXPERIMENTAL-spec-kitty-events#104 has shipped, recording that behavior once as a
dated `8.2.1` entry, and carries the repository formatting the version-amendment
guard requires. Consumers need no action.

## `10.0.4` — timezone guard cleanup (non-breaking)

This patch release changes no contract, wire encoding, or wire decoding. The
timestamp shape check already requires a UTC offset, so the previously
separate timezone-awareness branch in `from_zeitgeist_attrs` was unreachable;
it is removed without changing any accepted or rejected timestamp.

## `10.0.3` — MissionCreated conformance floor correction (non-breaking)

This patch release changes packaged documentation and conformance metadata
only; it changes no Python runtime behavior, event payloads, wire encoding, or
wire decoding. The `mission_created_mission_id_present` fixture now declares
its true capability floor, `8.2.0`, because that release is the first released
codec whose derived `summary` attribute reproduces the fixture's complete
`expected_attrs` shape. The compatibility narrative above now distinguishes
that floor from `mission_id` itself, which `MissionCreated` has decoded since
`8.0.0`.

## `10.0.0` — mixed ISO-8601 `occurred_at` spellings rejected (breaking)

`from_zeitgeist_attrs` now rejects an `occurred_at` value that combines
ISO-8601's basic date with its extended time, or its extended date with its
basic time (for example, `20260825T09:00:00Z` or `2026-08-25T090000Z`).
ISO-8601 requires one spelling across the date and time. The check is a
positive calendar-date shape match, so it also rejects reduced-precision
mixed spellings, arbitrary single-character separators that Python 3.11+
`fromisoformat` accepts, and week-date mixes.

The accepted spellings are:

- extended: `YYYY-MM-DD[T ]HH:MM[:SS]`
- basic: `YYYYMMDD[T ]HH[MM[SS]]`

Both spellings may carry a decimal fraction and `Z`, `±HH:MM[:SS]`, or
`±HHMM[SS]`.
Decode reshapes only its private parsing candidate, so accepted wire bytes —
including a valid basic timestamp — remain unchanged in the returned attrs.
Python 3.11+ previously accepted the malformed examples above while Python
3.10 rejected them; Python 3.10 also rejected valid basic timestamps. This
release makes both outcomes consistent across supported Python versions.

This is a consumer-visible narrowing and widening of the attrs decode
boundary, so it is a major package bump. Producers that emit
`datetime.isoformat()` or otherwise keep one spelling across the date and
time are unaffected. Producers carrying mixed spellings must emit one of the
forms above consistently.
Seconds-precision UTC offsets — including those rendered by a historical
`zoneinfo` timestamp's `datetime.isoformat()` — remain accepted in both the
colon-separated and basic spellings.
No envelope schema, event type, payload model, or attrs key changes in this
release.

## `9.1.6` — no contract change (typing + public packaging)

`9.1.6` is the first release published to public PyPI from the converged
`Priivacy-ai/spec-kitty-events` line. It contains no behavior or contract
change relative to `9.1.5`: strict-typing fixes in `zeitgeist_attrs`
summary helpers (same attribute reads via `getattr`) and the packaged
conformance test, plus packaging metadata (project URLs, README license
section).

## `9.1.5` — decoded detail refs follow canonical event IDs

`9.1.5` fixes a follow-up to the `9.1.2` decode guard. A wire frame whose
`event_id` and derived `detail_ref` use the same noncanonical spelling was
accepted, but the decoded `VolatileMoment` kept the canonicalized
`event_id` beside the raw `detail_ref`. Decode now rewrites that derived
`detail_ref` to the canonical `event_id` spelling as well, keeping the
decoded attrs self-consistent. Canonical frames are unaffected.

## `9.1.4` — missing Ops Invocation `detail_ref` rejection is pinned

`9.1.4` adds a packaged conformance fixture for an inbound
`OpsInvocationStarted` frame that omits the required derived `detail_ref`
attr. Decode already rejected that frame, so no runtime behavior changes;
the fixture prevents a future refactor from silently dropping the
requirement.

## `9.1.3` — encode rejects unknown Ops Invocation contract versions

`9.1.3` tightens `to_zeitgeist_attrs` for every contract-versioned event
type. Before encoding, it checks the payload's `contract_version` against
the same `KNOWN_CONTRACT_VERSIONS_BY_EVENT_TYPE` table used by
`from_zeitgeist_attrs`. A producer that mis-stamps version `1` payloads with
an unknown version now fails locally with `UnknownContractVersionError`
rather than emitting a frame this same package version discards on decode.
Known-version frames are unaffected.

## `9.1.2` — derived `detail_ref` attrs must resolve to their own moment

`9.1.2` tightens `from_zeitgeist_attrs` for the Ops Invocation event types.
Their `detail_ref` attr is mechanically derived as
`"<event_type>:<event_id>"`, so decode now rejects a wire frame whose
`detail_ref` points at another event or uses an unrelated value. Frames
produced by this package are unaffected; only malformed inbound frames that
previously decoded are rejected.

## `9.1.1` — timestamp parsing normalized across supported Python versions

`9.1.1` is a parser bug fix, not a new event family or payload field. The
strict envelope validator, retrospective timestamp validation, and packaged
timestamp conformance helper now normalize supported ISO-8601 spellings
before calling `datetime.fromisoformat`, so Python 3.10 accepts the same
fractional-second precision, basic format, reduced precision, and numeric
offset spellings that Python 3.11+ already accepted. No producer or consumer
migration is required.

## `9.0.2` — mixed-case doubled `Z` UTC designators are rejected

`9.0.2` tightens timestamp validation at three normalization sites:
`strict.validate_strict_envelope`, the retrospective payload validators, and
the packaged conformance timestamp helper. A malformed value ending in `zZ`
is now rejected instead of being normalized to a lowercase-`z` form that some
supported Python interpreters accept. Producers already sending one valid UTC
designator are unaffected.

## `9.0.1` — `zeitgeist_ref_for` rejects control characters in the derived ref

`9.0.1` tightens the producer-side reject boundary for volatile moments.
`zeitgeist_ref_for` now applies the same `str.isprintable()` check as attrs
values to its derived `ref`, so a control or formatting character in a ref
source such as `mission_slug`, `mission_id`, `run_id`, or
`decision_point_id` raises `ZeitgeistAttrsControlCharacterError` instead of
reaching the relay. Producers with printable refs are unaffected; producers
that previously relied on non-printable ref values must clean or reject those
values before calling the codec.

## `9.0.0` — `mission_id` widened onto `WPStatusChanged`/`MissionCreated`/`MissionClosed` for cross-family join (breaking)

`9.0.0` is a **breaking accept/decode-boundary change**, not additive,
despite the Pydantic-model diff itself being a new optional field.
`PhaseEnteredPayload` has always used `mission_id` (required) as its
`REF_FIELD_BY_EVENT_TYPE` frame ref, while the other three mission-scoped
volatile families — `WPStatusChangedPayload` (`StatusTransitionPayload`),
`MissionCreatedPayload`, and `MissionClosedPayload` — use `mission_slug` as
their ref. Until this release, `StatusTransitionPayload` and
`MissionClosedPayload` did not declare `mission_id` at all, so
`from_zeitgeist_attrs`'s closed, schema-derived key vocabulary
(`_schema_keys_for_model`) never admitted it for either family: an attrs
frame carrying `mission_id` for a `WPStatusChanged` or `MissionClosed`
moment raised `ZeitgeistAttrsError` on decode. A consumer therefore had no
shared key to join one of their moments against a `PhaseEntered` moment for
the same mission aggregate — and, symmetrically, no way to receive one
without it being rejected.

This release adds an optional `mission_id` field (default `None`) to
`StatusTransitionPayload` and `MissionClosedPayload`; when a producer
populates it, `mission_id` rides alongside `mission_slug` in the encoded
`to_zeitgeist_attrs` projection for all three families. Per
[`EXPERIMENTAL-spec-kitty-planning`#1012](https://github.com/spec-kitty/EXPERIMENTAL-spec-kitty-planning/issues/1012),
this is Option 2: `REF_FIELD_BY_EVENT_TYPE` itself is unchanged —
`PhaseEntered`'s ref stays `mission_id` and the other three keep
`mission_slug` as their ref — only the attrs widen.

**Why this is major, not minor.** Per
[`contracts/versioning-and-compatibility.md`](contracts/versioning-and-compatibility.md),
"any change to an existing event contract that makes a previously-rejected
envelope accepted" is major. A producer that starts populating `mission_id`
on `WPStatusChanged`/`MissionClosed` moves those two families' encoded
attrs from a shape every `<9.0.0` decode rejected to one every `>=9.0.0`
decode accepts — the accept/reject boundary moved, which is exactly the
"new capability that widens an existing family's contract" case the
`6.1.0` new-event-type precedent does *not* cover (a whole new event type
is additive because no existing contract's boundary moves; this is the
opposite: an existing family's own boundary moves). `MissionCreatedPayload`
is excluded from this classification — it already declared `mission_id`,
and `mission_id` has been in `MissionCreated`'s schema-derived key set
since `8.0.0`, so `MissionCreated`'s decode boundary already admitted the
key from that release onward. The broadcast key vocabulary
itself changed at `8.1.0` (the prose fields `friendly_name`/`purpose_tldr`/
`purpose_context` were dropped) and `8.2.0` (the derived `summary` attr was
added, via `_schema_keys_for_model`, which did not exist before `8.2.0`).
This bump changes nothing about `MissionCreated`'s compatibility story; the
only new artifact for that family here is the
`mission_created_mission_id_present` conformance fixture
(`min_version: 8.2.0` — the fixture pins the derived `summary` attr, which
no released codec reproduces before `8.2.0`, even though `mission_id`
itself was decodable since `8.0.0`), which exercises a capability that
already shipped rather than a new one.

**Producers that omit `mission_id` are unaffected**: the field stays
optional and is omitted from attrs when absent, so a producer that never
populates it is wire-compatible with every `<9.0.0` consumer, exactly as
before. The breaking surface is scoped entirely to producers that *do*
populate the field.

**Required migration.**

- Consumers (`spec-kitty-saas`, `spec-kitty`, any other reader of
  `WPStatusChanged`/`MissionClosed` zeitgeist attrs) must bump their
  `spec-kitty-events` pin to `>=9.0.0` before a producer in their path
  starts populating `mission_id` on these two families.
- Producers MUST capability-gate the rollout exactly like the `6.0.0`
  `genesis`-lane precedent (see
  [`contracts/lane-vocabulary.md`](contracts/lane-vocabulary.md)'s
  "Versioning" section): do not populate `mission_id` on
  `WPStatusChanged`/`MissionClosed` for a given broadcast until every
  consumer that will read it is known to be on `>=9.0.0`. Populating it
  while any live consumer is still pinned `<9.0.0` causes that consumer's
  `from_zeitgeist_attrs` call to raise on decode, silently dropping the
  moment.
- `EXPERIMENTAL-spec-kitty-events#69` closes with this artifact set;
  `EXPERIMENTAL-spec-kitty-events#197`/`#198` track the two MINOR
  documentation/conformance-coverage follow-ups the squad also filed
  against the originating PR.

## `8.2.1` — forbidden attrs rejected in every dot segment (breaking boundary shipped without a major bump)

PR
[`EXPERIMENTAL-spec-kitty-events#139`](https://github.com/spec-kitty/EXPERIMENTAL-spec-kitty-events/pull/139)
widened `_forbidden_key_hits` on both `to_zeitgeist_attrs` encode and
`from_zeitgeist_attrs` decode. The old predicate rejected an exact forbidden
key and a forbidden trailing segment, but missed the same name in a prefix or
middle segment. Consequently `token.sub`, `url.href`, `team.name`, and
`a.token.b` previously passed; starting at implementation commit `d18a67a`
(merge commit `1e21a29`) each is rejected because at least one dot-separated
segment belongs to `FORBIDDEN_ATTR_KEYS`.

This is a **breaking reject-boundary widening**, not an additive validation
improvement. `contracts/versioning-and-compatibility.md` explicitly classifies
"adding to the forbidden-key set, or widening where it is enforced" as major:
a producer or consumer can move from accepting an identical attrs frame to
raising the existing forbidden-key error solely by updating this package.
The behavior is intentional and security-motivated; forbidden names include
`token`, `authorization`, `bearer`, `password`, `url`, and team/deployment
identifiers that must not leak into broadcast attrs.

**Historical version boundary.** The package declared `8.2.1` at `1e21a29`.
That version number had already been used at earlier trees, so `8.2.1` alone
cannot identify whether this rule is present: exact git pins before `1e21a29`
lack it, while pins at or after that merge contain it. The later `9.0.0`
release records a separate `mission_id` accept-boundary widening; it does not
retroactively make PR #139 a correctly-versioned 9.0.0 change. This section
documents the shipped boundary rather than rewriting package history.

**Required migration.** Before moving a consumer or producer pin across
`1e21a29`, inspect every emitted and stored zeitgeist attrs key. Rename or
remove a key when any dot-separated segment matches `FORBIDDEN_ATTR_KEYS`;
do not bypass or weaken the guard. Consumers already pinned to current
`9.0.0` have this rejection behavior.

## `8.2.1` — `to_zeitgeist_attrs` rejects control characters on encode, matching decode

`from_zeitgeist_attrs` rejects an attrs value carrying a non-printable
character on decode (`str.isprintable()`, EXPERIMENTAL-spec-kitty-events#25,
then widened by #63). `to_zeitgeist_attrs` now runs the same check on
encode (EXPERIMENTAL-spec-kitty-events#64, closed by PR #104): a producer
whose `actor`/`review_ref`/id field carries a control character now fails
closed at encode time with `ZeitgeistAttrsControlCharacterError`, instead
of successfully broadcasting a value that a consumer's decode would later
reject, silently dropping the moment. Both directions share one predicate
and raise the same typed error.

## `8.0.0` — Sync, legacy-envelope, and cutover surfaces deleted

`8.0.0` deletes three modules whose only consumer was the offline
CLI→SaaS sync/replay story that the programme retired:

- `spec_kitty_events.sync` (Sync lifecycle contracts + reducer) — had no
  production consumers.
- `spec_kitty_events.legacy` (`legacy_envelope_v1` normalizer).
- `spec_kitty_events.cutover` (`CUTOVER_ARTIFACT` and helpers).

Consumer-visible consequence beyond the missing imports: `validate_event()`
no longer applies the envelope-level cutover gate. An envelope with a
missing or non-canonical `schema_version`, or one carrying forbidden legacy
keys/names at envelope level, can now pass `validate_event` when its payload
shape validates. Fail-closed envelope validation still exists as the opt-in
strict profile — `validate_strict_envelope()` enforces
`schema_version == "3.0.0"`, the recursive forbidden-key walk
(`forbidden_keys.find_forbidden_keys`), the full envelope key set, and the
forbidden legacy aggregate-name prefixes (`strict.FORBIDDEN_LEGACY_AGGREGATE_NAMES`,
re-homed from the deleted artifact per issue #10).
Producers and ingress paths that relied on `validate_event` for the gate
must switch to the strict profile.

That switch is a single call only for the event types
`spec_kitty_events.strict.STRICT_EVENT_TYPES` admits (the fixed
lifecycle/WP/project/harness allowlist) — `validate_strict_envelope()`
rejects every other event type with `UNKNOWN_EVENT_TYPE` regardless of
whether the envelope is otherwise well-formed. Callers whose event type is
outside that allowlist must reproduce the removed gate's checks directly
instead: `forbidden_keys.validate_no_forbidden_keys(record,
forbidden=FORBIDDEN_LEGACY_KEYS) is None` for the recursive legacy-key walk
(callers needing every error rather than just the first can use
`list(forbidden_keys.find_forbidden_keys(record,
forbidden=FORBIDDEN_LEGACY_KEYS))` instead), an
explicit `record.get("schema_version") == "3.0.0"` check for the envelope
signal, `(not isinstance(aggregate_id := record.get("aggregate_id"), str)) or
aggregate_id.split("/", 1)[0] not in strict.FORBIDDEN_LEGACY_AGGREGATE_NAMES`
for the forbidden legacy aggregate-name prefix, and
`record.get("event_type") not in {"FeatureCreated",
"FeatureClosed"}` for the forbidden legacy event names (see `## Forbidden
Legacy Surfaces` below for that list's source). The `isinstance` guard on
the aggregate-name check matters: a wire record can carry `aggregate_id:
null` or another non-string, and `strict.py`'s own gate
(`isinstance(aggregate_id, str)`) treats that as not-forbidden rather than
raising, so a recipe that instead does `record.get("aggregate_id",
"").split(...)` raises `AttributeError` on exactly that input instead of
reproducing the gate. Unlike the other three checks, no package constant
survives for the legacy event names — they were deleted outright in
`8.0.0` and not re-homed — so this document is the only place a caller
outside the strict profile can find them.

Migration: pin `>=8.0.0`; delete or re-home any import of the three
modules. There are no aliases. See `CHANGELOG.md` (`### Breaking`) for the
full removed-name list.

## `7.0.0` — Strict journal profile + HarnessObservation

`7.0.0` publishes `spec_kitty_events.strict.validate_strict_envelope`: an
opt-in, deterministic, structured validator over the existing envelope and
lifecycle/WP contracts (`Event` itself is unchanged and stays lenient — see
`### Breaking` below for what *is* newly rejected by the strict profile).
It also publishes `spec_kitty_events.harness_observation`: a new, volatile
`HarnessObservation` event family with exactly six payload IDs
(`harness.presence.v1`, `harness.lane_signal.v1`, `harness.focus_started.v1`,
`harness.focus_heartbeat.v1`, `harness.focus_paused.v1`,
`harness.focus_ended.v1`). Observations are never reduced into mission/WP
state and carry no time/TTL/user/team field.

The machine-readable **support matrix** —
`spec_kitty_events.strict.SUPPORT_MATRIX` / the published
`support_matrix.json` package-data copy, generated by `schemas/generate.py`
and drift-checked alongside every other schema — is the authority for
"which payload IDs / event types this package supports": 14 journal rows,
16 volatile rows (the Ephemeral Team Status vocabulary — `WPStatusChanged`,
`MissionCreated`, `MissionClosed`, `PhaseEntered`, the six `mission_next`
mission-run types — plus 6 observation rows, one per `ObservationKind`,
each with its payload ID). See the `[8.0.0]` CHANGELOG section for the
E2 durability promotion and the `zeitgeist_attrs` codecs.
`spec_kitty_events.strict.support_matrix_digest()` is what downstream
candidates pin in `declared_dependency_contracts` (see
`tests/test_support_matrix.py` for the pinned row/payload-ID counts; the
row contents are not restated here per the anti-restatement rule below).

Skew story (6.x ↔ 7.0):

- a 6.x consumer calling `validate_event(payload, "HarnessObservation")`
  raises `ValueError("Unknown event type: ...")` — fail closed, unchanged
  API shape;
- a 6.x consumer given a 7.0 `MissionStarted` payload that carries the new
  optional `mission_slug` field still accepts it (the 6.x model is lenient)
  — benign forward-compat;
- a 7.0 consumer rejects a `MissionStarted` payload carrying an unknown
  extra field with `PAYLOAD_SCHEMA_FAIL` (new in `7.0.0`; the four-field
  shape with no `mission_slug` remains valid, since the field is optional).

Local-appender canonicalization debt (out of scope for this release):
every envelope written today by
`spec-kitty/src/specify_cli/status/lifecycle_events.py`'s `_build_envelope`
(`.kittify/canonical-events.jsonl`, `status.events.jsonl`) fails the strict
profile on multiple counts (`schema_version="5.0.0"`, an extra
`aggregate_type` key, several missing envelope keys) and its
`ReviewerSelfApproval` rows additionally have no events model. This
package does not rewrite those rows; local-CLI permissive reading of them
is unweakened. Canonicalizing the appender is out of scope for this
release (tracked for the journal-writer work that consumes this contract).

## Canonical On-Wire Policy

Note: the **envelope schema on the wire** is at version `3.0.0`, which is not
the package version declared at the top of this document. The two are
intentionally distinct (see the bump-rationale section below).

- Signal field: `schema_version`
- Signal location: event envelope
- Required value: `3.0.0`

Since `8.0.0` removed the cutover artifact, this gate is enforced by the
strict profile (`validate_strict_envelope`) and by the recursive
forbidden-key walker (`spec_kitty_events.forbidden_keys`), not by
`validate_event`. Live ingestion paths fail closed when any of the
following are true:

- the envelope is missing `schema_version`
- `schema_version` does not equal `3.0.0`
- the envelope or nested payload contains forbidden legacy keys (recursive walk)
- `aggregate_id` uses a forbidden legacy aggregate name (`feature`,
  `feature_catalog`) — rejected with `FORBIDDEN_AGGREGATE_NAME`

## Forbidden Legacy Surfaces

Legacy mission-domain surfaces rejected on live paths (as of `8.0.0`, by
the strict profile / forbidden-key walker rather than `validate_event`):

- keys: `feature_slug`, `feature_number`, `mission_key`, `legacy_aggregate_id`
  — rejected at any depth by `forbidden_keys.find_forbidden_keys`.
- event names: `FeatureCreated`, `FeatureClosed` — not members of
  `STRICT_EVENT_TYPES`, so the strict profile rejects them.
- aggregate name prefixes: `feature`, `feature_catalog` — the dedicated
  prefix check shipped with the cutover artifact and left `validate_event`
  with it in `8.0.0`; it was deliberately **re-homed onto the strict
  profile** (`strict.FORBIDDEN_LEGACY_AGGREGATE_NAMES`, error code
  `FORBIDDEN_AGGREGATE_NAME`) rather than dropped, so a live path that
  validates strictly still fails closed on `aggregate_id="feature/WP01"`
  (issue #10). `validate_event` stays lenient; offline rewrite jobs should
  still convert such ids.

## Canonical Mission And Build Taxonomy

Public mission-domain payloads use:

- `mission_slug`: canonical mission instance identifier
- `mission_number`: canonical numeric mission identifier
- `mission_type`: canonical workflow/template identifier

Event envelopes distinguish build and node identity explicitly:

- `build_id`: emitting build identifier
- `node_id`: emitting node identifier within that build

## Rollout Policy

There are no runtime compatibility bridges in live ingestion.

- New producers must emit canonical envelopes (`schema_version="3.0.0"`) from day one.
- Consumers must reject legacy mission-domain envelopes on live paths.
- Historical `2.x` or pre-cutover data may only be read by offline migration or rewrite jobs.
- Offline rewrite workflows must convert historical data into canonical `schema_version="3.0.0"` form before re-ingestion.

## Cross-Repo Release Gates

`spec-kitty-events` should only be treated as released when all of the following are true:

1. `spec-kitty-events` package metadata matches the version declared at the top of this document.
2. Committed JSON Schemas are regenerated and drift-free.
3. Conformance fixtures and replay goldens pass with artifact-driven validation.
4. `spec-kitty-saas` is updated to emit canonical envelopes (`schema_version="3.0.0"`) only.
5. `spec-kitty` is updated to consume canonical mission/build terminology and fail-closed validation outcomes.

## Consumer Guidance

If you operate a producer:

- emit `schema_version="3.0.0"` (see the note above)
- emit `build_id`
- emit canonical mission-domain fields only

If you operate a consumer:

- validate the envelope signal before processing payload content
- reject forbidden legacy mission-domain fields and names
- treat pre-cutover data as migration input, not live traffic

## Quick Reference

Accepted live envelope:

```json
{
  "event_type": "WPStatusChanged",
  "aggregate_id": "mission/WP01",
  "schema_version": "3.0.0",
  "build_id": "build-2026-04-05",
  "node_id": "runner-01",
  "payload": {
    "mission_slug": "mission-001",
    "wp_id": "WP01",
    "from_lane": "planned",
    "to_lane": "claimed",
    "actor": "ci-bot",
    "execution_mode": "worktree"
  }
}
```

Rejected live envelope examples:

- envelope without `schema_version`
- envelope with `schema_version="2.9.0"`
- payload containing `feature_slug`
- envelope with `event_type="FeatureCreated"`
- envelope with `aggregate_id="feature/123"`

## Versioning

The on-wire envelope schema is `3.0.0`; the package version is declared at the
top of this document. Together they publish the canonical mission/build contract
and the recursive forbidden-key gate.

The full policy — what requires a major bump, what artifacts a bump must update,
and why the two version numbers are distinct — lives in
[`contracts/versioning-and-compatibility.md`](contracts/versioning-and-compatibility.md).

- `2.x` additive compatibility language no longer applies.
- Future breaking contract changes require a new major **package** release; whether they also bump the envelope schema version depends on whether they change the wire format. Neither the `5.0.0` nor the `6.0.0` package release bumped the wire-format envelope version — both changed contract behaviour with the existing `3.0.0` envelope shape.

### Post-mission lifecycle events (6.1.0)

The `6.1.0` release is **additive and wire-compatible**. It adds the
`MissionReopened` and `FollowUpRecorded` contracts, the
`MissionStatus.REOPENED` enum member (actionable, not terminal), and their
handling in `reduce_lifecycle_events`. The envelope shape is unchanged, but
consumers that validate or switch on exact event types must be upgraded before
they receive either new type. Producers must capability-gate emission until
each intended consumer recognizes it. Consumers that never receive the new
types are unaffected.

Producers emitting post-mission lifecycle facts need `>=6.1.0`.

### Genesis lane (6.0.0)

The `6.0.0` package release adds the `genesis` canonical lane (a non-display,
pre-finalize origin state; see `CHANGELOG.md`). Like `5.0.0`, this is a major
**package** bump that intentionally does **not** bump the wire-format envelope
version — it widens the set of accepted `Lane` values (`from_lane="genesis"` on
`WPStatusChanged`) while keeping the existing `3.0.0` envelope shape. Consumers
on `<6.0.0` will fail-closed (reject) a `from_lane="genesis"` payload; producers
must therefore gate genesis fan-out on the installed package's lane capability
until every consumer is on `>=6.0.0`.

Display consumers must not derive board columns, summary chips, progress rows,
or lane filters from every `Lane` member. Use `DISPLAY_LANES` for ordered
display/summary surfaces and `NON_DISPLAY_LANES` for explicit exclusions;
`Lane.GENESIS` is canonical for validation/replay but is not displayable.

## Local-CLI compatibility vs TeamSpace ingress validity (5.0.0)

The `5.0.0` major release sharpens a distinction that has always been implicit in
`spec-kitty-events`: there are two distinct validity domains, and a row that is
acceptable in one is not necessarily acceptable in the other. This section is the
authoritative explanation. Consumers and producers must read it before assuming
that "valid" is a single global property.

### The two validity domains

- **Local-CLI compatibility.** The `spec-kitty` CLI continues to read historical
  `status.events.jsonl` rows on local disk for users' own bookkeeping —
  reconstructing a mission's history, rendering local dashboards, replaying
  status, computing diff summaries, etc. The CLI's local reader is deliberately
  permissive: it tolerates pre-cutover envelope shapes (including legacy keys
  such as `feature_slug`, `mission_key`, raw rows missing `schema_version`, and
  pre-canonical lane vocabularies) so that users do not lose access to their own
  historical data after this bump. Local compatibility is **not** weakened by
  the `5.0.0` release.

- **TeamSpace ingress validity.** Only canonical envelopes pass TeamSpace
  ingress. The ingress path runs the full fail-closed contract gate from
  `4.0.0` plus the additions landed in this mission (canonical lane vocabulary
  including `in_review`, reconciled `MissionCreated`/`WPStatusChanged`/
  `MissionClosed` payloads, and the recursive forbidden-key validator that
  rejects legacy keys at any depth, including inside array elements). A row
  that the local CLI happily reads off disk will be rejected at TeamSpace
  ingress unless it has been canonicalized first.

### Concrete examples

A historical row that is **valid for the local CLI** but **invalid for
TeamSpace ingress** (legacy `feature_slug` key, missing `schema_version`):

```json
{"event_type":"FeatureCreated","aggregate_id":"feature/123","payload":{"feature_slug":"my-feature","feature_number":7}}
```

A canonical envelope that is **valid for both** the local CLI and TeamSpace
ingress (canonical mission-domain fields, canonical lane vocabulary including
`in_review`, `schema_version="3.0.0"`, no forbidden legacy keys at any depth):

```json
{"event_type":"WPStatusChanged","aggregate_id":"mission/WP01","schema_version":"3.0.0","build_id":"build-2026-05-01","node_id":"runner-01","payload":{"mission_slug":"mission-001","wp_id":"WP01","from_lane":"claimed","to_lane":"in_review","actor":"implementer-ivan","execution_mode":"worktree"}}
```

> **Package version vs envelope schema version (read this carefully).**
> The **package version** is the value in `pyproject.toml` and
> `__version__`, declared once at the top of this document. The
> **envelope schema version on the wire** is **`3.0.0`** — the default
> for `Event.schema_version` (and the value the strict profile requires).
> They are not the same number and they do not move together. The major
> package bump from `4.x` to `5.0.0` reflected contract behaviour changes
> (`in_review` canonical, payload reconciliation, recursive forbidden-key
> validator), NOT a wire-format envelope-version bump; `6.0.0`, `7.0.0`,
> and `8.0.0` likewise. Producers must continue to emit
> `schema_version="3.0.0"` on the envelope regardless of the package
> major; the strict profile rejects anything else.

### The documented bridge

The bridge between these two domains is the **CLI canonicalizer** that ships in
`spec-kitty` Tranche B. The canonicalizer reads historical `status.events.jsonl`
rows and produces canonical envelopes (`schema_version="3.0.0"`, accepted by
the strict profile) suitable for ingress. Producers that need to
forward historical data into TeamSpace MUST run it through the canonicalizer
first; ingress will not accept raw historical rows. Consumers that read locally
MUST NOT assume their local-disk rows have already been canonicalized.

### Cross-references

- [`contracts/lane-vocabulary.md`](contracts/lane-vocabulary.md) — the canonical lane vocabulary and the major-bump rule that governs changing it.
- [`contracts/versioning-and-compatibility.md`](contracts/versioning-and-compatibility.md) — what requires a major bump and which artifacts a bump must update.
- [`kitty-specs/teamspace-event-contract-foundation-01KQHDE4/contracts/payload-reconciliation.md`](kitty-specs/teamspace-event-contract-foundation-01KQHDE4/contracts/payload-reconciliation.md) — the reconciliation log for `MissionCreated`, `WPStatusChanged`, and `MissionClosed` payloads.

### Bump rationale (per R-03)

The `5.0.0` package bump is a genuine major bump under semantic versioning.
The envelope schema version on the wire stays at `3.0.0`; only the *package*
moves to `5.0.0`. Per
research item R-03 (schema version bump semantic), each of the following is a
behavior change for at least one role and therefore each independently
justifies a major:

1. **Lane vocabulary widens.** `in_review` is now a canonical lane (FR-001,
   FR-002). Consumers that previously rejected `in_review` as unknown now
   accept it; consumers that switch on exact lane-set membership are
   behaviorally affected.
2. **Payload reconciliation.** `MissionCreatedPayload`,
   `WPStatusChangedPayload`, and `MissionClosedPayload` are now the single
   source of truth (FR-003, FR-004). CLI emission and library models have been
   reconciled; pre-bump producers of disagreeing shapes are now invalid.
3. **Recursive forbidden-key validator.** Legacy keys (`feature_slug`,
   `feature_number`, `mission_key`, plus the audit-derived expansion) are now
   rejected at any depth, including inside array elements (FR-005). Envelopes
   that previously slipped through with a deeply nested legacy key are now
   rejected.

These three changes compound: any one of them is a contract change for at
least one role, and together they require a major bump rather than a minor or
patch.

## Decision Moment V1 (4.0.0)

### Scope

- **Breaking for DecisionPoint.** The `DecisionPoint*` event family (excluding `DecisionPointOverridden`) now carries `origin_surface` and supports discriminated-union payloads. `DecisionPointResolved` (interview variant) requires `terminal_outcome`.
- **Compatible for DecisionInput.** `DecisionInputRequested` and `DecisionInputAnswered` payloads are unchanged. 3.x consumers continue to validate.

### Producer migration

| Producer                | 3.x action                         | 4.0.0 action                                                   |
|-------------------------|------------------------------------|----------------------------------------------------------------|
| ADR DecisionPoint       | Emit 3.x payload                   | Add `origin_surface: "adr"` to every payload                    |
| Interview DecisionPoint | (n/a — didn't exist)               | Use `origin_surface: "planning_interview"` + V1 fields          |
| DecisionInput* events   | Emit as-is                         | No change                                                       |

### Consumer migration

| Consumer                              | 3.x action                                       | 4.0.0 action                                                                 |
|---------------------------------------|--------------------------------------------------|------------------------------------------------------------------------------|
| DecisionPoint replay / reducer        | Reduce 3.x ADR payloads                          | Reduce ADR + V1 interview events via the single reducer (discriminated by `origin_surface`) |
| DecisionInput* consumers              | Consume as-is                                    | No change                                                                    |
| Slack orchestrator                    | (n/a)                                            | Subscribe to `DecisionPointWidened`; post closure message on `DecisionPointResolved` |
| Teamspace projection                  | (n/a)                                            | Project V1 fields from `DecisionPointResolved` interview variant             |

### Terminal outcome / write-back rules

- `DecisionInputAnswered` is emitted ONLY when `DecisionPointResolved.terminal_outcome == "resolved"` AND `final_answer` is populated. Deferred and canceled outcomes do NOT emit a `DecisionInputAnswered` (no answer exists).
- `DecisionPointResolved.closed_locally_while_widened=true` is legal only when a prior `DecisionPointWidened` exists for the same `decision_point_id`. Reducers raise an anomaly (`kind="invalid_transition"`) and project the field as `false` if the precondition is not met.

### No grace period

4.x validators fail closed on missing `terminal_outcome` or missing `origin_surface`. There is no temporary permissive path. Downstream consumers must migrate deliberately against this contract boundary.
