#!/usr/bin/env python3
"""The scan reads inside the checkout and nowhere else. Run once over the finished list, before anything is opened.

usage: inside.py <list> <incomplete>    (the list NUL-separated, run in the checkout)
       inside.py check <path>            exit 0 when the one path resolves inside, 3 when it does not

A name stays when the path it resolves to is the checkout or below it. A link that lands under .git counts as
outside, and so does a way through /proc or /dev, where the same words mean another file to another process.
What leaves the list is reported as not inspected. Names on the list are not changed. Standard library only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the Action's own lib, never the folder that is read
import names  # noqa: E402

WHY = "a link or path that leads outside the checkout"


def within(path, root):
    """True when `path` is `root` or below it, compared part by part."""
    try:
        return os.path.commonpath([root, path]) == root
    except ValueError:
        return False


def through_a_process_folder(path):
    """True when the way to the absolute `path` goes through /proc or /dev."""
    todo, done, links = path.split("/"), "/", 0
    while todo:
        part = todo.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            done = os.path.dirname(done)
            continue
        if done == "/" and part in ("proc", "dev"):
            return True
        step = os.path.join(done, part)
        if os.path.islink(step):
            links += 1
            if links > 40:                      # a loop: it leads to no file
                return False
            target = os.readlink(step)
            if target.startswith("/"):
                done = "/"
            todo = target.split("/") + todo
            continue
        done = step
    return False


def reads_inside(name, root):
    full = os.path.join(root, name)
    real = os.path.realpath(full)
    if not within(real, root):
        return False
    if os.name == "posix" and through_a_process_folder(full):
        return False
    linked = os.path.normcase(real) != os.path.normcase(os.path.normpath(full))
    return not (linked and ".git" in os.path.relpath(real, root).lower().split(os.sep))


def the_way_out(name, root):
    """The shortest start of `name` that is already outside: the link is named, not what stands behind it."""
    parts = name.split("/")
    if os.path.isabs(name) or ".." in parts:          # written that way in `paths`: said as written
        return name
    for i in range(1, len(parts)):
        start = "/".join(parts[:i])
        if not reads_inside(start, root):
            return start
    return name


def main(argv):
    root = os.path.realpath(os.getcwd())
    if len(argv) == 2 and argv[0] == "check":
        sys.exit(0 if reads_inside(argv[1], root) else 3)
    if len(argv) != 2:
        sys.exit("usage: inside.py <list> <incomplete> | inside.py check <path>")
    with open(argv[0], "rb") as handle:
        found = [os.fsdecode(n) for n in handle.read().split(b"\0") if n]
    kept, out = [], []
    for name in found:
        if reads_inside(name, root):
            kept.append(name)
        elif the_way_out(name, root) not in out:
            out.append(the_way_out(name, root))
    with open(argv[0], "wb") as handle:
        handle.write(b"".join(os.fsencode(n) + b"\0" for n in kept))
    with open(argv[1], "ab") as handle:
        for name in out:
            handle.write(("%s\t%s\n" % (names.markdown(name), WHY)).encode("utf-8", "replace"))
            command = "::warning::Sunglasses could not scan '%s': %s. It was NOT inspected.\n" % (names.data(name), WHY)
            sys.stdout.buffer.write(command.encode("utf-8", "surrogateescape"))


if __name__ == "__main__":
    main(sys.argv[1:])
