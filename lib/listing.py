#!/usr/bin/env python3
"""Which files the scan opens: what `paths` names, or the default set, written as a NUL-separated list.

usage: listing.py <list> <incomplete> <notes>    (INPUT_PATHS from the environment, run in the checkout)

A file name is a stranger's text on a fork's pull request. The list is made here, so that no name is ever a
word of a shell or an argument of a tool while it is made. The entry only reads the list and makes its calls.
Standard library only.
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the Action's own lib, never the folder that is read
import names  # noqa: E402

ROOT_PATTERNS = ("README*", "readme*")
ROOT_NAMES = ("AGENTS.md", "AGENT.md", "CLAUDE.md", "GEMINI.md")
FOLDERS = ("docs/", "prompts/", ".prompts/", ".cursor/", ".windsurf/", ".claude/")


def slashed(path):
    return path if os.sep == "/" else path.replace(os.sep, "/")


def bare(path):
    """The name as the list holds it: with "/" between folders and without a leading "./"."""
    path = slashed(path)
    return path[2:] if path.startswith("./") else path


def agent_file(name):
    last = name.rsplit("/", 1)[-1]
    return last.endswith(".md") or name.startswith(FOLDERS) or last == "mcp.json" or last.endswith(".mcp.json")


def regular_files(top, unlisted):
    """Every regular file under the folder `top`. No link is followed or listed, `top` itself included."""
    if os.path.islink(top):
        return
    stack = [top]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        yield entry.path
        except OSError:
            unlisted.append(folder)          # said, not passed over: what is in it was not looked at


def listed(paths):
    """(names, paths that are not there, patterns that matched nothing, folders that could not be listed)."""
    found, missing, unmatched, unlisted = set(), [], [], []
    if not paths:
        at_root = [hit for pattern in ROOT_PATTERNS for hit in glob.glob(pattern)] + list(ROOT_NAMES)
        for name in at_root:
            # A link that leads nowhere stays on the list, so that the scan reports it as not inspected.
            if os.path.lexists(name) and not os.path.isdir(name):
                found.add(bare(name))
        found.update(bare(p) for p in regular_files(".", unlisted) if agent_file(bare(p)))
        return found, missing, unmatched, unlisted
    for word in re.split(r"[ \t\n]+", paths):
        if not word:
            continue
        # A word that matches nothing as a pattern is read as the name itself.
        hits = [h for h in glob.glob(word.replace("[^", "[!")) or [word] if os.path.exists(h)]
        for hit in hits:
            if os.path.isdir(hit):
                found.update(bare(p) for p in regular_files(hit, unlisted))
            elif os.path.isfile(hit):
                found.add(bare(hit))
        if not hits:
            (unmatched if re.search(r"[*?\[]", word) else missing).append(word)
    return found, missing, unmatched, unlisted


def main(argv):
    if len(argv) != 3:
        sys.exit("usage: listing.py <list> <incomplete> <notes>")
    found, missing, unmatched, unlisted = listed(os.environ.get("INPUT_PATHS", ""))
    with open(argv[0], "wb") as handle:
        handle.write(b"".join(name + b"\0" for name in sorted(os.fsencode(n) for n in found)))
    with open(argv[1], "ab") as handle:
        for word, why, said in ([(w, "not found", "not found") for w in missing]
                                + [(slashed(f), "folder not listed", "the folder could not be listed") for f in unlisted]):
            handle.write(("%s\t%s\n" % (names.markdown(word), why)).encode("utf-8", "replace"))
            command = "::warning::Sunglasses could not scan '%s': %s. It was NOT inspected.\n" % (names.data(word), said)
            sys.stdout.buffer.write(command.encode("utf-8", "surrogateescape"))
    with open(argv[2], "ab") as handle:
        for word in unmatched:
            handle.write(("no files matched <code>%s</code>\n" % names.markdown(word)).encode("utf-8", "replace"))


if __name__ == "__main__":
    main(sys.argv[1:])
