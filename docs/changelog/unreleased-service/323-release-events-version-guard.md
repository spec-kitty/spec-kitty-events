---
section: Added
---
- The service release gate refuses a `service-v*` tag whose conformance manifest (`specKittyEventsVersion`) or reducer port pin (`StatusReducer.PORTED_EVENTS_VERSION`) names a package version other than `pyproject.toml`'s ([#323](https://github.com/spec-kitty/spec-kitty-events/issues/323), [ADR-0004](https://github.com/spec-kitty/spec-kitty-events/blob/main/docs/adr/0004-dual-artifact-line.md) decision 2). Nothing is built or published. The check is `scripts/release/check_service_events_version.py`, and a rehearsal run (`workflow_dispatch`) runs it too.
