# Security Policy

This Action reads a repository that may be a stranger's: on a pull request from a fork, every file, name and link in the checkout was chosen by someone else.

## What the Action promises on a checkout it does not trust

The workflow's own inputs are trusted. The checkout is not. "The checkout" is the folder the job runs in: with two checkouts side by side in it, a link from one into the other counts as inside.

| promise | shown by |
|---|---|
| A file name is data: it is never run, never a word of a shell command, and is escaped where it is printed. | `tests/name_guard.py` |
| It reads only inside the checkout. A link or a path that leads outside is never opened. | `tests/inside_guard.py` |
| It writes one file into the checkout, `sunglasses.sarif`, as a new file of its own and never through a link. | `tests/report_guard.py` |
| It runs nothing from the checkout. | `tests/run_tests.sh`, section 12 |
| No file in the checkout switches the scan off for another file or takes one off the list: there is no ignore list, config file or mark that does that. | `tests/inside_guard.py` |
| What it was asked to read and could not is named as not inspected, never passed over in silence. This covers a link that could have put such a file out of sight; other links that lead outside or nowhere are left out and counted in the summary. | `tests/inside_guard.py`, `tests/run_tests.sh`, sections 3 to 7 |
| A file too large for the scanner to read whole is reported as not fully inspected. | `tests/run_tests.sh`, section 5 |

The Action sets no time limit of its own. Set `timeout-minutes` on the job: GitHub cancels a job that runs past it (360 minutes when it is not set), and a cancelled job does not pass.

A match is a line to read, and an honest file can match too. A run with no match is not a statement that the files are safe.

## Reporting a vulnerability

Please do not open a public issue for a working exploit.

- [Report a vulnerability](https://github.com/sunglasses-dev/sunglasses-action/security/advisories/new) (Security tab). Private; preferred.
- Or write to `security@sunglasses.dev`.
