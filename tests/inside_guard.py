#!/usr/bin/env python3
"""The scan opens no file outside the checkout: links and named paths that lead out are reported and stay closed.

usage: python3 -I tests/inside_guard.py   (SUNGLASSES_BIN and PYTHON_BIN as for entrypoint.sh)

"Not opened" is shown by the file: a stand-in for the scanner writes down the real path of every file it is handed.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
failed = []


def check(label, ok, seen=""):
    print("  %s %s" % ("ok  " if ok else "FAIL", label) + ("" if ok else " -- %r" % (seen,)))
    if not ok:
        failed.append(label)


work = os.path.realpath(tempfile.mkdtemp())
log_of_opened = os.path.join(work, "opened")
stand_in = os.path.join(work, "scanner")
with open(stand_in, "w") as handle:
    handle.write('#!/usr/bin/env python3\n'
                 'import os, sys\n'
                 'name = [a for a in sys.argv if a.startswith("--file=")][0][7:]\n'
                 'open(%r, "a").write(os.path.realpath(name) + "\\n")\n'
                 'os.execv(%r, [%r] + sys.argv[1:])\n'
                 % (log_of_opened, shutil.which(os.environ.get("SUNGLASSES_BIN", "sunglasses")),
                    shutil.which(os.environ.get("SUNGLASSES_BIN", "sunglasses"))))
os.chmod(stand_in, 0o755)
fine = open(os.path.join(HERE, "fixtures", "clean", "README.md"), "rb").read()


def put(path, body=fine):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(body)


def run(case, links, paths=None, files=("notes.md",)):
    """(exit, output, files opened) for a checkout with `links` {name: target} beside `files`."""
    repo = os.path.join(work, case, "repo")
    for rel in files:
        put(os.path.join(repo, rel))
    put(os.path.join(work, case, "far", "far.md"))
    for rel, target in links.items():
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path)
    open(log_of_opened, "w").close()
    env = dict(os.environ, SUNGLASSES_BIN=stand_in, GITHUB_STEP_SUMMARY=os.path.join(work, case, "summary.md"))
    env.pop("INPUT_PATHS", None)
    if paths:
        env["INPUT_PATHS"] = paths
    done = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
    with open(log_of_opened) as handle:
        opened = handle.read().splitlines()
    return done.returncode, done.stdout.decode("utf-8", "replace"), opened, repo, os.path.join(work, case)


def outside(opened, repo):
    return [p for p in opened if not p.startswith(repo + os.sep)]


SAID = "a link or path that leads outside the checkout"
CASES = [
    ("root CLAUDE.md", {"CLAUDE.md": "../far/far.md"}, None),
    ("root README.md", {"README.md": "../far/far.md"}, None),
    ("a root name at the process environment", {"AGENTS.md": "/proc/self/environ"}, None),
    ("a relative way to the process environment", {"GEMINI.md": "../" * 24 + "proc/self/environ"}, None),
    ("a file pattern over a link", {"docs/a.md": "../../far/far.md"}, "docs/*.md"),
    ("another pattern over a link", {"a.md": "../far/far.md"}, "a*"),
    ("the link named", {"docs/a.md": "../../far/far.md"}, "docs/a.md"),
    ("a root link a pattern matches", {"x.md": "../far/far.md"}, "*.md"),
    ("a root mcp.json link named", {"mcp.json": "../far/far.md"}, "mcp.json"),
    ("a pattern through a folder link", {"sub": "../far"}, "sub/*.md"),
    ("a path outside named by paths", {}, "../far/far.md notes.md"),
    ("a link into .git", {"CLAUDE.md": ".git/config.txt"}, None),
]
for number, (label, links, paths) in enumerate(CASES):
    files = ("notes.md", ".git/config.txt") if ".git" in label else ("notes.md",)
    code, out, opened, repo, base = run("c%d" % number, links, paths, files)
    bad = [p for p in opened if not p.startswith(repo + os.sep) or os.sep + ".git" + os.sep in p]
    check("%s: nothing outside is opened" % label, not bad, bad)
    check("%s: it is said, and the run is not a pass" % label, SAID in out and code == 1 and " 1 not inspected" in out, (code, out[-500:]))

code, out, opened, repo, _ = run("folder", {"sub": "../far"}, "sub/*.md")
check("a folder link is named, not what stands behind it", "'sub'" in out and "far.md" not in out, out[-500:])

# the grade step: the folder it is given must resolve inside the checkout before the scanner is started
def grade(case, links, grade_path, files=("notes.md",)):
    _, _, _, repo, base = run(case, links, None, files)
    put(os.path.join(base, "far", "d", "CLAUDE.md"))
    put(os.path.join(repo, "store", "d", "CLAUDE.md"))
    started = os.path.join(base, "started")
    probe = os.path.join(base, "probe")
    with open(probe, "w") as handle:
        handle.write('#!/bin/sh\ncase "$*" in *--help*) exit 0 ;; esac\necho "$2" >> "%s"\necho "Grade: A"\n' % started)
    os.chmod(probe, 0o755)
    env = dict(os.environ, SUNGLASSES_BIN=probe, GITHUB_STEP_SUMMARY=os.path.join(base, "grade.md"), INPUT_GRADE_PATH=grade_path, INPUT_FAIL_BELOW="", INPUT_GRADE_EXCLUDE="")
    done = subprocess.run(["bash", os.path.join(ROOT, "grade.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
    return done.returncode, done.stdout.decode("utf-8", "replace"), os.path.exists(started)


OUT_LINE = "' leads outside the checkout. The grade did not run."
for number, (label, links, given) in enumerate((
        ("through a linked folder", {"docs/more": "../../far"}, "docs/more/d"),
        ("a linked folder with a dot after it", {"docs/more": "../../far/d"}, "docs/more/."),
        ("a link then dot-dot", {"agent": "../far/d"}, "agent/../d"),
        ("a folder link", {"agent": "../far/d"}, "agent"),
        ("a folder link with a slash", {"agent": "../far/d"}, "agent/"),
        ("a file link as the folder", {"CLAUDE.md": "../far/d/CLAUDE.md"}, "CLAUDE.md"),
        ("a path written to lead outside", {}, "../far/d"),
        ("a path with a line break in it", {}, "../far/d\n::warning::x"))):
    code, out, started = grade("g%d" % number, links, given)
    check("grade, %s: the scanner is not started, one error line" % label, code == 2 and not started and len(out.splitlines()) == 1 and out.startswith("::error::grade-path '") and OUT_LINE in out, (code, started, out[-300:]))
for number, (label, links, given) in enumerate((("the default", {}, "."), ("a link that stays inside", {"docs/more": "../store"}, "docs/more/d"))):
    code, out, started = grade("ok%d" % number, links, given)
    check("grade, %s: read as before" % label, code == 0 and started and OUT_LINE not in out, (code, started, out[-300:]))

code, out, opened, repo, _ = run("asnamed", {}, "../far/far.md notes.md")
check("a path written to lead outside is said as written", "'../far/far.md'" in out, out[-500:])

code, out, opened, repo, _ = run("inside", {"AGENTS.md": "docs/real.md"}, None, ("docs/real.md",))
check("a link that stays inside is read as before", code == 0 and SAID not in out and "inspected, nothing found: AGENTS.md" in out and not outside(opened, repo), (code, out[-400:]))

code, out, opened, repo, _ = run("broken", {"CLAUDE.md": "gone.md"}, None)
check("a broken link with its target inside is reported as before", code == 1 and SAID not in out and "could not scan CLAUDE.md" in out, (code, out[-400:]))

shutil.rmtree(work)
sys.exit(1 if failed else 0)
