---
title: "12.0.0: event identifiers move to org.open-kitty"
description: "Event types and the dataschema base move to org.open-kitty with no alias, the 11.5.1 diary fixes ship, and the project moves to the Open Kitty organisation."
doc_status: active
updated: 2026-12-16T00:00:00Z
type: Changelog
kind: Changelog
sidebar:
  order: -202612161
tags: [cloudevents, contract, open-kitty, release]
---

# 2026-12-16 — 12.0.0: event identifiers move to org.open-kitty

**Package `11.5.0` → `12.0.0` (major)** ·
[#334](https://github.com/open-kitty/spec-kitty-events/pull/334) · envelope
`schema_version` unchanged (`3.0.0`).

The `spec-kitty.ai` domain is gone and the project moved to the Open Kitty organisation. This
release moves the CloudEvents contract's identifiers to `org.open-kitty`, with **no alias** for
the old values. `11.5.1` was set on `main` (#298) but never tagged, so this is also the first
release of its changes. The full list is `CHANGELOG.md`, `[12.0.0]`. The per-version rationale
is in `COMPATIBILITY.md`, under `12.0.0` and `11.5.1`. Read both if you move from `11.5.0`.

## What changed

- **Event identifiers** (#334, breaking):
  - every CloudEvents `type` `ai.spec-kitty.<name>.v<N>` is now `org.open-kitty.<name>.v<N>`;
  - the `dataschema` base `urn:ai.spec-kitty:schema:` is now `urn:org.open-kitty:schema:`;
  - the registry's `type_prefix`, the composed row schemas, the write and read envelope
    profiles, every row fixture and upcast case, and the Java binding follow;
  - an event carrying an `ai.spec-kitty.*` type is refused (`UNREGISTERED_TYPE`).
    [ADR-0001](../adr/0001-cloudevents-envelope.md) records the amendment.
- **`diary.reduce` reads only contract-typed rows** (#298, from `11.5.1`): a non-string
  `wp_id`, a non-boolean `release_runtime_claim` and a JSON float in a transition's `event_id`,
  `wp_id` or `at` (or an annotation's `wp_id` or `at`) raise `DiaryError`.
- **Open Kitty** (#332, #335): `LICENSE` and the package's `authors` name Open Kitty Community;
  the Java binding's Gradle group is `org.open-kitty`; the docs site builds on
  `@open-kitty/doc-toolkit` 0.8.2.
- **Repository process** (#326, #333): the "Purpose before proxy" engineering directive, and the
  retired `cross-repo-harness-tests` required check.

## Who has to act

- **Producers of the CloudEvents profile** emit the `org.open-kitty` identifiers when they move
  to `12.0.0`.
- **Core** pins `spec-kitty-events>=11.5.0,<12`, so this release reaches it only through a
  deliberate pin move, made together with the producers it reads. Core's local ledgers hold
  legacy `3.0.0` rows, which carry no prefix and need no rewrite.
- **Stored CloudEvents with the old identifiers** fail closed: rewrite their `type` and
  `dataschema` prefix before reading them with `12.0.0`.
- **A writer of rows with a non-string `wp_id`, a non-boolean `release_runtime_claim` or a JSON
  float** fixes its writer; a log that holds such a row is repaired before the upgrade.
- **Anyone installing from PyPI**: `12.0.0` is not on PyPI. It is published only as the GitHub
  release `v12.0.0` (wheel, sdist, `SHA256SUMS`, build provenance; #339). Core's move to `12`
  replaces its PyPI range with the release's wheel URL or a git SHA pin.

## Services

No `service-v*` release accompanies this one. The service assets carry no event identifiers,
so `service-v0.1.0-rc.4` stays consistent with `12.0.0`. The next service release is built
against `12.0.0` once its conformance goldens are regenerated under it (#323's release gate).
