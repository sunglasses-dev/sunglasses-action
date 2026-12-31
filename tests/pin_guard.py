#!/usr/bin/env python3
"""The Action's default scanner version is one named release, and everything that names it agrees.
Fails (exit 1) when: action.yml `version` default is empty or not a single ==X.Y.Z; the README table row
names another version; the acceptance workflow's pinned matrix leg is another version.
Run from the repo root: python3 -I tests/pin_guard.py
"""
import re, sys, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
act = (root / "action.yml").read_text()
m = re.search(r"\n  version:\n(?:    .*\n)*?    default: '([^']*)'", act)
problems = []
if not m:
    problems.append("action.yml: no `version` input with a default")
    pin = None
else:
    pin = m.group(1)
    if not re.fullmatch(r"==\d+\.\d+\.\d+", pin):
        problems.append(f"action.yml: version default {pin!r} is not one release (==X.Y.Z)")
if pin:
    readme = (root / "README.md").read_text()
    row = [l for l in readme.splitlines() if l.startswith("| `version` |")]
    if len(row) != 1 or f"`{pin}`" not in row[0]:
        problems.append(f"README.md: the `version` row does not name the default {pin}")
    wf = (root / ".github/workflows/acceptance.yml").read_text()
    leg = re.search(r"scanner: \['(sunglasses[^']*)',", wf)
    if not leg or leg.group(1) != "sunglasses" + pin:
        problems.append(f"acceptance.yml: pinned matrix leg {leg.group(1) if leg else None!r} is not sunglasses{pin}")
if pin:          # a changelog entry that says the version stays must say the one action.yml has
    top = (root / "CHANGELOG.md").read_text(encoding="utf-8").split("\n## ")[1]
    stays = re.search(r"The scanner version stays `([^`]*)`", top)
    if stays and stays.group(1) != pin:
        problems.append(f"CHANGELOG.md: the newest entry says the version stays {stays.group(1)}, the default is {pin}")
if problems:
    print("PIN GUARD FAILED"); [print(" -", p) for p in problems]; sys.exit(1)
print(f"pin guard ok: default {pin}, README and acceptance leg agree")
