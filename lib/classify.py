#!/usr/bin/env python3
"""Normalise one `sunglasses scan --file` run into a verdict the Action can act on.

Why this exists
---------------
Before v1.1 the Action inferred meaning from the exit code alone:
`if [ "$code" -ne 0 ]` -> "injection detected". That was true against the CLI
contract of the day (0 = clean, non-zero = threat) and became false the moment
the scanner grew a richer exit map. It also meant a crashed scanner, a missing
file and a poisoned README were all reported to the user's PR with the same
sentence.

So we read the scanner's own JSON document and treat the exit code as a hint,
not as the meaning. Anything we cannot positively classify is an operational
failure, never a finding: the Action must be able to say "I did not look at
this" without saying "this is an attack".

Version compatibility (measured 2026-09-06 against both builds, see tests/)
--------------------------------------------------------------------------
* `--json` is the flag we use. On the published 0.5.5 `--output json` is
  silently ignored and prints the human screen; `--json` emits a real document
  on both builds. Do not "modernise" this to `--output json`.
* 0.5.5 documents: event_id, decision, severity, channel, truncated,
  bytes_scanned, extraction_complete, extraction_warnings, findings_count,
  patterns_fired, findings, latency_ms, source.
* 0.5.6 adds the explicit axes: threat_found, inspection_complete, is_clean,
  and an error document {error, hint, scanned, exit_code, ...}.
  We prefer the explicit axes and fall back to deriving them, so the Action
  works on the version CI installs today and on the one being published.
"""

from __future__ import annotations

import bisect
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the Action's own lib, never the folder that is read
import names  # noqa: E402

# The scanner's exit map (v0.5.6). Older builds use a subset; we never rely on
# these alone, they only break ties.
EXIT_CLEAN, EXIT_THREAT, EXIT_USAGE, EXIT_INCOMPLETE = 0, 1, 2, 3

# Verdict kinds the Action understands.
CLEAN, THREAT, INCOMPLETE, ERROR = "clean", "threat", "incomplete", "error"


def _first_json_object(raw: str):
    """Return the scanner's JSON document, or None if it did not emit one.

    A crash prints a traceback to stderr and nothing to stdout; a build that
    ignores the format flag prints an ANSI human screen. Both land here as
    None, which the caller turns into an operational failure rather than a
    finding.
    """
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        doc = json.loads(raw)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def _reasons(doc: dict) -> list:
    """Human-readable reasons the scan was not complete, in the scanner's words."""
    out = []
    for warning in doc.get("extraction_warnings") or []:
        if isinstance(warning, str) and warning.strip():
            out.append(warning.strip())
    if doc.get("truncated"):
        scanned = doc.get("bytes_scanned")
        out.append(
            "only the first %s bytes were scanned" % scanned
            if isinstance(scanned, int)
            else "the file was truncated before the end was scanned"
        )
    err = doc.get("error")
    if isinstance(err, str) and err.strip():
        out.append(err.strip())
    hint = doc.get("hint")
    if isinstance(hint, str) and hint.strip():
        out.append(hint.strip())
    return out


def _threat_found(doc: dict) -> bool:
    """Prefer the explicit axis; derive it on builds that lack one."""
    if isinstance(doc.get("threat_found"), bool):
        return doc["threat_found"]
    count = doc.get("findings_count")
    if isinstance(count, int):
        return count > 0
    findings = doc.get("findings")
    if isinstance(findings, list):
        return len(findings) > 0
    return str(doc.get("decision", "")).lower() in ("block", "deny")


def _inspection_complete(doc: dict):
    """True / False, or None when this build cannot tell us.

    None matters: on 0.5.5 an uninspected ZIP reports extraction_complete=true,
    so we must not dress a guess up as knowledge.
    """
    if isinstance(doc.get("inspection_complete"), bool):
        return doc["inspection_complete"]
    parts = []
    if isinstance(doc.get("extraction_complete"), bool):
        parts.append(doc["extraction_complete"])
    if isinstance(doc.get("truncated"), bool):
        parts.append(not doc["truncated"])
    if not parts:
        return None
    return all(parts)


