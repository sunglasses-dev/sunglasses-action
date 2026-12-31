#!/usr/bin/env python3
"""The report is written as the Action's own file, whatever already stands under its name.

usage: python3 -I tests/report_guard.py   (SUNGLASSES_BIN and PYTHON_BIN as for entrypoint.sh)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAME = "sunglasses.sarif"
failed = []


def check(label, ok, seen=""):
    print("  %s %s" % ("ok  " if ok else "FAIL", label) + ("" if ok else " -- %r" % (seen,)))
    if not ok:
        failed.append(label)


def put(path, body=b"untouched\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(body)


def everything(top):
    """{path: bytes or link target} of all that stands under `top`."""
    seen = {}
    for folder, dirs, files in os.walk(top):
        for name in dirs + files:
            path = os.path.join(folder, name)
            if os.path.islink(path):
                seen[path] = os.readlink(path)
            elif os.path.isfile(path):
                with open(path, "rb") as handle:
                    seen[path] = handle.read()
    return seen


def ours(path):
    if os.path.islink(path) or not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["runs"][0]["tool"]["driver"]["name"].lower().startswith("sunglasses")


def run(case, stands, empty=False):
    base = os.path.join(work, case)
    repo, far = os.path.join(base, "repo"), os.path.join(base, "far")
    put(os.path.join(far, "kept.txt"))
    os.makedirs(os.path.join(far, "folder"))
    os.makedirs(repo)
    if not empty:
        put(os.path.join(repo, "notes.md"), open(os.path.join(HERE, "fixtures", "clean", "README.md"), "rb").read())
    put(os.path.join(repo, "inside.txt"))
    stands(os.path.join(repo, NAME))
    outputs = os.path.join(base, "outputs")
    env = dict(os.environ, GITHUB_STEP_SUMMARY=os.path.join(base, "summary.md"), GITHUB_OUTPUT=outputs)
    env.pop("INPUT_PATHS", None)
    if empty:
        env["INPUT_PATHS"] = "*.nothing"
    before = everything(far)
    done = subprocess.run(["bash", os.path.join(ROOT, "entrypoint.sh")], cwd=repo, env=env, capture_output=True, timeout=600)
    written = open(outputs).read() if os.path.exists(outputs) else ""
    check("%s: no byte outside the checkout changes" % case, everything(far) == before, sorted(everything(far)))
    return repo, done.stdout.decode("utf-8", "replace"), "report=written" in written


work = os.path.realpath(tempfile.mkdtemp())
for case, stands in (("a link to an outside file", lambda p: os.symlink("../far/kept.txt", p)),
                     ("a link to an outside folder", lambda p: os.symlink("../far/folder", p)),
                     ("a link to an inside file", lambda p: os.symlink("inside.txt", p)),
                     ("a link that leads nowhere", lambda p: os.symlink("../far/new.txt", p)),
                     ("a file of that name", lambda p: put(p, b'{"runs": []}'))):
    repo, out, written = run(case, stands)
    check("%s: the report is our own new file" % case, ours(os.path.join(repo, NAME)) and written, out[-400:])
    with open(os.path.join(repo, "inside.txt"), "rb") as handle:
        check("%s: the file inside is as it was" % case, handle.read() == b"untouched\n")

repo, out, written = run("a folder of that name", lambda p: put(os.path.join(p, "other.sarif")))
check("a folder of that name: a plain line, nothing written into it, no upload",
      not written and "did not write its report" in out and os.listdir(os.path.join(repo, NAME)) == ["other.sarif"], (written, out[-400:]))
check("a folder of that name: no left-over file", not [n for n in os.listdir(repo) if n.startswith(".sunglasses-")], os.listdir(repo))

repo, out, written = run("nothing to scan", lambda p: put(p, b'{"runs": []}'), empty=True)
check("nothing to scan: a file the repository holds under the name is not sent as ours", not written, out[-300:])

with open(os.path.join(ROOT, "action.yml"), encoding="utf-8") as handle:
    action = handle.read()
upload = action[action.index("- name: Upload SARIF"):]
check("the upload step waits for the report this run wrote", "steps.scan.outputs.report == 'written'" in upload and "id: scan" in action, upload[:300])

shutil.rmtree(work)
sys.exit(1 if failed else 0)
