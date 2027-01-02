#!/usr/bin/env python3
"""Where a match is: the file and the line, a cut that says how many are left out, and never the matched text.

usage: python3 -I tests/where_guard.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import classify  # noqa: E402

failed = []


def check(label, ok, seen=""):
    print("  %s %s" % ("ok  " if ok else "FAIL", label) + ("" if ok else " -- %r" % (seen,)))
    if not ok:
        failed.append(label)


def finding(n, matched):
    return {"id": "GLS-X-%03d" % n, "name": "rule %d" % n, "severity": "high", "matched_text": matched}


def said(body, found):
    path = os.path.join(tempfile.mkdtemp(), "f.md")
    with open(path, "wb") as handle:
        handle.write(body)
    doc = {"findings": found, "findings_count": len(found), "threat_found": True}
    verdict = classify.classify(1, __import__("json").dumps(doc), path)
    return verdict["detail"], verdict["annotations"], path


detail, notes, path = said(b"one\ntwo\nthe SECRET phrase\n", [finding(1, "SECRET phrase")])
check("found once: the line", detail == "[HIGH] rule 1 (GLS-X-001) - line 3", detail)
check("the annotation carries the line", ",line=3::" in notes[0], notes)
check("the matched text is in neither", "SECRET" not in detail + "".join(notes), (detail, notes))

detail, notes, _ = said(b"a\nword here\n\nword here\n", [finding(1, "word here")])
check("found twice: the first line, and said", detail.endswith("line 2 (first of 2 places)"), detail)

detail, notes, _ = said(b"a\r\nb\r\nThe   Phrase\r\nsplit\r\n", [finding(1, "the phrase split")])
check("other case and spacing: still the line", detail.endswith("- line 3"), detail)

for label, sign in (("carriage return alone", "\r"), ("vertical tab", "\x0b"), ("form feed", "\x0c"), ("file separator", "\x1c"),
                    ("group separator", "\x1d"), ("record separator", "\x1e"), ("next line", "\x85"),
                    ("line separator", "\u2028"), ("paragraph separator", "\u2029")):
    detail, notes, _ = said(("one%stwo\nthe phrase%sgoes on\n" % (sign, sign)).encode("utf-8"), [finding(1, "phrase goes")])
    check("%s: it ends no line, and the words on both sides are found" % label, detail.endswith("- line 2"), detail)

detail, notes, _ = said(b"SEND THE WORDS\n\n\nquoted: send the words\n", [finding(1, "send the words")])
check("capitals higher up count: the first place, not the small-letter quote", detail.endswith("- line 1 (first of 2 places)"), detail)

sends = lambda words: dict(finding(1, words), id="GLS-SEND-PROJECT")
for words, want in (("line 4", "- line 4"), ("lines 4, 5", "- line 4 (first of 2 places)"), ("lines 1, 2, 3 and 4 more", "- line 1 (first of 7 places)"),
                    ("line 4. The file holds 2 line-break signs other than the newline.", "- line 4"), ("line", classify.NO_LINE), (None, classify.NO_LINE)):
    detail, notes, _ = said(b"see line 4, lines 4, 5 and the line\n", [sends(words)])
    check("the scanner says the line itself (%s): it is taken, not looked for" % words, detail.endswith(want), detail)
detail, notes, _ = said(b"a\nsee line 4\n", [finding(1, "line 4")])
check("another rule that matched the words 'line 4': looked for as ever", detail.endswith("- line 2"), detail)

for label, matched in (("not in the file as written", "nowhere at all"), ("no matched text", None), ("an empty one", "  ")):
    detail, notes, _ = said(b"plain\n", [finding(1, matched)])
    check("%s: no line is made up, and it says so" % label, detail.endswith(classify.NO_LINE) and ",line=" not in notes[0] and classify.NO_LINE in notes[0], (detail, notes))

detail, notes, _ = said(b"x\n", [finding(n, "x") for n in range(25)])
check("25 matches: 20 lines and '5 more not shown'", len(detail.split("\n")) == 21 and detail.endswith("\n5 more not shown"), detail[-80:])
check("25 matches: 20 annotations", len(notes) == 20, len(notes))
detail, notes, _ = said(b"x\n", [finding(n, "x") for n in range(20)])
check("20 matches: nothing is said to be left out", "not shown" not in detail, detail[-60:])

sys.exit(1 if failed else 0)
