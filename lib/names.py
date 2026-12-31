#!/usr/bin/env python3
"""A file name is a stranger's text (on a fork's pull request). This writes one for the four places it is printed.

usage: names.py data|property|text|markdown <value>
  data      the message of a workflow command: percent, CR and LF, as GitHub's toolkit escapes them
  property  a property of one, such as file=: the same, then colon and comma
  text      a plain line of the step log: no line break, no control byte, no sign that reorders text, and no '##[',
            which the runner reads as a command anywhere in a line
  markdown  the job summary: the text form, with HTML and Markdown signs written as character references
"""
import re
import sys

_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_MARKUP = re.compile(r"[&<>\"`*_\[\]~|\\]")
# Unicode's bidirectional controls: a name that holds one is drawn in another order and can read as another name.
_REORDER = re.compile("[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_SHORT = {"\r": "\\r", "\n": "\\n", "\t": "\\t"}


def data(value):
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def prop(value):
    return data(value).replace(":", "%3A").replace(",", "%2C")


def text(value):
    value = _CTRL.sub(lambda m: _SHORT.get(m.group(), "\\x%02x" % ord(m.group())), value)
    value = _REORDER.sub(lambda m: "\\u%04x" % ord(m.group()), value)
    return value.replace("##[", "## [")


def markdown(value):
    return _MARKUP.sub(lambda m: "&#%d;" % ord(m.group()), text(value))


FORMS = {"data": data, "property": prop, "text": text, "markdown": markdown}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in FORMS:
        sys.exit("usage: names.py data|property|text|markdown <value>")
    # A command keeps the name's own bytes, so that the annotation points at the file; the rest must be valid UTF-8.
    errors = "surrogateescape" if sys.argv[1] in ("data", "property") else "replace"
    sys.stdout.buffer.write(FORMS[sys.argv[1]](sys.argv[2]).encode("utf-8", errors))
