#!/usr/bin/env python3
"""Refuse a service release whose conformance artifacts name another package version (#323).

A ``service-v*`` release is built and tested against the package version in ``pyproject.toml``
at its tag, and its notes say so (ADR 0004, Decision 2). Two more places record the package
version the service was checked against, and both ship or decide what ships:

- ``specKittyEventsVersion`` in ``service/src/test/resources/conformance/manifest.json``: the
  package version the conformance goldens were generated with. It ships in the
  ``conformance-fixtures`` asset, and core's conformance gate compares it with the package it has
  installed.
- ``StatusReducer.PORTED_EVENTS_VERSION``: the package version whose ``diary.reduce_parsed`` the
  Java reducer was last port-reviewed against. ``ManifestCouplingTest`` holds it equal to the
  manifest, but not to the package.

``service-v0.1.0-rc.3`` shipped built against 11.5.0 with both still at 11.3.0. The release
gate runs this script, so a tag whose three versions differ builds and publishes nothing: the
goldens are regenerated under the package version and the port is reviewed first.

Standard library only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = Path("pyproject.toml")
MANIFEST = Path("service/src/test/resources/conformance/manifest.json")
REDUCER = Path(
    "service/event-log/src/main/java/org/speckitty/missionstatus/domain/readmodel/reducer/StatusReducer.java"
)
_PROJECT_TABLE = re.compile(r"^\[project\][ \t]*\n(.*?)(?=^\[|\Z)", re.M | re.S)
_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"', re.M)
_PORTED = re.compile(
    r'public\s+static\s+final\s+String\s+PORTED_EVENTS_VERSION\s*=\s*"([^"]*)"\s*;'
)


def package_version(root: Path) -> str:
    """``[project].version``, the value the release gate's ``package-version`` output reads with ``tomllib``.

    Read without ``tomllib`` (Python 3.10): the first ``version = "..."`` line inside the ``[project]`` table, up to the next table.
    """
    text = (root / PYPROJECT).read_text(encoding="utf-8")
    table = _PROJECT_TABLE.search(text)
    match = _VERSION.search(table.group(1)) if table else None
    if match is None:
        raise ValueError(f"{PYPROJECT}: no [project] version declaration")
    return match.group(1)


def manifest_version(root: Path) -> str:
    return str(json.loads((root / MANIFEST).read_text(encoding="utf-8"))["specKittyEventsVersion"])


def ported_version(root: Path) -> str:
    found = _PORTED.findall((root / REDUCER).read_text(encoding="utf-8"))
    if len(found) != 1:
        raise ValueError(
            f"{REDUCER}: expected one PORTED_EVENTS_VERSION declaration, found {len(found)}"
        )
    return str(found[0])


def problems(root: Path) -> list[str]:
    """Each source whose version differs from the package version; empty when all three agree."""
    package = package_version(root)
    found = {
        f"{MANIFEST} specKittyEventsVersion": manifest_version(root),
        f"{REDUCER.name} PORTED_EVENTS_VERSION": ported_version(root),
    }
    return [
        f"{where} is {version}, but the service is built against package {package} ({PYPROJECT})"
        for where, version in found.items()
        if version != package
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--root", type=Path, default=ROOT, help="repository root (default: this checkout)"
    )
    root = parser.parse_args(argv).root
    try:
        found = problems(root)
    except (OSError, KeyError, ValueError) as error:
        print(f"::error::cannot read the service's package versions: {error}")
        return 1
    for problem in found:
        print(f"::error::{problem}")
    if found:
        print(
            "Regenerate the conformance goldens and manifest under the package version and review the port"
            " (StatusReducer.PORTED_EVENTS_VERSION) before tagging a service release (#323)."
        )
        return 1
    print(
        f"conformance manifest, PORTED_EVENTS_VERSION and pyproject.toml all name {package_version(root)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
