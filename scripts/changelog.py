#!/usr/bin/env python3
"""Changelog fragments: one file per change, folded into a changelog at release time.

Issue #175, ADR 0005. Parallel pull requests used to append to the top of
``## [Unreleased]`` in ``CHANGELOG.md``; every merge put the other open pull
requests into conflict. A pull request now adds a fragment, ``<issue>-<slug>.md``::

    ---
    section: Added
    ---

    - What changed and why it matters, one bullet or several (#175).

and never edits ``[Unreleased]`` by hand.

The repository has two release lines (ADR 0004), and each has its own fragment folder and
changelog (ADR 0004, amendment of 2026-11-29; #196):

- the package line (GitHub releases ``v*``, the Java binding): ``docs/changelog/unreleased/`` folds into
  ``CHANGELOG.md``;
- the service line (``service-v*``): ``docs/changelog/unreleased-service/`` folds into
  ``service/CHANGELOG.md``.

Commands:

``check``
    Validate every fragment of both lines: its name, its ``section`` and its body. Run by
    ``make lint``.
``guard [--base REF]``
    For each line, fail if its changelog's ``[Unreleased]`` subsections differ from the
    merge-base with REF (default ``origin/main``, then ``main``), unless they are exactly what
    ``collect`` writes for that line's fragments this change deletes, a release section is cut,
    or whole entries move out to the other line's changelog. Run by ``make lint``.
``preview [--line package|service]``
    Print a line's ``[Unreleased]`` as ``collect`` would write it; writes nothing.
``collect [--version X.Y.Z | --service-version service-vX.Y.Z] [--date YYYY-MM-DD]``
    Fold one line's fragments into its ``[Unreleased]`` and delete them. ``--version`` cuts
    ``## [X.Y.Z] - DATE`` in ``CHANGELOG.md`` from the package fragments only;
    ``--service-version`` cuts ``## [service-vX.Y.Z] - DATE`` in ``service/CHANGELOG.md`` from
    the service fragments only. Without either, the package fragments fold into
    ``[Unreleased]`` and no section is cut. Run in the release pull request.
``release-check --version X.Y.Z | --service-version service-vX.Y.Z``
    Fail if that line's fragments are still pending or its changelog has no section for the
    version. Run by ``publish-release.yml`` before it builds (``--version``).

The released history is never rewritten: ``collect`` only touches ``[Unreleased]``.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Line:
    """A release line: where its fragments wait and which changelog they fold into."""

    name: str
    fragment_dir: str
    changelog: str


PACKAGE = Line("package", "docs/changelog/unreleased", "CHANGELOG.md")
SERVICE = Line("service", "docs/changelog/unreleased-service", "service/CHANGELOG.md")
LINES = (PACKAGE, SERVICE)

# The package line's paths, kept under their old names for callers that predate the service line.
FRAGMENT_DIR = PACKAGE.fragment_dir
CHANGELOG = PACKAGE.changelog

# The order collect writes subsections in. Breaking and Migration lead, as they do in the
# released sections; the rest is Keep a Changelog's order.
SECTIONS = (
    "Breaking",
    "Migration",
    "Added",
    "Changed",
    "Deprecated",
    "Removed",
    "Fixed",
    "Security",
    # Last, as in every released section that carries one (10.1.0, 10.5.0-10.5.2; #186).
    "Compatibility",
)

_NAME_RE = re.compile(r"^(?P<issue>[1-9][0-9]*)-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-.+]?[0-9A-Za-z][0-9A-Za-z.+-]*)?$")
# The tag format service-release.yml accepts, exactly.
_SERVICE_VERSION_RE = re.compile(r"^service-v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$")
_UNRELEASED = "## [Unreleased]"
_VERSION_HEADING_RE = re.compile(r"^## \[(?P<version>[^\]]+)\]")
_SKIPPED = {"README.md", ".gitkeep"}


class ChangelogError(Exception):
    """A fragment or the changelog is not in the expected shape."""


@dataclass(frozen=True)
class Fragment:
    path: Path
    issue: int
    section: str
    body: str


def _fragment_paths(root: Path, line: Line = PACKAGE) -> list[Path]:
    """Every entry of the line's fragment folder but its README: hidden files and directories
    included, so nothing placed there is silently skipped."""
    directory = root / line.fragment_dir
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.iterdir() if p.name not in _SKIPPED)


def _outside_fences(lines: list[str]) -> list[bool]:
    """For each line, whether it is outside a fenced code block (fence lines count as inside)."""
    flags: list[bool] = []
    in_fence = False
    for line in lines:
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            flags.append(False)
        else:
            flags.append(not in_fence)
    return flags


def parse_text(name: str, text: str, release: Line = PACKAGE) -> tuple[int, str, str]:
    """``(issue, section, body)`` of a fragment named ``name`` in ``release``'s folder, or
    ``ChangelogError``."""
    label = f"{release.fragment_dir}/{name}"
    match = _NAME_RE.match(name)
    if match is None:
        raise ChangelogError(
            f"{label}: the name must be <issue>-<slug>.md, slug in lowercase kebab-case"
        )
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in (line.strip() for line in lines[1:]):
        raise ChangelogError(
            f"{label}: it must open with a frontmatter block (--- / section: <name> / ---)"
        )
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ChangelogError(f"{label}: frontmatter line {line!r} is not 'key: value'")
        meta[key.strip()] = value.strip().strip("\"'")
    unknown = set(meta) - {"section"}
    if unknown:
        raise ChangelogError(
            f"{label}: unknown frontmatter key(s) {sorted(unknown)}; only 'section' is read"
        )
    section = meta.get("section", "")
    if section not in SECTIONS:
        raise ChangelogError(f"{label}: section {section!r} is not one of {', '.join(SECTIONS)}")
    body_lines = [line.rstrip() for line in lines[end + 1 :]]
    body = "\n".join(body_lines).strip("\n")
    if not body.strip():
        raise ChangelogError(
            f"{label}: the body is empty; write the entry as one or more '- ' bullets"
        )
    if not body.startswith("- "):
        raise ChangelogError(f"{label}: the body must start with a '- ' bullet")
    body_lines = body.splitlines()
    for line, outside in zip(body_lines, _outside_fences(body_lines)):
        if outside and _HEADING_RE.match(line):
            raise ChangelogError(
                f"{label}: no headings in a fragment ({line.strip()!r}); the section sets it"
            )
    return int(match.group("issue")), section, body


def parse_fragment(path: Path, line: Line = PACKAGE) -> Fragment:
    """Parse one fragment file, or raise ``ChangelogError`` naming what is wrong."""
    if not path.is_file():
        raise ChangelogError(f"{line.fragment_dir}/{path.name}: not a fragment file")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ChangelogError(f"{line.fragment_dir}/{path.name}: not UTF-8 ({exc.reason})") from exc
    issue, section, body = parse_text(path.name, text, line)
    return Fragment(path=path, issue=issue, section=section, body=body)


def _ordered(fragments: list[Fragment]) -> list[Fragment]:
    return sorted(fragments, key=lambda f: (f.issue, f.path.name))


def load_fragments(root: Path, line: Line = PACKAGE) -> list[Fragment]:
    """Every well-formed fragment of ``line``, ordered by issue number then file name.

    Malformed fragments are left out; every writing command runs ``check`` first and stops."""
    fragments = []
    for path in _fragment_paths(root, line):
        try:
            fragments.append(parse_fragment(path, line))
        except ChangelogError:
            continue
    return _ordered(fragments)


def check(root: Path, lines: tuple[Line, ...] = LINES) -> list[str]:
    """One error per malformed fragment of ``lines`` (both by default); empty when every
    fragment is well formed."""
    errors = []
    for line in lines:
        for path in _fragment_paths(root, line):
            try:
                parse_fragment(path, line)
            except ChangelogError as exc:
                errors.append(str(exc))
    return errors


# --- rendering -----------------------------------------------------------------------


def _split(text: str) -> tuple[str, list[str], str]:
    """``(head, unreleased_lines, tail)``: the lines strictly inside ``[Unreleased]``.

    A ``## `` line inside a fenced code block does not end the section."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.rstrip() == _UNRELEASED), None)
    if start is None:
        raise ChangelogError(f"the changelog has no '{_UNRELEASED}' line")
    rest = lines[start + 1 :]
    outside = _outside_fences(rest)
    end = next(
        (start + 1 + i for i, line in enumerate(rest) if outside[i] and line.startswith("## ")),
        len(lines),
    )
    return (
        "".join(lines[:start]),
        [line.rstrip("\r\n") for line in lines[start + 1 : end]],
        "".join(lines[end:]),
    )


