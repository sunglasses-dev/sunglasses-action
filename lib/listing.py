#!/usr/bin/env python3
"""Which files the scan opens: what `paths` names, or the default set, written as a NUL-separated list.

usage: listing.py <list> <incomplete> <notes> <words>    (INPUT_PATHS from the environment, run in the checkout)
<words> is what bash made of `paths`, NUL-separated: each word as written, the names bash expanded it to,
and one empty field. The shell expands, so that a pattern means here what it has always meant.

A file name is a stranger's text on a fork's pull request. The list is made here, so that no name is ever a
word of a command or an argument of a tool while it is made. The entry only reads the list and makes its calls.
A link is followed only when it resolves to a file or a folder inside the checkout (lib/inside.py decides).
A file is in scope when any one of its names is. The scanner goes by the name it is given, by its ending and by
the folders in it, so a file link is always listed under its own name, beside what it leads to, and a folder
that `paths` names is walked under that name, through a link too. A link that leads outside the checkout or
nowhere is named as not inspected when it could have put a file in scope (could_matter); the others are only counted.
Standard library only.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the Action's own lib, never the folder that is read
import inside  # noqa: E402
import names  # noqa: E402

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


NOWHERE = "a link that leads nowhere"
NOT_A_FILE = "a link to something that is not a file or a folder"
SPECIAL = "not a file or a folder"          # a pipe, a socket, a device: a step of the workflow can leave one


class Listing:
    def __init__(self):
        self.root = os.path.realpath(os.getcwd())
        self.found = set()          # what the scan opens
        self.refused = {}           # name -> why, named as not inspected
        self.missing, self.unmatched, self.unlisted = [], [], []
        self.followed = {}          # link name -> (resolved name, is a folder)
        self.walked = set()         # (resolved folder, under one of FOLDERS): cuts loops
        self.left_out = set()       # links not followed that could not have put a file in scope
        self.waiting = []           # (link name, resolved folder, name it is walked under)
        self.hollow = []            # named links to a folder with no file in it

    def resolved(self, path):
        return bare(os.path.relpath(os.path.realpath(path), self.root))

    def is_linked(self, path):
        return os.path.normcase(os.path.realpath(path)) != os.path.normcase(os.path.normpath(os.path.join(self.root, path)))

    def refuse(self, name, why):
        self.refused.setdefault(bare(name), why)

    def could_matter(self, path, name, wanted):
        """Whether a link that is not followed could have put a file in scope: by its own name, or, when it
        leads somewhere, because that is a folder or has a name that is in scope."""
        if wanted(name) or wanted(bare(path)):
            return True
        if not os.path.exists(path):
            return False
        return os.path.isdir(path) or agent_file(os.path.basename(os.path.realpath(path)))

    def not_followed(self, path, name, wanted, why):
        if self.could_matter(path, name, wanted):
            self.refuse(path, why)
        else:
            self.left_out.add(bare(path))

    def link(self, path, name, wanted):
        """A link met at `path`, known under `name`: listed, queued as a folder, refused, or counted."""
        if not inside.reads_inside(path, self.root):
            self.not_followed(path, name, wanted, inside.WHY)
        elif os.path.isdir(path):
            self.waiting.append((bare(path), self.resolved(path), name))
        elif os.path.isfile(path):
            if wanted(name):
                self.followed[bare(path)] = (self.resolved(path), False)
        else:
            self.not_followed(path, name, wanted, NOT_A_FILE if os.path.exists(path) else NOWHERE)

    def walk(self, top, name, wanted):
        """Every regular file under the folder `top`, whose files are known as `name`/...; links met are sorted out."""
        stack = [(top, name)]
        while stack:
            folder, known = stack.pop()
            key = (os.path.realpath(folder), bare(known + "/").startswith(FOLDERS))
            if key in self.walked:
                continue
            self.walked.add(key)
            try:
                with os.scandir(folder) as entries:
                    for entry in sorted(entries, key=lambda e: e.name):
                        under = bare(entry.name if known in ("", ".") else os.path.join(known, entry.name))
                        if entry.is_symlink():
                            self.link(entry.path, under, wanted)
                        elif entry.is_dir(follow_symlinks=False):
                            stack.append((entry.path, under))        # `.git` too: a step of the workflow can put a file there
                        elif wanted(under):
                            if entry.is_file(follow_symlinks=False):
                                self.found.add(bare(entry.path))
                            else:
                                self.refuse(entry.path, SPECIAL)
            except OSError:
                said = bare(folder).rstrip("/") or "."
                if said not in self.unlisted:          # said, not passed over: what is in it was not looked at
                    self.unlisted.append(said)

    def behind(self, top):
        """Whether the walk of the folder `top` gave anything to inspect."""
        files = [link for link, (_real, folder) in self.followed.items() if not folder]
        return any(top == "." or n.startswith(top + "/") for n in list(self.found) + files)

    def settle(self):
        """Puts every file link in scope on the list under its own name. A file can be read twice, as released."""
        self.found.update(link for link, (_real, folder) in self.followed.items() if not folder)

    def follow(self, wanted):
        """The folders behind the links, after the folders that are there as themselves."""
        while self.waiting:
            link, real, name = self.waiting.pop(0)
            self.walk(real, name, wanted)
            if self.behind(real):
                self.followed[link] = (real, True)

    def default(self):
        def wanted(name):
            return agent_file(name)

        at_root = [name for name in os.listdir(".") if name.startswith(("README", "readme"))] + list(ROOT_NAMES)
        for name in at_root:
            if os.path.islink(name):
                self.link(name, bare(name), lambda _name: True)
            elif os.path.isfile(name):
                self.found.add(bare(name))
            elif os.path.lexists(name) and not os.path.isdir(name):
                self.refuse(name, SPECIAL)
        self.walk(".", "", wanted)
        self.follow(wanted)

    def named(self, words):
        """`words` is [(a word of `paths`, the names bash expanded it to)]."""
        def wanted(_name):
            return True

        for word, expanded in words:
            pattern = bool(re.search(r"[*?\[]", word))
            # A word that matches nothing comes back from bash as the word itself.
            hits = [h for h in expanded if os.path.lexists(h)]
            for hit in hits:
                self.hit(word, pattern, hit, wanted)
            if not hits:
                (self.unmatched if pattern else self.missing).append(word)

    def hit(self, word, pattern, hit, wanted):
        if not inside.reads_inside(hit, self.root):
            # A pattern that reaches outside by how it is written is named itself, never the names it found there.
            if pattern and (os.path.isabs(hit) or ".." in hit.split("/")):
                self.refuse(word, inside.WHY)
            else:
                self.refuse(inside.the_way_out(hit, self.root), inside.WHY)
            return
        linked = self.is_linked(hit)
        if os.path.isdir(hit):
            # Walked under the name `paths` gives it, through a link too, as the released version walked it: the
            # scanner can go by the folders in a name. Another word's walk of the same folder does not stand for this one.
            before, self.walked = self.walked, set()
            self.walk(hit, bare(hit), wanted)
            self.walked = before          # this walk's own cut is thrown away: follow() goes by what was read under real names
            self.follow(wanted)
            if linked:
                top = bare(hit).rstrip("/")
                if self.behind(top):
                    self.followed[top] = (self.resolved(hit), True)
                elif top not in self.unlisted and top not in self.hollow:          # as an empty folder named by its own path: nothing against the run
                    self.hollow.append(top)
        elif os.path.isfile(hit):
            if linked:
                self.followed[bare(hit)] = (self.resolved(hit), False)
            else:
                self.found.add(bare(hit))
        elif linked or os.path.islink(hit):
            self.refuse(hit, NOT_A_FILE if os.path.exists(hit) else NOWHERE)
        else:
            self.refuse(hit, SPECIAL)


def words_of(path):
    """The entry's <words> file as [(word, the names it was expanded to)]."""
    with open(path, "rb") as handle:
        fields = iter([os.fsdecode(f) for f in handle.read().split(b"\0")[:-1]])
    return [(word, list(iter(lambda: next(fields), ""))) for word in fields]


