# Security Policy

This Action reads a repository that may be a stranger's: on a pull request from a fork, every file, name and link in the checkout was chosen by someone else.

## What the Action promises on a checkout it does not trust

The workflow's own inputs are trusted. The checkout is not.

| promise | shown by |
|---|---|
| A file name is data: it is never run, never a word of a shell command, and is escaped where it is printed. | `tests/name_guard.py` |
| It reads only inside the checkout. A link or a path that leads outside is named and stays closed. | `tests/inside_guard.py` |
| It writes one file into the checkout, `sunglasses.sarif`, as a new file of its own and never through a link. | `tests/report_guard.py` |
| It runs nothing from the checkout. | `tests/run_tests.sh`, section 12 |
| What it was asked to read and could not is named as not inspected, never passed over in silence. | `tests/inside_guard.py`, `tests/run_tests.sh`, sections 3 to 7 |
| A file too large for the scanner to read whole is reported as not fully inspected. | `tests/run_tests.sh`, section 5 |

The Action sets no time limit of its own. Set `timeout-minutes` on the job.

A match is a line to read, and an honest file can match too. A run with no match is not a statement that the files are safe.

## Reporting a vulnerability

Please do not open a public issue for a working exploit.

- [Report privately on the scanner's repository](https://github.com/sunglasses-dev/sunglasses/security/advisories/new) and say it is about the Action.
- Or write to `security@sunglasses.dev`.
