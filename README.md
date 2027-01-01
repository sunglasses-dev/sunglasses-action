# 😎 Sunglasses — Agent File Scan (GitHub Action)

Scan your repository's **agent-readable files** — READMEs, docs, prompts, MCP configs, `.cursor` / `.windsurf` / `.claude` rules — for **prompt injection** and **tool poisoning** on every pull request, *before* an AI agent (Claude Code, Cursor, Copilot, etc.) ever reads them.

Powered by [Sunglasses](https://sunglasses.dev), the open-source, 100% local trust boundary for AI agents.

> Your agent trusts what it reads. A poisoned README or MCP description can quietly hand it instructions you never wrote. This Action shows every file that matches one of its rules, and can fail the check on it.

## Quick start

Create `.github/workflows/sunglasses.yml`:

```yaml
name: Sunglasses — agent file scan
on: [pull_request]

permissions:
  contents: read
  security-events: write   # lets findings appear in the PR's "Code scanning" tab

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: sunglasses-dev/sunglasses-action@v1
        with:
          fail-on-threat: false       # start by reading;
          fail-on-incomplete: false   # take both lines out when your list is quiet
```

That's it. On every PR, Sunglasses scans the sensible default set of agent-readable files and shows each file that matches one of its rules. A match is a line to read, not a verdict on your project, and honest projects have matches too. Every file with a match and every file that was not read is still listed. Start by reading, then turn both on when your list is quiet: without these two lines, which is the Action's default, a match or a file that could not be read **fails the check**.

**With the default settings, expect a red check on the first run.** We ran the Action (v1.3.9, scanner 0.6.44, default settings, December 31, 2026) on 60 complete public projects, picked by a hash of the project name among the complete projects in our test set where the Action opens 1 to 300 files. The check was red on 54 of the 60: a rule matched in 52, and in 18 a file could not be inspected. That is why the example above sets both lines: with only fail-on-threat false, 18 of the 60 would still have been red, because a file could not be inspected.

[![Sunglasses scanned](https://img.shields.io/badge/Sunglasses-scanned-00E08A?style=flat-square&labelColor=0B0B0A)](https://sunglasses.dev)

## What it scans (defaults)

`README*`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, every `*.md`, and `docs/`, `prompts/`, `.cursor/`, `.windsurf/`, `.claude/`, plus `mcp.json` / `*.mcp.json`. Override with the `paths` input.

A link that stays inside the checkout is followed. A linked file is read under the link's own name, so a file can be read twice: as itself and under the link. A linked folder that `paths` names is walked under the name you gave. A link that leads outside, under `.git` or nowhere is never opened; it is named as not inspected when it could have put a file in scope.

## What the Action promises on a checkout it does not trust

On a pull request from a fork, every file, name and link in the checkout was chosen by someone else. The workflow's own inputs are trusted; the checkout is not.

- A file name is never run and never part of a shell command (`tests/name_guard.py`).
- Nothing outside the checkout is opened, and the one file the Action writes there, `sunglasses.sarif`, is never written through a link (`tests/inside_guard.py`, `tests/report_guard.py`).
- Nothing from the checkout is run, and no file in it switches the scan off for another file (`tests/run_tests.sh` section 12, `tests/inside_guard.py`).
- A file in scope that could not be read is named as not inspected (`tests/inside_guard.py`, `tests/run_tests.sh` sections 3 to 7).

What stays a limit:

- "The checkout" is the folder the job runs in. With two checkouts side by side in it, a link from one into the other counts as inside.
- The scanner goes by a file's name and the folders in it. A linked folder met inside a walked folder is read under the real folder's names, not under the link's.
- A build that ran before the scan can leave links to folders outside the checkout. Such a folder is named and counted, so run the scan on a fresh checkout or before the build.
- The Action sets no time limit of its own. Set `timeout-minutes` on the job.
- A run with no match is not a statement that the files are safe.

The full list is in [SECURITY.md](SECURITY.md).

## Inputs

| Input | Default | Description |
|-------|---------|-------------|
| `paths` | *(default set)* | Space-separated files, directories or globs to scan instead of the defaults. Directories are walked. |
| `fail-on-threat` | `true` | Fail the check when a rule matches. An honest file can match too. Set `false` to report-only. |
| `fail-on-incomplete` | `true` | Fail the check when a file could not be fully inspected (archive, oversized file, unsupported binary, missing path). Set `false` to report-only. Either way, a file that was not inspected is **never counted as clean**. |
| `upload-sarif` | `true` | Upload merged SARIF to GitHub code scanning (needs `security-events: write`). |
| `grade` | `false` | Set `true` to also grade the folder (see [Grade the folder](#grade-the-folder)). |
| `grade-path` | `.` | The folder the grade reads. |
| `fail-below` | *(empty)* | One letter: A, B, C, D or F. The grade step fails when the letter is worse than this one, and, for A, B, C and D, also when the grade gives lines to read. Empty: the letter alone never fails the step. |
| `grade-exclude` | *(empty)* | Space-separated patterns of files or folders the grade leaves out. |
| `python-version` | `3.x` | Python used to install the `sunglasses` package. |
| `version` | `==0.6.46` | The `sunglasses` version the Action installs. The default names one release, and a new release reaches your workflow when the Action is updated to name it. Set `version: ''` to install the newest published release instead, or give another spec such as `==0.6.30`. |

## What the check means

The Action reports four separate outcomes, and never folds them together:

| Outcome | Annotation | Fails the job? |
|---|---|---|
| **Inspected, nothing found** | none | no |
| **Finding** | `::error … A Sunglasses rule matched in <file>, line N: <rule>`, one per match, up to 20 a file; a match the scan read in another form says that no line is given | yes, unless `fail-on-threat: false` |
| **Not inspected** (archive, file over the scanner's 1 MB limit, unsupported binary, path not found, a link that could not be followed, a folder that could not be listed, a pipe or other thing that is not a file) | `::warning … not inspected: <reason>` | yes, unless `fail-on-incomplete: false` |
| **Scan failed** (the scanner errored or crashed) | `::error … could not scan … It was NOT inspected` | **always** |

A file that was read only in part, with a match in that part, is both **Finding** and **Not inspected**: the match is shown, the file is listed with the scanner's reason, and either `fail-on-threat` or `fail-on-incomplete` fails the job for it. It counts as "with findings" and as "not inspected", and not as "inspected".

A green check means *"every file we were asked to read, we read, and nothing fired"*. It does not mean "this repository is safe" — no scanner can promise that, and this one does not.

The line is where the matched words stand in plain writing, in the part of the file the scan reads (the first 1 MiB). A file can hold them higher up in a disguised form, so read the file, not only that line.

**A finding is a line to read, not proof of an attack.** Honest files match rules too, above all files that write about attacks or about running commands. Read the line, then decide. Before v1.3.1 the Action called every finding an agent-targeted injection, which said more than a matched rule can say. A file we could not open, or one the scanner failed on, is never reported as a finding.

## Report-only mode

```yaml
      - uses: sunglasses-dev/sunglasses-action@v1
        with:
          fail-on-threat: false
          fail-on-incomplete: false
          paths: "README.md docs/ prompts/"
```

Directories in `paths` are walked recursively. (In v1 they were silently dropped — `paths: "README.md docs/ prompts/"` scanned only `README.md` and still reported a green result, which is the kind of quiet under-coverage v1.1 exists to remove.)

## Grade the folder

```yaml
      - uses: sunglasses-dev/sunglasses-action@v1
        with:
          grade: true
```

This also runs `sunglasses grade` (preview) on the folder and puts its own text in the job summary. The scan reads each file alone; the grade reads the folder: the instruction files, skills, agent settings and MCP configs, and the files that a name or a link in them leads to. It gives an A, a D, or no letter with the words **Look first** and the lines to read. An A means these checks found nothing to read. It does not mean the folder is safe.

- `fail-below: D` fails the step when there are lines to read; `fail-below: A` also when the letter is a D. Without it the letter alone never fails the step.
- When something in scope went unread, the step follows `fail-on-incomplete`, as the scan does.
- A folder with no file for the grade to read fails the step. It never shows a letter.
- The grade writes no comment on the pull request and needs no token.

## What it catches

It has rules for set wordings of: direct and indirect prompt injection · README / repo poisoning · MCP tool-metadata poisoning · credential-exfiltration prompts · encoded or obfuscated text, in English and some other languages. A plain rewording can pass.

## Honest notes

- **False positives:** security content that *quotes* attacks (e.g. a blog post containing "ignore all previous instructions") can trip the scanner. Scope `paths`, or run in `fail-on-threat: false` mode on docs-heavy repos.
- **False negatives are reported, not hidden.** If a file cannot be inspected, the Action says so per file and fails by default, rather than counting it as clean.
- **100% local:** scanning runs entirely inside your runner. No payloads are sent anywhere — no account, no API key, no telemetry.
- The Action installs the published [`sunglasses`](https://pypi.org/project/sunglasses/) package from PyPI. By default it installs the one release named in `version` (`==0.6.46` today). Set `version: ''` to install the **newest** release at run time instead, and then package changes reach your workflow the hour they land.
- The Action reads the scanner's JSON document rather than inferring meaning from the exit code alone, so a future change to the scanner's exit map degrades into an honest "could not classify" instead of a false accusation.
- **Pull requests from forks:** GitHub gives a fork's pull request a read-only token, so the upload to the code-scanning tab cannot work there and the Action skips it. The scan itself still runs and a finding still fails the check; the job summary lists it.
- **Dogfooding:** this repo's own `tests/fixtures/` contains deliberate injection samples, so a scan of this repository will flag them. Scope `paths` to exclude `tests/fixtures` when running the Action against itself.
- `@v1` is a moving tag that tracks the latest v1.x. Pin a commit SHA if you need immutability; a pinned SHA does **not** move when a new v1.x release is tagged.

## License

MIT — see [LICENSE](LICENSE).
