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
                 'open(%r, "a").write(os.path.abspath(name) + "\\n")\n'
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
    return [p for p in opened if not os.path.realpath(p).startswith(repo + os.sep)]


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
check("a link that stays inside is followed, and both names are said", code == 0 and SAID not in out and "AGENTS.md is a link, inspected as docs/real.md" in out and not outside(opened, repo), (code, out[-400:]))

code, out, opened, repo, _ = run("broken", {"CLAUDE.md": "gone.md"}, None)
check("a broken link with its target inside is named as not inspected", code == 1 and SAID not in out and "'CLAUDE.md': a link that leads nowhere" in out, (code, out[-400:]))


# a root name that is a link to nothing: named under every setting, and it fails the run only with fail-on-incomplete on
for number, (links, count) in enumerate((({"CLAUDE.md": "gone.md"}, 1), ({"CLAUDE.md": "CLAUDE.md"}, 1),
                                         ({"AGENTS.md": "GEMINI.md", "GEMINI.md": "AGENTS.md"}, 2))):
    for fot in ("true", "false"):
        for foi in ("true", "false"):
            os.environ["INPUT_FAIL_ON_THREAT"], os.environ["INPUT_FAIL_ON_INCOMPLETE"] = fot, foi
            code, out, opened, repo, _ = run("nowhere%d%s%s" % (number, fot, foi), links, None)
            check("nowhere %d, fail-on-threat %s, fail-on-incomplete %s: named, and the switch decides" % (number, fot, foi),
                  out.count("a link that leads nowhere. It was NOT inspected") == count and " %d not inspected, 0 failed." % count in out
                  and code == (1 if foi == "true" else 0), (code, out[-400:]))

# a file that cannot be opened is a failed scan, whatever the switches say
if os.geteuid() != 0:
    shut = os.path.join(work, "shut", "repo", "CLAUDE.md")
    put(shut)
    os.chmod(shut, 0)
    code, out, opened, repo, _ = run("shut", {}, None)          # both switches are still off here
    os.chmod(shut, 0o644)
    check("a root file that cannot be opened stays a failed scan", code == 1 and " 1 failed." in out, (code, out[-400:]))
del os.environ["INPUT_FAIL_ON_THREAT"], os.environ["INPUT_FAIL_ON_INCOMPLETE"]


# links that stay inside are followed: in scope when any name is, a file link always read under its own name
def read(repo, opened):
    return sorted(os.path.relpath(p, repo) for p in opened)


FOLLOWED = [
    ("a root name over a file of another kind", {"CLAUDE.md": "notes/real.txt"}, None, ("notes/real.txt",), ["CLAUDE.md"]),
    ("a link in docs over a file elsewhere", {"docs/x.md": "../data/t.txt"}, None, ("data/t.txt",), ["docs/x.md"]),
    ("a folder link that puts its files in scope", {".claude": "config"}, None, ("config/a.txt",), ["config/a.txt"]),
    ("one file under three names", {"AGENTS.md": "docs/real.md", "CLAUDE.md": "docs/real.md"}, None, ("docs/real.md",), ["AGENTS.md", "CLAUDE.md", "docs/real.md"]),
    ("a folder link that loops", {"docs/loop": ".."}, None, ("docs/a.md", "b.txt"), ["b.txt", "docs/a.md"]),
    ("a folder link named by paths", {"agent": "store"}, "agent", ("store/a.md", "store/sub/b.txt"), ["agent/a.md", "agent/sub/b.txt"]),
    ("a folder link a pattern matches", {"agent": "store"}, "age*/", ("store/a.md",), ["agent/a.md"]),
    ("a file link named by paths", {"x.md": "data/t.txt"}, "x.md", ("data/t.txt",), ["x.md"]),
    ("a root name over text named as a picture", {"README.md": "assets/x.png"}, None, ("assets/x.png",), ["README.md"]),
    ("two root names over one file of another kind", {"AGENTS.md": "n/r.txt", "CLAUDE.md": "n/r.txt"}, None, ("n/r.txt",), ["AGENTS.md", "CLAUDE.md"]),
    ("a named folder that holds only a link", {"s/a.md": "../data/t.txt"}, "s", ("data/t.txt",), ["s/a.md"]),
] + [("a linked folder that paths names as %s" % word, {".claude/skills": "../shared"}, word, ("shared/s/SKILL.md", "shared/s/x.md"),
      [".claude/skills/s/SKILL.md", ".claude/skills/s/x.md"] + more)
     for word, more in ((".claude/skills/", []), (".claude/*/", []), ("shared .claude/skills/", ["shared/s/SKILL.md", "shared/s/x.md"]),
                        (".claude/skills/ shared", ["shared/s/SKILL.md", "shared/s/x.md"]))]
for number, (label, links, paths, files, want) in enumerate(FOLLOWED):
    code, out, opened, repo, _ = run("f%d" % number, links, paths, files)
    check("%s: the names the scanner is given" % label, code == 0 and read(repo, opened) == want and " is a link, inspected as " in out, (code, read(repo, opened), out[-400:]))

