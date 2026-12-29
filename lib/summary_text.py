"""Place the scanner's own text in a GitHub job summary so that none of it acts as markup.

usage: summary_text.py heading|block < text
  heading: the first non-empty line, every Markdown and HTML character escaped (one line out)
  block:   the whole text in a fenced block whose fence is longer than any backtick run in it,
           control bytes other than tab and newline removed, cut at LIMIT bytes with one line saying so.
The Action writes no sentence about the grade: this file only escapes and fences what the scanner printed.
"""
import re
import sys

LIMIT = 900_000          # GitHub refuses a step summary over 1 MiB; leave room for the scan's own part
_CTRL = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|[\x00-\x08\x0b-\x1f\x7f]")
_MD = re.compile(r"([\\`*_{}\[\]()#+\-.!|~>])")


def clean(text):
    return _CTRL.sub("", text)


def heading(text):
    first = next((l for l in clean(text).splitlines() if l.strip()), "")
    first = first.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return _MD.sub(r"\\\1", first.strip())


def block(text):
    body = clean(text)
    cut = False
    raw = body.encode("utf-8")
    if len(raw) > LIMIT:
        body = raw[:LIMIT].decode("utf-8", "ignore")
        body = body[: body.rfind("\n") + 1] if "\n" in body else body
        cut = True
    longest = max((len(m) for m in re.findall(r"`+", body)), default=0)
    fence = "`" * max(3, longest + 1)
    out = fence + "text\n" + body + ("" if body.endswith("\n") else "\n") + fence + "\n"
    if cut:
        out += "\n_The text above was cut at %d bytes. The step log holds it whole._\n" % LIMIT
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("heading", "block"):
        sys.exit("usage: summary_text.py heading|block < text")
    data = sys.stdin.buffer.read().decode("utf-8", "replace")
    sys.stdout.write(heading(data) + "\n" if sys.argv[1] == "heading" else block(data))
