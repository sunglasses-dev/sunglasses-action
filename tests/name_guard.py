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
    check("data form: %s comes back whole" % label, unescape(names.data(name), DATA) == name, names.data(name))
    check("log and summary forms: %s makes no second line" % label,
          not re.search(r"[\r\n]", names.text(name) + names.markdown(name)), names.text(name))
check("a percent that reads like an escape stays itself", unescape(names.prop("a%2Cb%0A.md"), PROPERTY) == "a%2Cb%0A.md")
check("log form: no '##[' is left", "##[" not in names.text("x##[add-mask]y ####[[z.md"), names.text("x##[add-mask]y ####[[z.md"))
check("summary form: no tag, link or code span", not re.search(r"[<>`\[\]]", names.markdown("<b>`x`[y](z).md")), names.markdown("<b>`x`[y](z).md"))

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
check("only the entry's own commands are read", [c[0] for c in commands] == ["error"] * len(threats), commands)
check("each annotation points at the file it speaks of", sorted(c[1].get("file", "") for c in commands) == threats, commands)
check("each message holds the whole name", all(c[1].get("file", "\0") in c[2] for c in commands), commands)
check("no line holds '##['", not [line for line in plain if "##[" in line], plain)
page = open(summary, encoding="utf-8").read()
check("the summary holds no tag from a name", "<img" not in page, page)
check("the summary lists every file with a finding", page.count("a rule matched, a line to read</summary>") == len(threats), page)

# the same names through a list of patterns: what a pattern finds is one name each
spaced = {"two words.md": bad, "a *.md": bad, "docs/in here/g.txt": bad}
for rel, body in spaced.items():
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(body)
env["INPUT_PATHS"] = "*.md docs/*\n<img*/*"
run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
log = (run.stdout + run.stderr).decode("utf-8", "replace")
commands, plain = as_the_runner_reads(log)
every = sorted(threats + list(spaced))
check("patterns: the job fails", run.returncode == 1, run.returncode)
check("patterns: every file is inspected",
      "%d inspected, %d with findings, 0 not inspected, 0 failed" % (len(FILES) + len(spaced), len(every)) in log, plain[-6:])
check("patterns: each annotation points at the file it speaks of", sorted(c[1].get("file", "") for c in commands) == every, commands)

# an explicit path that is not there is named, and speaks to no one
env["INPUT_PATHS"] = "no%0A,such:file.md"
run = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
commands, plain = as_the_runner_reads(run.stdout.decode("utf-8", "replace"))
check("a path that is not there is named whole", [c[0] for c in commands] == ["warning"] and "no%0A,such:file.md" in commands[0][2], commands)

shutil.rmtree(work)
sys.exit(1 if failed else 0)