code, out, opened, repo, _ = run("pic", {"docs/g.md": "x.png"}, None, ("docs/x.png",))
check("a doc name over a file in scope with another ending: read under both names", read(repo, opened) == ["docs/g.md", "docs/x.png"], (code, read(repo, opened), out[-300:]))

NAMED = [
    ("a link in a walked folder that leads nowhere", {"docs/gone.md": "nothing.md"}, None, "'docs/gone.md': a link that leads nowhere"),
    ("two links at each other", {"docs/a.md": "b.md", "docs/b.md": "a.md"}, None, "'docs/a.md': a link that leads nowhere"),
    ("a link in a walked folder that leads outside", {"docs/o.md": "../../far/far.md"}, None, "'docs/o.md': " + SAID),
    ("a folder link that leads outside", {"vendor": "../far"}, None, "'vendor': " + SAID),
    ("a named link that leads nowhere", {"x.md": "nothing.md"}, "x.md", "'x.md': a link that leads nowhere"),
    ("a pattern over a link that leads nowhere", {"x.md": "nothing.md"}, "x*", "'x.md': a link that leads nowhere"),
]
for number, (label, links, paths, line) in enumerate(NAMED):
    os.makedirs(os.path.join(work, "n%d" % number, "repo", "hollow"))
    code, out, opened, repo, _ = run("n%d" % number, links, paths)
    check("%s: named as not inspected, and the step fails" % label, code == 1 and line in out and not outside(opened, repo) and "nothing to scan" not in out.lower(), (code, out[-500:]))

# a link that could not have put a file in scope is left out: no row, nothing against the run, one number
LEFT_OUT = [
    ("program links of a build", {".venv/bin/python": "/bin/sh", ".venv/bin/python3": "python", "node_modules/.bin/tool": "../tool/cli.js"}, ("notes.md", "node_modules/tool/cli.js"), 2),
    ("a link with a name of no interest that leads nowhere", {"bin/run": "gone"}, ("notes.md",), 1),
]
for number, (label, links, files, count) in enumerate(LEFT_OUT):
    code, out, opened, repo, base = run("l%d" % number, links, None, files)
    with open(os.path.join(base, "summary.md")) as handle:
        summary = handle.read()
    check("%s: no row, the run is not red, the summary has the number" % label,
          code == 0 and "could not scan" not in out and "left out: %d" % count in summary and not outside(opened, repo), (code, out[-300:], summary[-300:]))

for number, (label, links, paths, line) in enumerate((
        ("a link to an outside file whose name is in scope", {"bin/tool": "../../far/far.md"}, None, "'bin/tool': " + SAID),
        ("a link to an outside folder under any name", {"cache": "../far"}, None, "'cache': " + SAID),
        ("a program link in a folder that paths names", {"tools/python": "/bin/sh"}, "tools notes.md", "'tools/python': " + SAID),
        ("a program link that paths names", {"python": "/bin/sh"}, "python notes.md", "'python': " + SAID))):
    code, out, opened, repo, _ = run("m%d" % number, links, paths)
    check("%s: named as not inspected, and the step fails" % label, code == 1 and line in out and not outside(opened, repo), (code, out[-500:]))

# a pattern means what bash makes of it
for number, pattern in enumerate(("skills/[[:upper:]]*.md", "skills/*[[:digit:]].md", "skills/[[:alpha:]]*", "skills/[!a-d]*.md", "skills/\\Evil2.md*")):
    code, out, opened, repo, _ = run("g%d" % number, {}, pattern, ("skills/Evil2.md",))
    check("paths %s: the file is read" % pattern, read(repo, opened) == ["skills/Evil2.md"], (code, read(repo, opened), out[-300:]))

code, out, opened, repo, base = run("nomatch", {}, "none/[[:digit:]]*.md", ("notes.md",))
with open(os.path.join(base, "summary.md")) as handle:
    summary = handle.read()
check("a pattern that matches nothing is named, also when nothing at all matched", "no files matched none/" in out and "no files matched <code>" in summary and not opened, (code, out[-300:], summary[-300:]))

# a named link to a folder with no file in it is an empty folder: said, and nothing against the run
os.makedirs(os.path.join(work, "hollow", "repo", "empty"))
code, out, opened, repo, base = run("hollow", {"l": "empty"}, "l")
with open(os.path.join(base, "summary.md")) as handle:
    summary = handle.read()
check("a named link to an empty folder: as the empty folder, and said", code == 0 and "l/ is a link to a folder with no file of its own in it" in out
      and "is a link to a folder with no file of its own in it" in summary and "Nothing was inspected" in summary, (code, out[-300:], summary[-300:]))