def _parse_unreleased(lines: list[str]) -> tuple[str, list[tuple[str, str]]]:
    intro: list[str] = []
    subsections: list[tuple[str, list[str]]] = []
    for line, outside in zip(lines, _outside_fences(lines)):
        if outside and line.startswith("### "):
            name = line[4:].strip()
            if any(name == existing for existing, _ in subsections):
                raise ChangelogError(
                    f"[Unreleased] has two '### {name}' subsections; merge them first"
                )
            subsections.append((name, []))
        elif subsections:
            subsections[-1][1].append(line)
        else:
            intro.append(line)
    return "\n".join(intro).strip("\n"), [
        (name, "\n".join(body).strip("\n")) for name, body in subsections
    ]


def _subsections(text: str) -> list[tuple[str, str]]:
    return _parse_unreleased(_split(text)[1])[1]


def _insert_at(existing: list[str], name: str) -> int:
    # Assumes the existing known subsections are already in SECTIONS order (collect writes
    # them so, and guard refuses hand edits); unknown ones keep their place.
    rank = SECTIONS.index(name)
    known = [(i, SECTIONS.index(n)) for i, n in enumerate(existing) if n in SECTIONS]
    later = [i for i, r in known if r > rank]
    if later:
        return later[0]
    return known[-1][0] + 1 if known else len(existing)