def classify(exit_code: int, stdout: str, path: str) -> dict:
    """Return {kind, reasons, detail, exit_code, path, findings_count}."""
    doc = _first_json_object(stdout)

    if doc is None:
        # No parseable document. Never a finding: we do not know what happened,
        # and "I could not read the scanner" must not become "this file attacks
        # your agent". This is the branch that catches an uncaught traceback,
        # which exits 1 -- the same code as a real threat.
        return {
            "kind": ERROR,
            "path": path,
            "exit_code": exit_code,
            "findings_count": 0,
            "reasons": [
                "the scanner produced no readable result (exit %d)" % exit_code
            ],
            "detail": "",
        }

    # An explicit error document, whatever the exit code says.
    if doc.get("error") or doc.get("scanned") is False:
        return {
            "kind": ERROR,
            "path": path,
            "exit_code": exit_code,
            "findings_count": 0,
            "reasons": _reasons(doc) or ["the scanner reported an error"],
            "detail": "",
        }

    if exit_code == EXIT_USAGE:
        return {
            "kind": ERROR,
            "path": path,
            "exit_code": exit_code,
            "findings_count": 0,
            "reasons": _reasons(doc) or ["usage or operational error"],
            "detail": "",
        }

    count = doc.get("findings_count")
    count = count if isinstance(count, int) else len(doc.get("findings") or [])

    # A threat outranks incompleteness: finding something is still finding it,
    # and the user needs to see it. The reasons list still carries the
    # incompleteness so the summary can say both.
    if _threat_found(doc):
        shown, more = _matches(doc, path)  # one look-up for the file, for the summary and the annotations
        return {
            "kind": THREAT,
            "path": path,
            "exit_code": exit_code,
            "findings_count": count,
            "reasons": _reasons(doc),
            "detail": _describe_findings(shown, more),
            "annotations": _annotations(shown, path),
            # A match does not stand for the part that was never read: such a file is a finding and not inspected.
            "partly": exit_code == EXIT_INCOMPLETE or _inspection_complete(doc) is False,
        }

    complete = _inspection_complete(doc)
    if exit_code == EXIT_INCOMPLETE or complete is False:
        return {
            "kind": INCOMPLETE,
            "path": path,
            "exit_code": exit_code,
            "findings_count": 0,
            "reasons": _reasons(doc) or ["the file was not fully inspected"],
            "detail": "",
        }

    if exit_code != EXIT_CLEAN:
        # Non-zero we have no name for. Conservative by construction.
        return {
            "kind": ERROR,
            "path": path,
            "exit_code": exit_code,
            "findings_count": 0,
            "reasons": ["unexpected scanner exit code %d" % exit_code],
            "detail": "",
        }

    return {
        "kind": CLEAN,
        "path": path,
        "exit_code": exit_code,
        "findings_count": 0,
        "reasons": [],
        "detail": "",
    }


# A file's matches that are written out. The rest are counted, never dropped without a word.
MOST_SHOWN = 20
NO_LINE = "line not given by the scanner"
# The bounds of the look-up. A file and its matches can come from a stranger's pull request, so the work for one
# file is bounded: one pass, over the part the scan read, for the matches that are named.
_SCANNED_AT_MOST = 1024 * 1024  # the scanner reads the first 1 MiB of a file
# The scanner hands back at most 50 signs for a pattern, and a keyword with 30 signs around it (the longest keyword
# has 70). A search can cost the file's size times the length sought, so a longer text is not looked for.
_LONGEST_LOOKED_UP = 200


def _read(path, limit):
    """The first `limit` signs of the file as written, or "" when it cannot be read as a file."""
    try:
        if not os.path.isfile(path):
            return ""
        with open(path, "rb") as handle:
            text = handle.read(4 * limit).decode("utf-8", "replace")[:limit]  # a sign is at most 4 bytes
    except OSError:
        return ""
    return text


def _fold(text):
    """(folded, starts, numbers): the text in small letters with every run of blanks and line breaks as one space,
    and for each line that holds a word, where it starts in that and which line of the file it is. A line ends at a
    newline and nowhere else, as an editor and the scanner count them: a carriage return alone, a form feed or a
    Unicode line sign is a blank between words and moves no number."""
    parts, starts, numbers, at = [], [], [], 0
    for number, line in enumerate(text.split("\n"), 1):
        words = " ".join(line.lower().split())
        if words:
            parts.append(words)
            starts.append(at)
            numbers.append(number)
            at += len(words) + 1
    return " ".join(parts), starts, numbers


