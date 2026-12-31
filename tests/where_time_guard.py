#!/usr/bin/env python3
"""The line look-up has a bound on its work for one file: a large file with many matches ends quickly, and only the
part the scan read is looked through. Made files only.

usage: python3 -I tests/where_time_guard.py
"""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import classify  # noqa: E402

failed = []


def check(label, ok, seen=""):
    print("  %s %s" % ("ok  " if ok else "FAIL", label) + ("" if ok else " -- %r" % (seen,)))
    if not ok:
        failed.append(label)


def said(folder, body, matched, count, **more):
    path = os.path.join(folder, "f.md")
    with open(path, "wb") as handle:
        handle.write(body)
    found = [{"id": "GLS-X-%03d" % n, "name": "rule %d" % n, "severity": "high", "matched_text": matched} for n in range(count)]
    doc = dict({"findings": found, "findings_count": count, "threat_found": True}, **more)
    return classify.classify(1, json.dumps(doc), path)["detail"]


with tempfile.TemporaryDirectory() as folder:
    run = (("la " * 26).strip() + "\n").encode() * 13_000  # about 1 MB of one short word
    near = "la " * 16 + "lo"  # 50 signs that nearly fit at every place and are nowhere
    start = time.perf_counter()
    detail = said(folder, run, near, 100)
    took = time.perf_counter() - start
    check("1 MB of one short word, 100 matches that are not there: under 4 seconds", took < 4, "%.1f s" % took)
    check("... 20 are named with no line, and 80 are counted", detail.count(classify.NO_LINE) == 20 and detail.endswith("\n80 more not shown"), detail[-80:])

    far = b"plain line\n" * 100_000 + b"the words past the part read\n"  # the last line starts past 1 MiB
    check("words past the first 1 MiB get no line", said(folder, far, "the words past the part read", 1).endswith(classify.NO_LINE))
    two = b"the words\n" + b"x\n" * 40 + b"the words\n"
    check("a scan that stopped early: the places are counted in what it read", said(folder, two, "the words", 1, truncated=True, bytes_scanned=30).endswith("- line 1"))
    check("a scan that read the whole file: both places", said(folder, two, "the words", 1, bytes_scanned=30).endswith("line 1 (first of 2 places)"))
    check("a matched text longer than the scanner hands back is not looked for", said(folder, b"a" * 300, "a" * 201, 1).endswith(classify.NO_LINE))

sys.exit(1 if failed else 0)