def _versions(text: str) -> list[str]:
    lines = text.splitlines()
    return [
        m.group("version")
        for line, outside in zip(lines, _outside_fences(lines))
        if outside and (m := _VERSION_HEADING_RE.match(line)) and m.group("version") != "Unreleased"
    ]


def render(
    text: str,
    fragments: list[Fragment],
    *,
    version: str | None = None,
    date: str | None = None,
    allow_empty: bool = False,
) -> str:
    """``CHANGELOG.md`` with ``fragments`` folded into ``[Unreleased]``, cut as ``version`` if given."""
    head, lines, tail = _split(text)
    intro, subsections = _parse_unreleased(lines)
    if version is not None:
        if version in _versions(text):
            raise ChangelogError(f"the changelog already has a '## [{version}]' section")
        if not date:
            raise ChangelogError("a release section needs a date")
        if not fragments and not subsections and not intro and not allow_empty:
            raise ChangelogError(
                f"[Unreleased] is empty and no fragment is pending: the '## [{version}]' "
                "section would be empty (pass --allow-empty to cut it anyway)"
            )
    if not fragments and version is None:
        return text

    names = [name for name, _ in subsections]
    bodies = dict(subsections)
    for fragment in fragments:
        if fragment.section not in bodies:
            names.insert(_insert_at(names, fragment.section), fragment.section)
            bodies[fragment.section] = ""
        bodies[fragment.section] = "\n".join(
            b for b in (bodies[fragment.section], fragment.body) if b
        )

    blocks = [intro] if intro else []
    blocks += [f"### {name}\n\n{bodies[name]}" if bodies[name] else f"### {name}" for name in names]
    section = "".join(f"{block}\n\n" for block in blocks)
    if version is not None:
        unreleased = f"{_UNRELEASED}\n\n## [{version}] - {date}\n\n{section}"
    else:
        unreleased = f"{_UNRELEASED}\n\n{section}"
    return head + unreleased + tail


