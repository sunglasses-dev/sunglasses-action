#!/usr/bin/env python3
"""A file name is a stranger's text (on a fork's pull request). This writes one for the four places it is printed.

usage: names.py data|property|text|markdown <value>
  data      the message of a workflow command: no hidden sign (a line break is written \\n or \\r, so none is drawn
            inside a name), then percent as GitHub's toolkit escapes it
  property  a property of one, such as file=: percent, CR, LF, colon and comma. The name's own signs, all of them
  text      a plain line of the step log: no line break, no hidden sign, and no '##[', which the runner reads as a
            command anywhere in a line
  markdown  the job summary: the text form, with HTML and Markdown signs written as character references
"""
import re
import sys
import unicodedata

_MARKUP = re.compile(r"[&<>\"`*_\[\]~|\\]")
_SHORT = {"\r": "\\r", "\n": "\\n", "\t": "\\t"}


def _hidden(sign):
    """The signs the scanner's own reports write as escapes (`display_name`): controls, signs that reorder or hide
    text (zero-width, tags, old format signs), line and paragraph separators, and code points with no sign of their
    own (a byte that is not UTF-8, private use, unassigned). tests/name_guard.py holds the two sets to each other."""
    return unicodedata.category(sign) in ("Cc", "Cf", "Zl", "Zp", "Cs", "Co", "Cn")


def _as_escape(sign):
    code = ord(sign)
    return _SHORT.get(sign) or ("\\x%02x" % code if code < 0x100 else "\\u%04x" % code if code < 0x10000 else "\\U%08x" % code)


def _visible(value):
    return "".join(_as_escape(sign) if _hidden(sign) else sign for sign in value)


def _escaped(value):
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def data(value):
    return _escaped(_visible(value))          # visible first: the percent form of a line break is drawn as one


def prop(value):
    return _escaped(value).replace(":", "%3A").replace(",", "%2C")


def text(value):
    return _visible(value).replace("##[", "## [")


def markdown(value):
    return _MARKUP.sub(lambda m: "&#%d;" % ord(m.group()), text(value))


FORMS = {"data": data, "property": prop, "text": text, "markdown": markdown}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in FORMS:
        sys.exit("usage: names.py data|property|text|markdown <value>")
    # A command keeps the name's own bytes, so that the annotation points at the file; the rest must be valid UTF-8.
    errors = "surrogateescape" if sys.argv[1] in ("data", "property") else "replace"
    sys.stdout.buffer.write(FORMS[sys.argv[1]](sys.argv[2]).encode("utf-8", errors))