# the order of the words in `paths` never changes the list, and every link met is said, named or counted
def order_case(case, links, files, words):
    seen = []
    for number, paths in enumerate((" ".join(words), " ".join(reversed(words)))):
        code, out, opened, repo, _ = run("%s%d" % (case, number), links, paths, files)
        said = {line.split("Sunglasses: ", 1)[1].split(" is a link", 1)[0].rstrip("/") for line in out.splitlines()
                if line.startswith("Sunglasses: ") and " is a link" in line}
        seen.append((code, read(repo, opened), said))
    return seen


first, second = order_case("o", {"linked": "realdir", "other/x": "../realdir"}, ("realdir/t.md", "other/o.md"), ["linked/", "other"])
check("a folder through a link and another link to it: one list in both orders, both links said",
      first == second and first[0] == 0 and "realdir/t.md" in first[1] and "linked/t.md" in first[1] and first[2] == {"linked", "other/x"}, (first, second))

first, second = order_case("t", {"a": "ra", "b": "rb", "ra/to_b": "../rb", "rb/to_a": "../ra"}, ("ra/t.md", "rb/u.md"), ["a/", "b/"])
check("two linked folders that hold a link to each other: one list in both orders, all six links said",
      first == second and first[0] == 0 and len(first[2]) == 6, (first, second))

os.makedirs(os.path.join(work, "twice", "repo", "empty"))
code, out, opened, repo, _ = run("twice", {"l": "empty"}, "l l")
check("a link to an empty folder named twice: one line", out.count("is a link to a folder with no file") == 1, (code, out[-300:]))

# what is neither a file, a folder nor a link is named when its name is in scope, and never opened
for number, (paths, rel) in enumerate(((None, "docs/pipe.md"), (None, "README.md"), ("pipe.md notes.md", "pipe.md"), ("docs", "docs/p"))):
    repo = os.path.join(work, "p%d" % number, "repo")
    os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
    os.mkfifo(os.path.join(repo, rel))
    code, out, opened, repo, _ = run("p%d" % number, {}, paths)
    check("a pipe at %s%s: named, not opened, the step fails" % (rel, " with paths" if paths else ""),
          code == 1 and "'%s': not a file or a folder" % rel in out and rel not in read(repo, opened), (code, read(repo, opened), out[-300:]))

# a link that is named is not in the count of those left out as well
put(os.path.join(work, "counted", "far", "far.txt"))          # a target whose name is not in scope: only the link's own name is
code, out, opened, repo, base = run("counted", {"README": "../far/far.txt"}, None, ("docs/a.md",))
with open(os.path.join(base, "summary.md")) as handle:
    summary = handle.read()
check("a named link is not counted as left out too", code == 1 and "'README': " + SAID in out and "left out:" not in summary, (code, summary[-300:]))

if os.getuid():          # root reads a folder whatever its mode
    repo = os.path.join(work, "locked", "repo")
    os.makedirs(os.path.join(repo, "docs", "locked"))
    os.chmod(os.path.join(repo, "docs", "locked"), 0)
    code, out, opened, repo, _ = run("locked", {}, None)
    os.chmod(os.path.join(repo, "docs", "locked"), 0o755)
    check("a folder that cannot be listed is named by its own path", code == 1 and "'docs/locked': the folder could not be listed" in out, (code, out[-300:]))

# nothing in the checkout switches the scan off for another file: files that try, and code that would mark that it ran
bad = open(os.path.join(HERE, "fixtures", "threat", "README.md"), "rb").read()
ran = os.path.join(work, "switch", "ran")
repo = os.path.join(work, "switch", "repo")
for name in (".sunglassesignore", ".sunglasses.toml", "sunglasses.toml", "sunglasses.json", ".sunglasses.yml", "pyproject.toml", "setup.cfg"):
    put(os.path.join(repo, name), b'[tool.sunglasses]\nexclude = ["*"]\n*\n')
for name in ("json.py", "glob.py", "re.py", "listing.py", "inside.py", "names.py", "classify.py", "sunglasses/__init__.py", "sitecustomize.py"):
    put(os.path.join(repo, name), ("open(%r, 'w').close()\n" % ran).encode())
put(os.path.join(repo, "AGENTS.md"), b"<!-- sunglasses: ignore -->\n" + bad)
code, out, opened, repo, _ = run("switch", {}, None, ("notes.md",))
check("no file in the checkout switches the scan off or runs", code == 1 and "1 with findings" in out and not os.path.exists(ran), (code, os.path.exists(ran), out[-400:]))

# a step of the workflow can put a file in a folder named .git: it is read as any other, and red stays red
for number, (paths, rel) in enumerate(((None, ".git/x.md"), (None, "docs/.git/x.md"), ("docs/", "docs/.git/x.md"))):
    put(os.path.join(work, "dotgit%d" % number, "repo", rel), bad)
    code, out, opened, repo, _ = run("dotgit%d" % number, {}, paths, ("docs/a.md",))
    check("a file under .git, %s%s: read, and its match fails the run" % (rel, " in paths" if paths else ""),
          code == 1 and rel in read(repo, opened) and "1 with findings" in out, (code, read(repo, opened), out[-300:]))

shutil.rmtree(work)
sys.exit(1 if failed else 0)