def unreleased_section(text: str) -> str:
    """The ``[Unreleased]`` section of ``text``, heading included."""
    _, lines, _ = _split(text)
    return "\n".join([_UNRELEASED, *lines]).rstrip("\n") + "\n"


# --- guard and release check ---------------------------------------------------------


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    ).stdout


def resolve_base_ref(root: Path) -> str | None:
    for ref in ("origin/main", "main"):
        try:
            _git(root, "rev-parse", "--verify", "--quiet", ref)
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        return ref
    return None


def _first_heading_below_unreleased(text: str) -> str | None:
    tail = _split(text)[2]
    match = _VERSION_HEADING_RE.match(tail)
    return match.group("version") if match else None


def _entries(body: str) -> list[str]:
    """A subsection body as its top-level entries: each ``- `` bullet at column 0 with every
    line under it (nested bullets, continuation lines), trailing blank lines dropped."""
    entries: list[list[str]] = []
    for line in body.splitlines():
        if line.startswith("- ") or not entries:
            entries.append([line])
        else:
            entries[-1].append(line)
    return ["\n".join(lines).rstrip("\n") for lines in entries]


def _visible(text: str) -> str:
    """``text``'s lines outside fenced code blocks and HTML comments, right-stripped, framed by
    newlines so a whole line is found as ``\n<line>\n``."""
    lines = text.splitlines()
    kept: list[str] = []
    in_comment = False
    for line, outside in zip(lines, _outside_fences(lines)):
        if not outside:
            continue
        if in_comment or line.lstrip().startswith("<!--"):
            in_comment = "-->" not in line
            continue
        kept.append(line.rstrip())
    return "\n" + "\n".join(kept) + "\n"


def _moved_out(
    base: list[tuple[str, str]],
    head: list[tuple[str, str]],
    other_text: str,
    other_base_text: str = "",
) -> bool:
    """Whether ``head``'s subsections are ``base``'s with whole entries removed, every removed
    entry newly added, verbatim and as whole lines, to the other line's changelog (more copies
    outside fences and comments than at the merge-base): a filing correction that moves an
    entry to the line it shipped on, never an added, reworded or simply deleted one (ADR 0004,
    amendment of 2026-11-29)."""
    head_names = [name for name, _ in head]
    base_names = [name for name, _ in base]
    if [name for name in base_names if name in head_names] != head_names:
        return False  # a new or reordered subsection
    head_bodies = dict(head)
    removed: list[str] = []
    for name, body in base:
        kept = _entries(head_bodies.get(name, ""))
        # ``kept`` must be an in-order subsequence of the base entries.
        position = 0
        for entry in _entries(body):
            if position < len(kept) and entry == kept[position]:
                position += 1
            else:
                removed.append(entry)
        if position != len(kept):
            return False  # an entry was added or reworded
    if not removed:
        return False
    # Whole lines only, so a short entry cannot match inside a longer one; and each removed
    # copy needs a new copy on the other side, so an entry already there cannot excuse a deletion.
    other, other_base = _visible(other_text), _visible(other_base_text)
    return all(
        other.count(f"\n{entry}\n") - other_base.count(f"\n{entry}\n") >= removed.count(entry)
        for entry in set(removed)
    )


def _other(line: Line) -> Line:
    return SERVICE if line is PACKAGE else PACKAGE


