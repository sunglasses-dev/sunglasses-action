# Changelog

## v1.3.15 — 2027-01-02

**The description in `action.yml` is shorter: 104 characters instead of 136.** GitHub Marketplace takes a description of fewer than 125. Nothing else in the Action changed: the same code, the same inputs and the same default scanner version, `==0.6.51`.

## v1.3.14 — 2027-01-02

**The default scanner version is now `==0.6.51`.** From 0.6.46 to 0.6.51 the rules of the text scan did not change, so the scan finds what it found before. What changed is the grade, for workflows that set `grade: true`: it opens more of the scripts a project's settings start, and when a limit cuts a run short it says "not finished" and shows no score. A folder that graded `A` can read lower than on 0.6.46: open the line it shows and check what it runs.

**The line of one rule is now right.** For a line that sends the project's files to an address, the scanner gives the line itself. v1.3.13 did not read it: it said that no line was given, or named another line of the file that held the same words. The Action now shows the line the scanner gives.

**The line of a match counts newlines only.** In v1.3.13 a carriage return alone was counted as the end of a line too, so in a file that holds one the number could differ from the one git gives. Files with Windows line ends read as before. What passes and what fails does not change.

## v1.3.13 — 2026-12-31

**Each match says its file and line.** An annotation is now written for each match, up to 20 a file, with the file, the line where one can be told, and the name of the rule. The line is looked up in the part of the file the scan reads (the first 1 MiB).

- A match the scan read in another form says that no line is given. The line is where the matched words stand in plain writing, and a file can hold them higher up in a disguised form.
- GitHub shows the first ten error annotations of a step: every file gets its first one before any file gets a second. The summary names up to 20 matches of a file and says how many more there are.
- What passes and what fails does not change.

## v1.3.12 — 2026-12-31

**The default scanner version is now `==0.6.46`.** That release reads more disguised orders, most of them short: written upside down, backwards, in ROT13, with numbers for letters or spaced out. It only adds findings, so a check that was green can turn red: open the line it shows. Where `grade: true` is set, the grade now also opens the project files in which Grok Build's terminal program and Devin start programs. A folder that graded `A` can read lower than on 0.6.45: open the line it shows and check what it runs.

**The hidden signs the scanner's reports escape are shown as escapes in a file name.** v1.3.11 did this for the 12 signs that reorder text. The log lines, the annotation messages and the job summary now do it for the same signs as the scanner's own reports: control signs (C1 ones too, and a line break inside a name), zero-width signs, line and paragraph separators, tag signs, the old format signs, private-use and unassigned code points, and a byte that is not UTF-8. A zero-width sign inside an emoji or a word of a name is shown too. The annotation's `file` keeps the name's own characters, as before. Some signs that are drawn as nothing but count as letters, marks or symbols in Unicode (variation selectors and filler letters among them) stay as they are, in the Action and in the scanner alike.

## v1.3.11 — 2026-12-31

**The 12 signs that reorder text are shown as escapes in a file name.** A name that holds one of Unicode's bidirectional control signs is drawn in another order and can read as another name. The log lines, the annotation messages and the job summary now write such a sign as `\u` and its number. The annotation's `file` keeps the name's own characters, so it still points at the file; where GitHub prints that path, the name can still be drawn in another order.

## v1.3.10 — 2026-12-31

The default scanner version is now `==0.6.45`. The scan itself is the same as with 0.6.44. Where `grade: true` is set, the grade now follows a value through a shell script: a file it fetches, a secrets file or the whole environment, passed on through a variable or a function and then run or sent out, is shown. So is a shell script that makes a program start by itself, and a file of the folder that a shell start file is made to load is opened and judged. A folder that graded `A` can read lower than on 0.6.44: open the line it shows and check what it runs.

The README now says how often the check was red when we ran the Action on 60 public projects.

## v1.3.9 — 2026-12-31

**Fixed: a file that was read only in part, with a match in that part, is now also named and counted as not inspected.** This is a security fix for every release from v1.1.0 to v1.3.8: such a file was counted as inspected with findings, and no line said that the rest of it was never read. With `fail-on-threat: false` and `fail-on-incomplete` on, the check could pass. A workflow that uses `@v1` gets the fix without a change; a workflow pinned to an exact version or commit should move to v1.3.9. The scanner version stays `==0.6.44`, and the inputs and their defaults do not change.

What you may see that is different:

- Such a file keeps its finding and its row in the SARIF report, and is listed as not inspected with the scanner's reason.
- It counts as "with findings" and as "not inspected", and no longer as "inspected".
- A check that passed can fail: `fail-on-incomplete` (on by default) now counts such a file, whatever `fail-on-threat` says.

## v1.3.8 — 2026-12-30

