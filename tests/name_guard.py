#!/usr/bin/env python3
"""File names that hold the signs a workflow command is made of: each is scanned, and none of them speaks to the runner.

usage: python3 -I tests/name_guard.py   (SUNGLASSES_BIN and PYTHON_BIN as for entrypoint.sh)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "lib"))
import names  # noqa: E402

failed = []


def check(label, ok, seen=""):
    print("  %s %s" % ("ok  " if ok else "FAIL", label) + ("" if ok else " -- %r" % (seen,)))
    if not ok:
        failed.append(label)


def unescape(value, pairs):
    for escaped, sign in pairs:
        value = value.replace(escaped, sign)
    return value


DATA = (("%0D", "\r"), ("%0A", "\n"), ("%25", "%"))
PROPERTY = DATA[:2] + (("%3A", ":"), ("%2C", ","), ("%25", "%"))


def as_the_runner_reads(log):
    """(commands, plain lines), after actions/runner ActionCommand.cs: '::cmd props::data' at the start of a line, '##[' anywhere."""
    commands, plain = [], []
    for line in re.split(r"\r\n|\r|\n", log):
        body = line.lstrip()
        end = body.find("::", 2) if body.startswith("::") else -1
        if end < 0:
            plain.append(line)
            continue
        info, _, rest = body[2:end].partition(" ")
        props = dict(p.split("=", 1) for p in rest.split(",") if "=" in p)
        commands.append((info, {k: unescape(v, PROPERTY) for k, v in props.items()}, unescape(body[end + 2:], DATA)))
    return commands, plain


# one sign at a time, through the forms and back
for sign, label in (("%", "percent"), ("\r", "carriage return"), ("\n", "line feed"), (":", "colon"), (",", "comma")):
    name = "a%sb.md" % sign
    check("property form: %s comes back whole" % label, unescape(names.prop(name), PROPERTY) == name, names.prop(name))
    check("property form: %s is not written raw" % label, sign == "%" or sign not in names.prop(name), names.prop(name))
    if sign not in "\r\n":
        check("data form: %s comes back whole" % label, unescape(names.data(name), DATA) == name, names.data(name))
    check("log and summary forms: %s makes no second line" % label,
          not re.search(r"[\r\n]", names.text(name) + names.markdown(name)), names.text(name))
check("a percent that reads like an escape stays itself", unescape(names.prop("a%2Cb%0A.md"), PROPERTY) == "a%2Cb%0A.md")
check("log form: no '##[' is left", "##[" not in names.text("x##[add-mask]y ####[[z.md"), names.text("x##[add-mask]y ####[[z.md"))
check("summary form: no tag, link or code span", not re.search(r"[<>`\[\]]", names.markdown("<b>`x`[y](z).md")), names.markdown("<b>`x`[y](z).md"))

# the signs that change the order in which a line is drawn: every one of Unicode's bidirectional controls
REORDER = "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"


for sign in REORDER:
    name, escape = "a%sb.md" % sign, "\\u%04x" % ord(sign)
    check("log form: U+%04X is shown as an escape" % ord(sign), names.text(name) == "a%sb.md" % escape, names.text(name))
    check("summary form: U+%04X is shown as an escape" % ord(sign),
          names.markdown(name) == "a&#92;%sb.md" % escape[1:], names.markdown(name))
    check("message form: U+%04X is shown as an escape" % ord(sign), names.data(name) == "a%sb.md" % escape, names.data(name))
    check("property form: U+%04X stays the name's own" % ord(sign), unescape(names.prop(name), PROPERTY) == name)
check("letters and marks of other scripts stay as they are", names.text("\u05d0\u0627\u064e e\u0301.md") == "\u05d0\u0627\u064e e\u0301.md")

# every other kind of hidden sign, one of each at least, with the escape it is shown as
OTHERS = {
    "a control byte": ("\x1b", "\\x1b"), "a tab": ("\t", "\\t"), "DEL": ("\x7f", "\\x7f"),
    "a C1 control": ("\x85", "\\x85"), "another C1 control": ("\x9b", "\\x9b"),
    "a zero-width space": ("\u200b", "\\u200b"), "a zero-width joiner": ("\u200d", "\\u200d"),
    "a byte order mark": ("\ufeff", "\\ufeff"), "a soft hyphen": ("\xad", "\\xad"),
    "a line separator": ("\u2028", "\\u2028"), "a paragraph separator": ("\u2029", "\\u2029"),
    "a tag sign": ("\U000e0041", "\\U000e0041"), "an old format sign": ("\u206a", "\\u206a"),
    "a private use sign": ("\ue000", "\\ue000"), "an unassigned code point": ("\u0378", "\\u0378"),
}
for label, (sign, escape) in OTHERS.items():
    name = "a%sb.md" % sign
    check("log form: %s is shown as an escape" % label, names.text(name) == "a%sb.md" % escape, names.text(name))
    check("summary form: %s is shown as an escape" % label,
          names.markdown(name) == "a&#92;%sb.md" % escape[1:], names.markdown(name))
    check("message form: %s is shown as an escape" % label, names.data(name) == "a%sb.md" % escape, names.data(name))
    check("property form: %s stays the name's own" % label, unescape(names.prop(name), PROPERTY) == name)
odd = b"a\xffb.md".decode("utf-8", "surrogateescape")
check("a byte that is not UTF-8 is shown in the log, summary and message forms",
      names.text(odd) == names.data(odd) == "a\\udcffb.md" and names.markdown(odd) == "a&#92;udcffb.md", ascii(names.text(odd)))

for sign, escape, label in (("\r", "\\r", "a carriage return"), ("\n", "\\n", "a line feed")):
    name = "a%sb.md" % sign
    check("message form: %s is shown as an escape, and GitHub draws no line break" % label,
          unescape(names.data(name), DATA) == "a%sb.md" % escape, names.data(name))

# one set, the scanner's: every code point, asked of the installed scanner's `display_name` under its own Python
SAME = """
import sys
sys.path.insert(0, sys.argv[1])
import names
from sunglasses.grade import display_name
print(sum(1 for code in range(0x110000) if chr(code) != chr(92) and names._hidden(chr(code)) != (display_name(chr(code)) != chr(code))))
"""
same = subprocess.run([os.environ.get("PYTHON_BIN") or sys.executable, "-I", "-c", SAME, os.path.join(ROOT, "lib")],
                      capture_output=True, text=True, timeout=600)
if "cannot import name 'display_name'" in same.stderr or "No module named 'sunglasses.grade'" in same.stderr:
    print("  --   not compared: this scanner has no `display_name`")        # an older release, chosen with `version`
else:
    check("the hidden signs are the ones the scanner's own reports escape", same.stdout.strip() == "0",
          same.stdout.strip() or same.stderr.strip().splitlines()[-1:])

# the whole entry, on a made repository
bad = open(os.path.join(HERE, "fixtures", "threat", "README.md"), "rb").read()
fine = open(os.path.join(HERE, "fixtures", "clean", "README.md"), "rb").read()
FILES = {
    "README.md": fine,
    "a\n::warning::planted.md": bad,
    "README.md\nREADME.md": bad,            # one name per line read this as README.md twice and never opened it
    "c\rd.md": bad,
    "p%2C,q:r.md": bad,
    "x##[warning]planted.md": fine,
    "<img src=y>`z`.md": bad,
    "docs/e\nf.txt": bad,
    "-a.md": bad,                           # a name is handed to the scanner as a name, never as an option
    "--help.md": fine,
    "-d/g.md": bad,
    "turned\u202edm.\u2066.md": bad,        # drawn as it stands, the name reads as another one
    "also\u200fturned.md": fine,
    "tag\U000e0041sign.md": bad,
    "zero\u200bwidth.md": fine,
    "line\u2028sep.md": bad,
}
work = tempfile.mkdtemp()
repo, summary = os.path.join(work, "repo"), os.path.join(work, "summary.md")
for rel, body in FILES.items():
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(body)
env = dict(os.environ, GITHUB_STEP_SUMMARY=summary)
env.pop("INPUT_PATHS", None)
run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
log = (run.stdout + run.stderr).decode("utf-8", "replace")
commands, plain = as_the_runner_reads(log)
threats = sorted(rel for rel, body in FILES.items() if body is bad)

check("the job fails", run.returncode == 1, run.returncode)
check("every file is inspected", "%d inspected, %d with findings, 0 not inspected, 0 failed" % (len(FILES), len(threats)) in log, plain[-6:])
check("only the entry's own commands are read", bool(commands) and {c[0] for c in commands} == {"error"}, commands)
check("each annotation points at the file it speaks of", sorted({c[1].get("file", "") for c in commands}) == threats, commands)
PLANTED = {"\u202e": "\\u202e", "\u2066": "\\u2066", "\u200f": "\\u200f", "\U000e0041": "\\U000e0041", "\u200b": "\\u200b", "\u2028": "\\u2028"}
written = lambda name: "".join(dict(PLANTED, **{"\r": "\\r", "\n": "\\n"}).get(sign, sign) for sign in name)
check("each message holds the whole name", all(written(c[1].get("file", "\0")) in c[2] for c in commands), commands)
hides = lambda value: [sign for sign in PLANTED if sign in value]
check("no message holds a hidden sign or a line break", not [c for c in commands if hides(c[2]) or "\n" in c[2] or "\r" in c[2]],
      [ascii(c[2]) for c in commands if hides(c[2]) or "\n" in c[2] or "\r" in c[2]])
check("no line holds '##['", not [line for line in plain if "##[" in line], plain)
page = open(summary, encoding="utf-8").read()
check("the summary holds no tag from a name", "<img" not in page, page)
check("no log line holds a hidden sign", not [line for line in plain if hides(line)], [ascii(l) for l in plain if hides(l)])
check("the summary holds no hidden sign", not hides(page), ascii(hides(page)))
check("the summary lists every file with a finding", page.count("a rule matched, a line to read</summary>") == len(threats), page)

# the same names through a list of patterns: what a pattern finds is one name each
spaced = {"two words.md": bad, "a *.md": bad, "docs/in here/g.txt": bad}
for rel, body in spaced.items():
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(body)
env["INPUT_PATHS"] = "*.md docs/*\n-d"
run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
log = (run.stdout + run.stderr).decode("utf-8", "replace")
commands, plain = as_the_runner_reads(log)
every = sorted(threats + list(spaced))
check("patterns: the job fails", run.returncode == 1, run.returncode)
check("patterns: every file is inspected",
      "%d inspected, %d with findings, 0 not inspected, 0 failed" % (len(FILES) + len(spaced), len(every)) in log, plain[-6:])
check("patterns: each annotation points at the file it speaks of", sorted({c[1].get("file", "") for c in commands}) == every, commands)

# an explicit path that is not there is named, and speaks to no one
env["INPUT_PATHS"] = "no%0A,such:file.md"
run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
commands, plain = as_the_runner_reads(run.stdout.decode("utf-8", "replace"))
check("a path that is not there is named whole", [c[0] for c in commands] == ["warning"] and "no%0A,such:file.md" in commands[0][2], commands)

# folders whose names find itself reads as an option, a bracket or a negation: by name, and found by a pattern
walked = {"-d": ["-d/g.md"], "(": ["(/h.md"], "!": ["!/i.md"], ")": [")/j.md"], ".": None, "docs": ["docs/e\nf.txt", "docs/in here/g.txt"]}
for rel in ("(/h.md", "!/i.md", ")/j.md"):
    os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
    with open(os.path.join(repo, rel), "wb") as handle:
        handle.write(bad)


def tree():
    return sorted(os.path.relpath(os.path.join(top, name), repo) for top, _dirs, names_ in os.walk(repo) for name in names_)


before = tree()
for given, expected in list(walked.items()) + [("[-(!)]*", ["-d/g.md", "(/h.md", "!/i.md", ")/j.md", "-a.md"])]:
    env["INPUT_PATHS"] = given
    run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
    log = (run.stdout + run.stderr).decode("utf-8", "replace")
    commands, plain = as_the_runner_reads(log)
    seen = sorted({c[1].get("file", "") for c in commands})          # one annotation a match, so a file may have several
    if expected is None:
        check("paths %s: every file, by its plain name" % given, "%d inspected," % len(before) in log and "0 not inspected, 0 failed" in log
              and not [name for name in seen if name.startswith("./")], (seen, plain[-3:]))
    else:
        check("paths %s: its files are opened and named" % given, [name for name in seen if name in expected] == sorted(expected) and run.returncode == 1, (seen, plain[-3:]))
    check("paths %s: the checkout is as it was" % given, tree() == before, sorted(set(before) - set(tree())))

shutil.rmtree(work)
sys.exit(1 if failed else 0)
