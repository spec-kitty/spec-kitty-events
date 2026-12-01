---
title: "11.5.0: the write core, core's edge graph, profile_source and the claim-fold fixes"
description: "The status_log encoder and parity corpus, core's unforced edge graph (a narrowing, ruling D4), the profile_source actor key, and the #7794 and #297 claim-fold fixes."
doc_status: active
updated: 2026-11-30
type: Changelog
kind: Changelog
sidebar:
  order: -202611301
tags: [write-core, status, conformance, release]
---

# 2026-11-30 — 11.5.0: the write core, core's edge graph, profile_source and the claim-fold fixes

**Package `11.3.0` → `11.5.0` (minor)** ·
[#313](https://github.com/spec-kitty/spec-kitty-events/issues/313) · envelope
`schema_version` unchanged (`3.0.0`).

`11.4.0` was set on `main` by the write core (#160) but never tagged, so this is the first
release of its changes. It is a minor release with **one recorded narrowing**: core's
unforced edge graph, which ruling D4 ships as a minor (see below). The full list is
`CHANGELOG.md`, `[11.5.0]`. The per-version rationale is in `COMPATIBILITY.md`, under `11.4.0`
and `11.5.0`. Read both if you move from `11.3.0`.

## What changed

- **The write core's package side** (#160, #161, #155):
  - The public `spec_kitty_events.status_log` module (`sanitize_status_row`,
    `encode_status_row` and typed refusals) produces and checks the exact status-row bytes.
  - The `status_append` conformance family checks them for any binding.
  - The status-transition parity corpus (266 cases) is generated from core's real entry
    points.
- **Core's unforced edge graph** (#237, ruling D4). `validate_transition()` and
  `reduce_status_events()` admit exactly core's unforced edge graph. Seven edges leave it,
  and six of those are moves newly refused when unforced: `for_review -> planned` was already
  refused unforced, as a review rejection. This narrows the accept/reject boundary. Producers
  must force those moves with a reason.
  `diary.reduce`, the reducer core uses, applies no edge check and is unchanged.
- **The `profile_source` actor key** (#263). The structured status actor may carry a fifth
  key. Every reader before `11.5.0` refuses a row that carries it.
- **Claim-fold fixes in `diary.reduce_parsed`:**
  - A release no longer erases a later re-claim (spec-kitty/spec-kitty#7794, #299).
  - A later claim owns the claim triple over any earlier annotation (#297).
- **The BDD scenario suite** (#121) describes the packaged fixtures. The Python scenarios run
  in the required `acceptance` check, and the `@jvm` scenarios run in `service-gate`
  (`./gradlew verifyAll`).
- **A changelog per release line** (#196). `CHANGELOG.md` and the PyPI notes carry package
  changes only. The services have their own `service/CHANGELOG.md`.

## For consumers

- **Core:**
  - Move the package pin to `11.5.0` within `<12`. spec-kitty/spec-kitty#7797 waits for it.
  - Its two strict xfails on the #7794 fix pass unexpectedly (XPASS) from this version, so remove them in the same PR (#313).
  - Raise the reader floor before any writer emits `profile_source` (spec-kitty/spec-kitty#6721).
- **Anything that validates `WPStatusChanged` with `validate_event`, or reduces with
  `reduce_status_events`:** six unforced moves are newly refused (see above). Pin `11.5.0` on purpose.
  The central CLI-SaaS contract must record the narrowed acceptance (#258).
- **Consumers with their own copy of the parity corpus schema:** refresh it. A unit may now
  carry `implementationEvidencePresent`.
- **Everyone else:** see
  [`COMPATIBILITY.md`](https://github.com/spec-kitty/spec-kitty-events/blob/main/COMPATIBILITY.md).

Not in this release: #298, #316 and #317 (#313, "Not in this release").