**Fixed: a link inside the checkout is followed, and one that cannot be followed is named.** This is a security fix for every release up to v1.3.7: a link that the scan met inside a folder it walks was neither opened nor listed, and a linked folder named in `paths` without a slash at its end was not walked. What stood behind such a link was never inspected, and the check could pass. Links of these two kinds were not read in any release before. A workflow that uses `@v1` gets the fix without a change; a workflow pinned to an exact version or commit should move to v1.3.8. The scanner version stays `==0.6.44`, and the inputs and their defaults do not change.

What you may see that is different:

- A link to a file or folder inside the checkout is followed, in the default run and with `paths`. The log and the summary name the link and what it leads to. A linked file is read under the link's name (so a file can be read twice), and a linked folder that `paths` names under the name you gave.
- A link that leads outside the checkout, under `.git` or nowhere, and that could have put a file in scope, is named as not inspected. It counts like any other file that was not inspected, so with `fail-on-incomplete` (on by default) the check fails. Other links of this kind are not listed one by one; the summary gives their number.
- A check that passed can fail: a rule matches in a file that is now read through a link, or something is now named as not inspected.
- One check that failed can now pass: a link at the top of the checkout that leads nowhere (also one that leads to itself or to another such link), under a name the default run reads, was handed to the scanner and came back as a failed scan, which fails whatever the settings. It is now named as not inspected, so with `fail-on-incomplete: false` the check no longer fails for it. With the default settings it still fails.
- A folder that cannot be listed is named as not inspected, and so is a pipe, a socket or a device whose name is in scope (no commit can hold one; a workflow step can leave one). It is not opened.
- A pattern in `paths` that matches nothing is written to the log, and to the summary also when nothing at all matched.

On 60 public projects the default run read no file it had not read before; four files are now read a second time, under a link's name; no link was named as not inspected.

## v1.3.7 — 2026-12-30

The default scanner version is now `==0.6.44`. The scan itself is the same as with 0.6.43. Where `grade: true` is set, the grade now follows a value through a Python script: a file it fetches, a secrets file or the whole environment, passed on through a function or a loop and then run or sent out, is shown. So is a Python script that makes a program start by itself at login. A folder that graded `A` can read lower than on 0.6.43: open the line it shows and check what it runs.

The README's first example now starts in report-only mode (`fail-on-threat: false` and `fail-on-incomplete: false`), because honest projects have matches too: read the list first, then let a match or an unread file fail the check. The Action's defaults are the same as before, and the README change alters no workflow.

## v1.3.6 — 2026-12-30