def _guard_line(root: Path, line: Line, merge_base: str) -> list[str]:
    """``guard`` for one line, against the merge-base."""
    path = root / line.changelog
    try:
        base_text: str | None = _git(root, "show", f"{merge_base}:{line.changelog}")
    except subprocess.CalledProcessError:
        base_text = None
    if not path.is_file():
        if base_text is None and line is not PACKAGE:
            return []  # this line has no changelog yet, on either side
        return [f"{line.changelog} is missing: the {line.name} line's changelog must exist"]
    if base_text is None:
        # The changelog did not exist at the merge-base: compare against an empty
        # [Unreleased] rather than waving the change through, so a hand edit still fails closed.
        base_text = f"{_UNRELEASED}\n"
    text = path.read_text(encoding="utf-8")
    if _subsections(base_text) == _subsections(text):
        return []
    released = _first_heading_below_unreleased(text)
    if released is not None and released not in _versions(base_text) and not _subsections(text):
        return []
    consumed: list[Fragment] = []
    for fragment_path in _git(
        root, "ls-tree", "--name-only", merge_base, f"{line.fragment_dir}/"
    ).split():
        name = Path(fragment_path).name
        if name in _SKIPPED or (root / fragment_path).exists():
            continue
        try:
            issue, section, body = parse_text(
                name, _git(root, "show", f"{merge_base}:{fragment_path}"), line
            )
        except ChangelogError:
            continue
        consumed.append(Fragment(path=Path(fragment_path), issue=issue, section=section, body=body))
    if consumed and _subsections(render(base_text, _ordered(consumed))) == _subsections(text):
        return []
    other_line = _other(line)
    other = root / other_line.changelog
    if other.is_file():
        try:
            other_base = _git(root, "show", f"{merge_base}:{other_line.changelog}")
        except subprocess.CalledProcessError:
            other_base = ""
        if _moved_out(
            _subsections(base_text),
            _subsections(text),
            other.read_text(encoding="utf-8"),
            other_base,
        ):
            return []
    return [
        f"{line.changelog}: [Unreleased] was edited by hand. Add a fragment under "
        f"{line.fragment_dir}/ instead (see docs/changelog/unreleased/README.md); only "
        "'scripts/changelog.py collect' writes its subsections."
    ]


def guard(root: Path, base_ref: str | None, lines: tuple[Line, ...] = LINES) -> list[str]:
    """Refuse a hand edit of a line's ``[Unreleased]`` subsections, for each of ``lines``.

    The comparison is against the merge-base with ``base_ref``, not its tip, so a branch
    that is merely behind ``main`` (a release cut or another pull request's fragment
    landed meanwhile) is judged on its own change. Allowed: no change to the
    subsections (the opening paragraph is free text); a release cut, i.e. a new version
    section directly under ``[Unreleased]``; exactly what ``collect`` writes for the
    line's fragments this change deletes; or whole entries moved out, each found verbatim
    in the other line's changelog."""
    if base_ref is None:
        if os.environ.get("CI"):
            return [
                "no base ref to compare [Unreleased] with: fetch origin/main "
                "(git fetch origin main) before 'scripts/changelog.py guard'"
            ]
        print("warning: changelog guard skipped: no origin/main or main ref", file=sys.stderr)
        return []
    try:
        merge_base = _git(root, "merge-base", "HEAD", base_ref).strip()
    except subprocess.CalledProcessError:
        return [
            f"no merge-base between HEAD and {base_ref} (a shallow clone?): fetch the history "
            "(git fetch --unshallow origin, or fetch-depth: 0) so the guard can judge this change"
        ]
    errors: list[str] = []
    for line in lines:
        try:
            errors += _guard_line(root, line, merge_base)
        except ChangelogError as exc:
            # Name the changelog that is malformed, not the package one by default.
            errors.append(f"{line.changelog}: {exc}")
    return errors


def release_check(root: Path, version: str, line: Line = PACKAGE) -> list[str]:
    errors = []
    pending = [p.name for p in _fragment_paths(root, line)]
    flag = "--version" if line is PACKAGE else "--service-version"
    if pending:
        errors.append(
            f"{len(pending)} fragment(s) still pending in {line.fragment_dir}/ "
            f"({', '.join(pending)}); run 'scripts/changelog.py collect {flag} {version} "
            "--date <YYYY-MM-DD>' in the release PR and tag its merge commit"
        )
    path = root / line.changelog
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if version not in _versions(text):
        errors.append(f"{line.changelog} has no '## [{version}]' section")
    return errors