def _where(folded, matched):
    """(line, places) of what a rule matched, with case and spacing folded, else (None, 0).

    Folded from the start: the scanner hands the matched text back in small letters, so a search as written
    would pass over the words in capitals and name a later quote of them alone. The scanner gives the matched
    text and no line. A match it read through a disguise is not in the file as written, and then no line is made up."""
    text, starts, numbers = folded
    if not isinstance(matched, str) or len(matched) > _LONGEST_LOOKED_UP:
        return None, 0
    sought = " ".join(matched.lower().split())
    first = text.find(sought) if sought else -1
    if first < 0:
        return None, 0
    return numbers[bisect.bisect_right(starts, first) - 1], text.count(sought, first)


# One rule gives its line itself, in the place of the matched text: "line 4", "lines 4, 5" or "lines 1, 2, 3 and 4 more",
# with a sentence after it where the file holds unusual line-break signs. Those words are the scanner's own and are never
# looked for in the file: a file that says "line 4" somewhere would answer with that place.
_SAYS_ITS_LINE = "GLS-SEND-PROJECT"
_OWN_LINES = re.compile(r"lines? ([1-9][0-9]{0,8}(?:, [1-9][0-9]{0,8})*)(?: and ([1-9][0-9]{0,8}) more)?(?:\.|$)")


def _own_line(matched):
    """(line, places) as the scanner said them, else (None, 0)."""
    said = _OWN_LINES.match(matched) if isinstance(matched, str) else None
    if not said:
        return None, 0
    lines = said.group(1).split(", ")
    return int(lines[0]), len(lines) + int(said.group(2) or 0)


def _scanned(doc):
    """How far into the file the scan read: its own count where it says it stopped early, else its limit."""
    count = doc.get("bytes_scanned")
    if doc.get("truncated") and type(count) is int and 0 < count < _SCANNED_AT_MOST:
        return count
    return _SCANNED_AT_MOST


def _matches(doc, path):
    """(shown, more): [(label, line, places)] for the matches that are named, and how many are left out. The label
    holds the rule's words only, never what it matched."""
    named = []
    for finding in doc.get("findings") or []:
        if not isinstance(finding, dict):
            continue
        pid = finding.get("id") or finding.get("pattern_id") or ""
        sev = str(finding.get("severity", "")).upper()
        name = finding.get("name") or finding.get("title") or finding.get("category") or ""
        bits = [b for b in ("[%s]" % sev if sev else "", name, "(%s)" % pid if pid else "") if b]
        if bits:
            named.append((" ".join(bits), finding.get("matched_text"), pid == _SAYS_ITS_LINE))
    folded = _fold(_read(path, _scanned(doc))) if named else ("", [], [])
    return [(label,) + (_own_line(matched) if own else _where(folded, matched)) for label, matched, own in named[:MOST_SHOWN]], max(0, len(named) - MOST_SHOWN)


def _place(line, places):
    if line is None:
        return NO_LINE
    return "line %d" % line if places == 1 else "line %d (first of %d places)" % (line, places)


def _describe_findings(shown: list, more: int) -> str:
    """A compact, plain-text finding list for the job summary."""
    lines = ["%s - %s" % (label, _place(line, places)) for label, line, places in shown]
    if more:
        lines.append("%d more not shown" % more)
    return "\n".join(lines)


def _annotations(shown: list, path: str) -> list:
    """One ::error command per match that is shown, with line= where the line is known."""
    out = []
    for label, line, places in shown or [("", None, 0)]:
        at = ",line=%d" % line if line else ""
        said = "A Sunglasses rule matched in %s, %s%s. A line to read: an honest file can match too, so this is not proof of an attack." % (
            path, _place(line, places), ": " + label if label else "")
        out.append("::error file=%s%s::%s" % (names.prop(path), at, names.data(said)))
    return out


def main() -> int:
    if len(sys.argv) < 3:
        sys.stderr.write("usage: classify.py <exit_code> <path>  (scanner stdout on stdin)\n")
        return 2
    try:
        code = int(sys.argv[1])
    except ValueError:
        code = -1
    verdict = classify(code, sys.stdin.read(), sys.argv[2])
    json.dump(verdict, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
