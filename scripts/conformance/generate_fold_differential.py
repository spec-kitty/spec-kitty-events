#!/usr/bin/env python3
"""Generate the write-fold differential cases from the package reducer.

``spec_kitty_events.diary.reduce`` is the reducer core's ``status/reducer.py`` imports, so the state
it derives for a hand-written log is core's state. Each case is written to
``service/command-cli/src/test/resources/fold-differential/<id>.json`` as
``{"id", "notes", "log", "expected"}``; ``expected`` maps each work package to its reduced lane and
claim triple (``agent``, ``shell_pid``, ``shell_pid_created_at``; ``null`` when unset, #297), or is
``{"unreducible": "<exception type>"}`` where the reducer refuses the log. The Java write fold
(``FoldDifferentialTest``) must reach the same lane and claim slots or refuse the same logs.

Usage:
    python scripts/conformance/generate_fold_differential.py          # rewrite the files
    python scripts/conformance/generate_fold_differential.py --check  # exit 1 on drift
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from spec_kitty_events.diary import DiaryError, reduce

OUTPUT_DIR = (
    Path(__file__).resolve().parents[2] / "service/command-cli/src/test/resources/fold-differential"
)

Row = Dict[str, Any]
Case = Dict[str, Any]

ULID_A = "01J00000000000000000000001"
ULID_B = "01J00000000000000000000002"
ULID_C = "01J00000000000000000000003"

#: The claim-triple slots each expected work package carries besides its lane (#297).
CLAIM_SLOTS = ("agent", "shell_pid", "shell_pid_created_at")


def transition(
    event_id: Any,
    wp_id: Any,
    from_lane: str,
    to_lane: str,
    at: Any,
    **extra: Any,
) -> Row:
    """One log row; ``event_id`` ``None`` is an id-less row (JSON ``null``)."""
    row: Row = {
        "event_id": event_id,
        "wp_id": wp_id,
        "from_lane": from_lane,
        "to_lane": to_lane,
        "at": at,
        "actor": "implementer-a",
        "force": False,
        "execution_mode": "worktree",
        "reason": None,
        "review_ref": None,
        "evidence": None,
        "policy_metadata": None,
    }
    row.update(extra)
    return row


def annotation(event_id: str, wp_id: Any, at: Any, delta: Dict[str, Any]) -> Row:
    """One annotation row (``kind: annotation``) carrying a ``WPInnerStateDelta``."""
    return {
        "kind": "annotation",
        "event_id": event_id,
        "wp_id": wp_id,
        "at": at,
        "actor": "implementer-a",
        "delta": delta,
    }


def _at(second: int) -> str:
    return f"2026-01-01T00:00:{second:02d}+00:00"


def _id(n: int) -> str:
    return f"01J000000000000000000000{n:02d}"


def _reclaim(
    wp_id: str, middle: Row, claim: Optional[Dict[str, Any]] = None, base: int = 0
) -> List[Row]:
    """claim(claude, 111) t1 -> in_progress t2 -> planned t3 -> claim(codex, 222) t5, plus *middle*.

    Transition ids are ``_id(base + n)``; the reducer orders *middle* by its own ``(at, event_id)``.
    """
    return [
        transition(
            _id(base + 1),
            wp_id,
            "planned",
            "claimed",
            _at(1),
            policy_metadata={"agent": "claude", "shell_pid": 111},
        ),
        transition(_id(base + 2), wp_id, "claimed", "in_progress", _at(2)),
        transition(_id(base + 3), wp_id, "in_progress", "planned", _at(3)),
        middle,
        transition(
            _id(base + 5),
            wp_id,
            "planned",
            "claimed",
            _at(5),
            actor="implementer-b",
            policy_metadata=claim or {"agent": "codex", "shell_pid": 222},
        ),
    ]


def _claim_cases() -> List[Case]:
    """Claim-triple annotation writes ordered against the claims by ``(at, event_id)`` (#7794, #297)."""
    return [
        {
            "id": "claim-replant-before-later-claim",
            "notes": (
                "#297: an {agent: stale} replant at t4 before a re-claim (codex, 222) at t5. The later "
                "claim owns the whole triple, so the earlier replant never pairs a stale agent with the "
                "claim's pid (codex, 222)."
            ),
            "log": _reclaim("WP01", annotation(_id(4), "WP01", _at(4), {"agent": "stale"})),
        },
        {
            "id": "claim-pid-replant-before-later-claim",
            "notes": (
                "#297: a shell_pid/shell_pid_created_at replant before a re-claim that writes no "
                "baseline. The whole replant yields, so its baseline never sits beside the later pid "
                "(codex, 222, null); the delta's assignee still folds (not compared here)."
            ),
            "log": _reclaim(
                "WP01",
                annotation(
                    _id(4),
                    "WP01",
                    _at(4),
                    {"shell_pid": 999, "shell_pid_created_at": "1.5", "assignee": "pat"},
                ),
            ),
        },
        {
            "id": "claim-replant-after-later-claim",
            "notes": "Control: the replant at t6, after the re-claim, folds latest-wins (stale, 222).",
            "log": _reclaim("WP01", annotation(_id(6), "WP01", _at(6), {"agent": "stale"})),
        },
        {
            "id": "claim-replant-equal-at-ordered-by-event-id",
            "notes": (
                "Replant and re-claim share an at; the event_id decides. WP01's replant id sorts "
                "before the claim's (codex), WP02's after it (stale)."
            ),
            "log": [
                *_reclaim("WP01", annotation(_id(4), "WP01", _at(5), {"agent": "stale"})),
                *_reclaim("WP02", annotation(_id(99), "WP02", _at(5), {"agent": "stale"}), base=10),
            ],
        },
        {
            "id": "claim-replant-no-later-claim",
            "notes": (
                "Control: a replant with no claim after it folds over the earlier claim latest-wins "
                "(planned, stale, 111)."
            ),
            "log": _reclaim("WP01", annotation(_id(4), "WP01", _at(4), {"agent": "stale"}))[:4],
        },
        {
            "id": "claim-release-before-later-claim",
            "notes": (
                "spec-kitty#7794: a release_runtime_claim at t4 before a re-claim that writes only an "
                "agent keeps that agent and still clears the earlier claim's pid (codex, null)."
            ),
            "log": _reclaim(
                "WP01",
                annotation(_id(4), "WP01", _at(4), {"release_runtime_claim": True}),
                claim={"agent": "codex"},
            ),
        },
        {
            "id": "claim-release-with-replant-before-later-claim",
            "notes": (
                "spec-kitty#7794: a release carrying its own agent/pid replant before a re-claim. The "
                "later claim owns the triple over the delta's replants (codex, 222, 9.5)."
            ),
            "log": _reclaim(
                "WP01",
                annotation(
                    _id(4),
                    "WP01",
                    _at(4),
                    {"release_runtime_claim": True, "agent": "gemini", "shell_pid": 333},
                ),
                claim={"agent": "codex", "shell_pid": 222, "shell_pid_created_at": "9.5"},
            ),
        },
        {
            "id": "claim-release-after-claim",
            "notes": "Control: a release ordered after the claim clears the whole triple (claimed, null x3).",
            "log": [
                transition(
                    _id(1),
                    "WP01",
                    "planned",
                    "claimed",
                    _at(1),
                    policy_metadata={
                        "agent": "claude",
                        "shell_pid": 111,
                        "shell_pid_created_at": "1.5",
                    },
                ),
                annotation(_id(2), "WP01", _at(2), {"release_runtime_claim": True}),
            ],
        },
    ]


def _cases() -> List[Case]:
    return [*_lane_cases(), *_claim_cases(), *_scalar_cases()]


#: The reader refusals a case may record as ``unreducible`` besides an unorderable sort (#298:
#: a float, a non-string ``wp_id``, a non-boolean ``release_runtime_claim``); any other reader
#: refusal means the case itself is malformed and must raise.
_RECORDED_REFUSALS = (
    "must not be a JSON float",
    ".wp_id must be a string",
    "release_runtime_claim must be a boolean",
)


def _scalar_cases() -> List[Case]:
    """#298: hand-written scalar edge cases (operator rulings 2026-11-29 and 2026-12-01)."""
    claimed = [
        *(
            transition(_id(40 + n), wp, "planned", "claimed", _at(1))
            for n, wp in enumerate(("WP01", "WP02", "WP03"))
        ),
        *(
            annotation(_id(50 + n), wp, _at(2), {"agent": "bob", "shell_pid": 7})
            for n, wp in enumerate(("WP01", "WP02", "WP03"))
        ),
    ]
    return [
        {
            "id": "numeric-transition-wp-id-unreducible",
            "notes": (
                "#298 case 2 (operator re-ruling 2026-12-01). A transition wp_id 1 (a JSON "
                "integer): the contract types wp_id as a string, so both folds refuse the log. "
                "Before, the package keyed it by the integer and the Java fold by its text."
            ),
            "log": [transition(ULID_A, 1, "planned", "claimed", _at(1))],
        },
        {
            "id": "numeric-annotation-wp-id-unreducible",
            "notes": (
                "#298 case 2 (operator re-ruling 2026-12-01). An annotation wp_id 1 (a JSON "
                "integer) is refused by both folds. Before, both str()-coerced it to WP '1'."
            ),
            "log": [
                transition(ULID_A, "WP01", "planned", "claimed", _at(1)),
                annotation(ULID_B, 1, _at(2), {"agent": "bob"}),
            ],
        },
        {
            "id": "numeric-release-runtime-claim-unreducible",
            "notes": (
                "#298 case 1 (operator re-ruling 2026-12-01). release_runtime_claim 1: the contract "
                "types it as a boolean, so both folds refuse the log. Before, the package released "
                "on bool(1) and the Java fold ignored it."
            ),
            "log": [
                *claimed[::3],
                annotation(_id(60), "WP01", _at(3), {"release_runtime_claim": 1}),
            ],
        },
        {
            "id": "text-release-runtime-claim-unreducible",
            "notes": (
                "#298 case 1 (operator re-ruling 2026-12-01). release_runtime_claim 'yes' is refused "
                "by both folds."
            ),
            "log": [
                *claimed[::3],
                annotation(_id(60), "WP01", _at(3), {"release_runtime_claim": "yes"}),
            ],
        },
        {
            "id": "boolean-release-runtime-claim",
            "notes": (
                "#298 case 1 control. release_runtime_claim true (WP01) clears the annotation-planted "
                "agent and shell_pid; false (WP02) and null, read as absent (WP03), keep them."
            ),
            "log": [
                *claimed,
                annotation(_id(60), "WP01", _at(3), {"release_runtime_claim": True}),
                annotation(_id(61), "WP02", _at(3), {"release_runtime_claim": False}),
                annotation(_id(62), "WP03", _at(3), {"release_runtime_claim": None}),
            ],
        },
        {
            "id": "float-event-id-unreducible",
            "notes": (
                "#298 case 3. A transition event_id 1e16 (a JSON float): Python spells it 1e+16, the "
                "pre-fix Java 1.0E16. By ruling neither fold spells a float; both refuse the log."
            ),
            "log": [transition(1e16, "WP01", "planned", "claimed", _at(1))],
        },
        {
            "id": "float-wp-id-unreducible",
            "notes": "#298 case 3. A transition wp_id 1e-05 (a JSON float) is refused by both folds.",
            "log": [transition(ULID_A, 1e-05, "planned", "claimed", _at(1))],
        },
        {
            "id": "float-transition-at-unreducible",
            "notes": (
                "#298 case 3. A transition at 1.5 (a JSON float). Java already refused a non-text "
                "transition at; the package used to read a single such row. Both folds refuse it."
            ),
            "log": [transition(ULID_A, "WP01", "planned", "claimed", 1.5)],
        },
        {
            "id": "float-annotation-wp-id-unreducible",
            "notes": (
                "#298 case 3. An annotation wp_id 1.5 (a JSON float; Python str 1.5, Java the same, "
                "but 1e16 would not be) is refused by both folds."
            ),
            "log": [
                transition(ULID_A, "WP01", "planned", "claimed", _at(1)),
                annotation(ULID_B, 1.5, _at(2), {"note": "n"}),
            ],
        },
        {
            "id": "float-annotation-at-unreducible",
            "notes": (
                "#298 case 3. An annotation at 10000000.0 (a JSON float; Python str 10000000.0, "
                "pre-fix Java 1.0E7) is refused by both folds."
            ),
            "log": [
                transition(ULID_A, "WP01", "planned", "claimed", _at(1)),
                annotation(ULID_B, "WP01", 1e7, {"note": "n"}),
            ],
        },
    ]


def _lane_cases() -> List[Case]:
    stale_forward = [
        transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
        transition(ULID_A, "WP01", "for_review", "in_review", "2026-01-01T00:00:02+00:00"),
    ]
    cascade = [
        transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
        transition(ULID_A, "WP01", "for_review", "in_review", "2026-01-01T00:00:02+00:00"),
        transition(ULID_C, "WP01", "claimed", "in_progress", "2026-01-01T00:00:03+00:00"),
    ]
    return [
        {
            "id": "idless-setter-stale-forward-applies",
            "notes": (
                "An id-less setter is no setter in core, so a later non-forced for_review->in_review "
                "has no continuity to fail and applies (in_review). The pre-fix Java fold found the "
                "id-less row itself as the setter and dropped the event (claimed). Divergence "
                "direction: Java dropped, core applied."
            ),
            "log": stale_forward,
        },
        {
            "id": "identified-control",
            "notes": (
                "Positive control: the same log with a ULID on the first row. The setter is found, "
                "continuity fails, and the event is dropped (claimed) in core and in Java."
            ),
            "log": [dict(stale_forward[0], event_id=ULID_B), stale_forward[1]],
        },
        {
            "id": "idless-setter-claimed-to-in-progress",
            "notes": (
                "Around claimed->in_progress (#231 4.16): an id-less planned->claimed, then a "
                "non-forced in_progress->for_review whose from_lane is not the lane in force. Core, with "
                "no setter, applies it (for_review); the pre-fix Java fold dropped it (claimed). "
                "Divergence direction: Java dropped, core applied. The cascade case below shows the opposite direction across a log."
            ),
            "log": [
                transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
                transition(
                    ULID_A, "WP01", "in_progress", "for_review", "2026-01-01T00:00:02+00:00"
                ),
            ],
        },
        {
            "id": "idless-setter-cascade-acknowledged-core-drops",
            "notes": (
                "Across a log, the pre-fix fold acknowledges what core drops. Row 2 (for_review->in_review) "
                "applies in core (no id-less setter) and row 3 (claimed->in_progress) is then dropped on "
                "continuity (in_review). The pre-fix fold dropped row 2 against the id-less row, so row 3 "
                "continued claimed and was applied (in_progress). Divergence direction: Java applied, core "
                "dropped."
            ),
            "log": cascade,
        },
        {
            "id": "identified-cascade-control",
            "notes": (
                "Control: the same cascade with a ULID on row 1. Row 1 is a found setter, row 2 is dropped on "
                "continuity and row 3 applies (in_progress) in core and in Java."
            ),
            "log": [dict(cascade[0], event_id=ULID_B)] + cascade[1:],
        },
        {
            "id": "idless-same-timestamp-unorderable",
            "notes": (
                "Same at: an id-less in_review->planned rollback and a forward planned->claimed share "
                "a timestamp. Because core never finds an id-less setter, arm (i) of the arbitration "
                "cannot fire for it; and the two rows tie on every sort key before the id, so the sort "
                "compares None with a string and raises TypeError: the log is unreducible in core and "
                "in Java (both folds refuse, before and after the fix). This pins that the same-timestamp "
                "arm is unreachable through an id-less setter on the plain path; no lane-differing log "
                "was constructible for it."
            ),
            "log": [
                transition(None, "WP01", "in_review", "planned", "2026-01-01T00:00:01+00:00"),
                transition(ULID_A, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
            ],
        },
        {
            "id": "idless-two-rows-dedupe",
            "notes": (
                "Core groups every id-less row under the one None key and keeps the first, so the "
                "second row is a duplicate and never applies (claimed). Java must group them the same "
                "way."
            ),
            "log": [
                transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
                transition(None, "WP01", "claimed", "in_progress", "2026-01-01T00:00:02+00:00"),
            ],
        },
        {
            "id": "idless-and-string-none",
            "notes": (
                "An id-less row and a row whose id is the string 'None' (different WPs, different at) "
                "are different keys in core, which folds the log. The pre-fix Java dedupe refused the "
                "log as ids that spell alike. Divergence direction: Java refused, core reduced."
            ),
            "log": [
                transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
                transition("None", "WP02", "planned", "claimed", "2026-01-01T00:00:02+00:00"),
            ],
        },
        {
            "id": "idless-versus-identified-unorderable",
            "notes": (
                "Same at on two WPs, one row id-less and one identified: the sort key's last component "
                "compares None with a string, which raises TypeError, so the log is unreducible in core "
                "and in Java."
            ),
            "log": [
                transition(None, "WP01", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
                transition(ULID_A, "WP02", "planned", "claimed", "2026-01-01T00:00:01+00:00"),
            ],
        },
    ]


def _expected(log: Sequence[Row]) -> Dict[str, Any]:
    try:
        state = reduce([dict(row) for row in log])
    except TypeError as error:  # unorderable ids only; a malformed case must raise
        return {"unreducible": type(error).__name__}
    except DiaryError as error:
        if not any(reason in str(error) for reason in _RECORDED_REFUSALS):
            raise
        return {"unreducible": type(error).__name__}
    return {
        wp: {"lane": data["lane"], **{slot: data.get(slot) for slot in CLAIM_SLOTS}}
        for wp, data in sorted(state.work_packages.items())
    }


def build() -> Dict[str, str]:
    """File name to exact file text, for every case."""
    files: Dict[str, str] = {}
    for case in _cases():
        document = {**case, "expected": _expected(case["log"])}
        files[f"{case['id']}.json"] = json.dumps(document, indent=2, sort_keys=True) + "\n"
    return files


def drift(directory: Path = OUTPUT_DIR) -> List[str]:
    """Names of files that differ from a fresh derivation (missing, stale or unexpected)."""
    wanted = build()
    found = {path.name for path in directory.glob("*.json")}
    stale = [
        name
        for name, text in wanted.items()
        if not (directory / name).is_file()
        or (directory / name).read_text(encoding="utf-8") != text
    ]
    return sorted(set(stale) | (found - set(wanted)))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="exit 1 if the files drift from the reducer"
    )
    args = parser.parse_args(argv)
    if args.check:
        problems = drift()
        for name in problems:
            print(f"drift: {name}", file=sys.stderr)
        return 1 if problems else 0
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in build().items():
        (OUTPUT_DIR / name).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