**Fixed: the Action opens and writes files only inside the checkout.** This is a security fix for every release up to v1.3.5, in two parts. Reading: a link in the repository that points outside the checkout was followed in three places: at an agent or README file name at the top of the repository, at a file that a `paths` list names or matches, and, with `grade: true` (since v1.3.0), at a `grade-path` that leads through a linked folder. The Action then scanned or graded files outside the checkout. The scan printed nothing of such a file in the log or in the job summary; if a rule matched in it, the matched words (at most 200 characters) were written into the SARIF report; that report is uploaded to code scanning for a push and for a pull request from the same repository, not for a pull request from a fork (v1.1.0 had no such condition of its own and left that to GitHub, which gives a fork's pull request a read-only token), and it stays as a file in the job's workspace. The grade printed the names and line numbers of what it flagged there, and no text of a file. Writing: the Action writes its report as `sunglasses.sarif` into the folder the job runs in, the top of the checkout. If the repository held a link under that name, the report was written to the place the link points to, and a file there was overwritten or created. A GitHub-hosted runner is thrown away after the job, but later steps of the same job see the changed file; on a self-hosted runner the file stays changed. Now a link that leads outside the checkout is never opened: where the scan meets one, it lists it as not inspected and counts it like any other file it could not inspect, and the grade step stops with one line and fails. A path in a `paths` list or a `grade-path` that itself lies outside the checkout is handled the same way. The report is written as a new file of its own and never through a link, and only a report that this run wrote is uploaded: before, when there was nothing to scan, a `sunglasses.sarif` that the repository itself held was sent to code scanning as the Action's report. A link to a file inside the checkout is read as before. A workflow that uses `@v1` gets the fix without a change; a workflow pinned to an exact version or commit should move to v1.3.6, and whoever runs this Action on a self-hosted runner for pull requests from outside should do so at once. The scanner version stays `==0.6.43`, and the defaults do not change.

## v1.3.5 — 2026-12-30

**Fixed: a file or folder name is handed to every tool as a name, whatever it begins with.** This is a second security fix of the same kind as v1.3.4, which did not cover it, for every release up to v1.3.4. With a `paths` list, a file or folder with a certain sign at the start of its name could make the Action remove files from the job's own checkout before the scan (that job then fails), and a folder whose whole name is a certain sign could be left unscanned without a line in the report. A workflow that uses `@v1` gets the fix without a change; a workflow pinned to an exact version or commit should move to v1.3.5. The scanner version stays `==0.6.43`, and the defaults do not change.

## v1.3.4 — 2026-12-30

**Fixed: the file names of a pull request are handled as data wherever the Action lists or prints them.** This is a security fix for every release up to v1.3.3: a file with certain signs in its name could be left unscanned without a line in the report, and its name could add lines to the run's log that the runner reads as commands. A workflow that uses `@v1` gets the fix without a change; a workflow pinned to an exact version or commit should move to v1.3.4. The scanner version stays `==0.6.43`, and the defaults do not change.

## v1.3.3 — 2026-12-30

The default scanner version is now `==0.6.43`. The scan: a rule for a destructive tool that calls itself read only (`GLS-MCP-054`) now reads every line of a file, where one plain line in front of a listing switched it off, so a file that was clean can now show a finding. Where `grade: true` is set, the grade reads more of what a script does (commands a program hands to a shell, seven more acts such as clearing the logs or switching a firewall off, settings a command hands to an agent, four package config files), so a folder that graded A on 0.6.42 can read lower, and with `fail-below` a check that passed can fail. Open the line the report shows and check what it runs. On 565 public projects (444 complete, nearly all the others with only their agent files) no letter changed. Nothing else changes in the Action.

## v1.3.2 — 2026-12-29

The default scanner version is now `==0.6.42`. For this Action the change matters where `grade: true` is set: the grade now follows more of the files a command runs (through a search, a list or a variable, and commands a page writes without a plain fence), so a folder can get another letter than on 0.6.41, and with `fail-below` a check that passed can fail. The report names the file and the line to read. On 565 public projects (444 complete, nearly all the others with only their agent files) no letter changed. Nothing else changes in the Action.

## v1.3.1 — 2026-12-29

**A finding is called what it is: a rule matched, and there is a line to read.** On a pull request the Action used to write that it "detected an agent-targeted injection" for every finding, and "threat detected" in the job summary. An honest file can match a rule, so that sentence could be wrong about somebody's work. Only the words change: what is scanned, what fails the check and the `fail-on-threat` default stay as they were. A script that searches the log for the old sentence needs the new one: `A Sunglasses rule matched in`.

## v1.3.0 — 2026-12-29

New, and off by default: `grade: true` also runs `sunglasses grade` (preview) on the folder and puts its own text in the job summary. The scan reads each file alone; the grade reads the folder and the files its instruction files, settings and hooks lead to. It gives an A, a D, or no letter with the words Look first and the lines to read. `fail-below`, `grade-path` and `grade-exclude` go with it. The Action writes no sentence about the grade, posts no comment and asks for no token. A workflow that does not set `grade` sees no change.

## v1.2.6 — 2026-12-29

The default scanner version is now `==0.6.41`. A scan of one file now also names a line that sends the project out (one file cannot say whose address it is, so a push to your own is named as well), and reads more of the ways an order to an agent is hidden, so a file that was clean can now show a finding. An ordinary lock file is no longer read as an encoded order. This Action scans file by file: what 0.6.41 changes in the folder report and the report card is not part of it. Nothing else changes in the Action.

## v1.2.5 — 2026-12-28

The default scanner version is now `==0.6.40`. **Update for this one:** in every scanner version from 0.6.25 to 0.6.39 a short made line could hold a scan without end; the scan of this Action stopped that rule at its time limit and called the run incomplete, after about a minute. The rule is mended.

0.6.40 also has two rules for a reported skills directory campaign and reads more of what base64 text holds, so a file that was clean can now show a finding. This Action scans file by file: what 0.6.40 reads only in a folder scan is not part of it. Nothing else changes in the Action.

## v1.2.4 — 2026-12-27

The default scanner version is now `==0.6.39`: a rule found by a phrase is quoted with the phrase alone, and some logins on a matched line are cut from what the scan prints. No scan rule is added. Nothing else changes in the Action.

## v1.2.3 — 2026-12-26

The default scanner version is now `==0.6.38`. The README says what the rules look for: set wordings, and a plain rewording can pass. Nothing else changes.

## v1.2.2 — 2026-12-20

The entrypoint starts Python isolated from the working folder at all five places it runs it (`python3 -I`). Results are unchanged.

## v1.2.1 — 2026-12-14

The default scanner version is now `==0.6.37`. Nothing else changes.

## v1.2.0 — 2026-12-13

**The default scanner version is one named release.** The `version` input used to default to empty, which installed whatever was newest on PyPI at run time, so a release reached every workflow that uses this Action the hour it landed, before anyone here had run the Action against it. It now defaults to `==0.6.36`. Set `version: ''` to keep the old behaviour. A guard (`tests/pin_guard.py`) fails the build if the default is not a single `==X.Y.Z` release, if the README names a different one, or if the acceptance matrix's pinned leg is not the same release.

**Pull requests from forks.** The step that uploads findings to the code-scanning tab is skipped when the pull request comes from a fork, because GitHub gives it a read-only token. The scan and the pass/fail result are unchanged. The Action's own workflow now asks for `contents: read` only, and its third-party actions are pinned to commits.

**Other changes since v1.1.0.** The Action's own workflow runs on a pinned Ubuntu release. The `version` input reaches the install step through an environment variable, not through text pasted into the script, and the two third-party actions the Action uses are pinned to commits. A scheduled workflow checks, from outside the release workflow, that the package index serves what the newest release built.

### Fixed

- **Two files whose names look alike both reach the security tab.** The
  per-file SARIF name was the path with `/` and spaces turned into `_`, so
  `a/b.md`, `a_b.md` and `a b.md` all wrote `a_b.md.sarif` and the last scan
  overwrote the others: the check failed, but the code-scanning tab showed an
  alert for one file only. Each finding file now starts with the running
  finding number, and any character outside letters, digits, `.`, `_` and `-`
  becomes `_`. The acceptance harness has a case that scans all three names.

## v1.1.0 — 2026-09-09

**Why this release exists.** v1 inferred meaning from the scanner's exit code
alone (`if [ "$code" -ne 0 ]` → "injection detected"). That matched the CLI
contract it was written against, and stopped matching it when the scanner grew a
richer exit map. The result: files the scanner could not read were reported to
the user's pull request as attacks, and files it silently skipped were counted as
clean.

### Fixed

- **A file that was not scanned is never reported as an injection.** Operational
  failures (missing path, unreadable file, scanner crash, any unexpected exit
  code) now produce `::error … could not scan … It was NOT inspected`, and fail
  the job. Previously every one of them produced
  `Sunglasses detected an agent-targeted injection in <file>`.
  - Reachable in practice on the published 0.5.5: a markdown file over the
    scanner's 1 MB limit, and any path that disappears mid-run.
- **A file that was not fully inspected is never counted as clean.** Archives,
  oversized files, unsupported binaries and missing paths are reported per file
  with the scanner's own reason and are counted in their own bucket.
- **Directories in `paths` are walked instead of silently dropped.** The usage
  documented in this repo's own README — `paths: "README.md docs/ prompts/"` —
  previously scanned `README.md` only and still reported a green result.
- **Unmatched globs and missing explicit paths are reported.** An unmatched glob
  is noted as configuration; a named path that does not exist counts as
  not-inspected and fails by default.
- **The job summary counts four outcomes separately**: findings, not inspected,
  scan failed, inspected-and-nothing-found. There is no combined "clean" number
  to hide behind.
- **The scanner is invoked with stdin closed**, so it cannot consume the file
  list and leave later files silently unscanned.

### Added

- **`fail-on-incomplete` input, default `true`.** Set `false` to report without
  failing. Either way an uninspected file is never counted as clean.
- **`tests/`** — an acceptance harness that runs the real `entrypoint.sh` against
  real fixtures with a real scanner, for every outcome, both flags, a mixed
  batch and the SARIF output. Run it once per scanner version:
  `SUNGLASSES_BIN=/path/to/sunglasses tests/run_tests.sh`.

### Changed

- **The exit code is now a hint; the meaning comes from the scanner's JSON.**
  If a future scanner release changes the exit map again, the Action degrades to
  an honest "could not classify" — an operational failure — instead of a false
  accusation.
- **SARIF contains findings only.** Files that could not be inspected are carried
  by the annotations and the job summary, never as security-tab alerts. Filing an
  alert for a file we never read would be the same false accusation in a
  different place.
- The Action reads JSON with `--json`, not `--output json`: on the published
  0.5.5 `--output json` is silently ignored and prints the human screen.

### Notes for users

- If you relied on a green check meaning "this repository is safe", it never did
  and now says so: it means every file we were asked to read, we read, and
  nothing fired.
- Repos with large generated markdown may newly fail with "not inspected". That
  is the scanner's 1 MB limit becoming visible rather than a new limitation. Set
  `fail-on-incomplete: false` to report only.
- `@v1` tracks the latest v1.x. Pin a commit SHA if you need immutability.

## v1.0 — 2026-07-01

- Initial release: scan agent-readable files on pull requests, merged SARIF
  upload to code scanning, `fail-on-threat` gating.