def listed(words):
    """`words` is None for the default set."""
    listing = Listing()
    listing.default() if words is None else listing.named(words)
    listing.settle()
    return listing


def main(argv):
    if len(argv) != 4:
        sys.exit("usage: listing.py <list> <incomplete> <notes> <words>")
    listing = listed(words_of(argv[3]) if os.environ.get("INPUT_PATHS", "") else None)
    with open(argv[0], "wb") as handle:
        handle.write(b"".join(name + b"\0" for name in sorted(os.fsencode(n) for n in listing.found)))
    refused = ([(w, "not found", "not found") for w in listing.missing]
               + [(bare(f), "folder not listed", "the folder could not be listed") for f in listing.unlisted]
               + [(name, why, why) for name, why in sorted(listing.refused.items())])
    with open(argv[1], "ab") as handle:
        for word, why, said in refused:
            handle.write(("%s\t%s\n" % (names.markdown(word), why)).encode("utf-8", "replace"))
            command = "::warning::Sunglasses could not scan '%s': %s. It was NOT inspected.\n" % (names.data(word), said)
            sys.stdout.buffer.write(command.encode("utf-8", "surrogateescape"))
    with open(argv[2], "ab") as handle:
        left_out = listing.left_out - set(listing.refused)          # a link that is named is not counted here too
        if left_out:
            handle.write(("links that lead outside the checkout or nowhere and could not have put a file in scope, "
                          "left out: %d\n" % len(left_out)).encode("utf-8"))
        for link in listing.hollow:
            handle.write(("<code>%s/</code> is a link to a folder with no file of its own in it\n" % names.markdown(link)).encode("utf-8", "replace"))
            sys.stdout.buffer.write(("Sunglasses: %s/ is a link to a folder with no file of its own in it\n" % names.text(link)).encode("utf-8", "replace"))
        for word in listing.unmatched:
            sys.stdout.buffer.write(("Sunglasses: no files matched %s\n" % names.text(word)).encode("utf-8", "replace"))
            handle.write(("no files matched <code>%s</code>\n" % names.markdown(word)).encode("utf-8", "replace"))
        for link, (real, folder) in sorted(listing.followed.items()):
            tail = "/" if folder else ""
            handle.write(("<code>%s</code> is a link: inspected as <code>%s</code>\n"
                          % (names.markdown(link + tail), names.markdown(real + tail))).encode("utf-8", "replace"))
            line = "Sunglasses: %s is a link, inspected as %s\n" % (names.text(link + tail), names.text(real + tail))
            sys.stdout.buffer.write(line.encode("utf-8", "replace"))


if __name__ == "__main__":
    main(sys.argv[1:])