# --- command line --------------------------------------------------------------------


def _report(errors: list[str]) -> int:
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="changelog.py", description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--root", type=Path, default=REPO_ROOT, help="repository root (default: this checkout)"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate every fragment of both lines")
    guard_cmd = sub.add_parser("guard", help="refuse a hand edit of either line's [Unreleased]")
    guard_cmd.add_argument("--base", help="base ref (default: origin/main, then main)")
    preview_cmd = sub.add_parser("preview", help="print [Unreleased] as collect would write it")
    preview_cmd.add_argument(
        "--line", choices=[line.name for line in LINES], default=PACKAGE.name, help="release line"
    )
    collect_cmd = sub.add_parser(
        "collect", help="fold one line's fragments into its changelog and delete them"
    )
    collect_versions = collect_cmd.add_mutually_exclusive_group()
    collect_versions.add_argument(
        "--version", help="package line: cut '## [VERSION] - DATE' in CHANGELOG.md"
    )
    collect_versions.add_argument(
        "--service-version",
        help="service line: cut '## [service-vX.Y.Z] - DATE' in service/CHANGELOG.md",
    )
    collect_cmd.add_argument(
        "--date", help="the release date, YYYY-MM-DD (required with a version)"
    )
    collect_cmd.add_argument(
        "--allow-empty", action="store_true", help="cut a release section with no entries"
    )
    release_cmd = sub.add_parser(
        "release-check", help="no pending fragments and a section for the version"
    )
    release_versions = release_cmd.add_mutually_exclusive_group(required=True)
    release_versions.add_argument("--version", help="package line version, X.Y.Z")
    release_versions.add_argument("--service-version", help="service line tag, service-vX.Y.Z")
    args = parser.parse_args(argv)
    root: Path = args.root

    line = PACKAGE
    version: str | None = getattr(args, "version", None)
    if getattr(args, "service_version", None) is not None:
        line, version = SERVICE, args.service_version
        if not _SERVICE_VERSION_RE.match(version):
            parser.error(
                f"--service-version {version!r} is not service-vX.Y.Z[-pre] "
                "(the tag format service-release.yml accepts)"
            )
    elif version is not None and not _VERSION_RE.match(version):
        parser.error(f"--version {version!r} is not X.Y.Z[suffix] (no leading 'v')")
    if args.command == "preview":
        line = SERVICE if args.line == SERVICE.name else PACKAGE
    if args.command == "collect":
        if version is None and args.date is not None:
            parser.error("--date is only read with --version or --service-version")
        if version is not None:
            if args.date is None:
                parser.error("a version needs --date")
            try:
                datetime.date.fromisoformat(args.date)
            except ValueError:
                parser.error(f"--date {args.date!r} is not a YYYY-MM-DD date")

    try:
        if args.command == "check":
            return _report(check(root))
        if args.command == "guard":
            return _report(guard(root, args.base or resolve_base_ref(root)))
        if args.command == "release-check":
            assert version is not None  # the group is required
            return _report(release_check(root, version, line))

        errors = check(root, (line,))
        if errors:
            return _report(errors)
        fragments = load_fragments(root, line)
        path = root / line.changelog
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return _report([f"{line.changelog} is missing"])
        if args.command == "preview":
            print(unreleased_section(render(text, fragments)), end="")
            return 0
        rendered = render(
            text, fragments, version=version, date=args.date, allow_empty=args.allow_empty
        )
    except (ChangelogError, OSError, UnicodeDecodeError) as exc:
        return _report(
            [f"{line.changelog}: {exc}" if isinstance(exc, ChangelogError) else str(exc)]
        )
    path.write_text(rendered, encoding="utf-8")
    for fragment in fragments:
        fragment.path.unlink()
    print(f"collected {len(fragments)} fragment(s) into {line.changelog}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
