#!/usr/bin/env python3
"""The entry's one write in the checkout: its report, as a new file of its own, never through a link.

usage: report.py clear <path>    a link under that name is removed, as a link
       report.py write <path>    (the report on stdin) exit 0 when written; else one plain line and exit 1

The repository's files are a stranger's on a fork's pull request, the one under the report's name too.
Standard library only.
"""
import os
import sys
import tempfile


def clear(path):
    if os.path.islink(path):
        os.remove(path)


def write(path, body):
    """A new file beside `path`, then renamed onto it: a rename replaces a link and never follows one."""
    handle, new = tempfile.mkstemp(prefix=".sunglasses-", suffix=".tmp", dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(body)
        os.chmod(new, 0o644)
        os.replace(new, path)
    finally:
        if os.path.lexists(new):
            os.remove(new)


def main(argv):
    if len(argv) != 2 or argv[0] not in ("clear", "write"):
        sys.exit("usage: report.py clear|write <path>")
    try:
        if argv[0] == "clear":
            clear(argv[1])
        else:
            write(argv[1], sys.stdin.buffer.read())
    except OSError as error:
        print("::warning::Sunglasses did not write its report file (%s). No report is uploaded." % type(error).__name__)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
