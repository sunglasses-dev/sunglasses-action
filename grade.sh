#!/usr/bin/env bash
# grade.sh (v1.3.0): run `sunglasses grade` ONCE and place its own text in the job summary.
# The Action writes no sentence about the grade: the heading is the scanner's first line, escaped,
# and the body is the scanner's text in a fence. Inputs arrive through env only.
#
#   grade exit 0            -> pass
#   grade exit 1            -> fail (only possible with fail-below: the letter is worse than the floor,
#                              or there are lines to read and the floor is A, B, C or D)
#   grade exit 3            -> follows fail-on-incomplete, as the scan step does
#   grade exit 2, 4, other  -> fail, with the scanner's last error line (2 also when there is nothing to grade)
#
# Python starts isolated (-I), as in entrypoint.sh: the working folder is the repository that is read,
# and a file of it named like a Python module must not run.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SG_BIN="${SUNGLASSES_BIN:-sunglasses}"
PY_BIN="${PYTHON_BIN:-python3}"
GRADE_PATH="${INPUT_GRADE_PATH:-.}"
FAIL_BELOW="${INPUT_FAIL_BELOW:-}"
EXCLUDE="${INPUT_GRADE_EXCLUDE:-}"
FOI="${INPUT_FAIL_ON_INCOMPLETE:-true}"
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"

case "$FAIL_BELOW" in
  ''|A|B|C|D|F) ;;
  *) echo "::error::fail-below must be one of A, B, C, D, F or empty. The grade did not run."; exit 2 ;;
esac
case "$FOI" in true|false) ;; *) echo "::error::fail-on-incomplete must be true or false. The grade did not run."; exit 2 ;; esac

# The grade, like the scan, reads inside the checkout only (lib/inside.py).
"$PY_BIN" -I "$HERE/lib/inside.py" check "$GRADE_PATH" < /dev/null
case $? in
  0) ;;
  3) shown="$("$PY_BIN" -I "$HERE/lib/names.py" data "$GRADE_PATH" < /dev/null)"
     echo "::error::grade-path '$shown' leads outside the checkout. The grade did not run."; exit 2 ;;
  *) echo "::error::Sunglasses could not check where grade-path leads. The grade did not run."; exit 2 ;;
esac

if ! "$SG_BIN" grade --help >/dev/null 2>&1 < /dev/null; then
  v="$("$SG_BIN" --version 2>/dev/null < /dev/null | head -1)"
  echo "::error::the installed scanner (${v:-unknown version}) has no grade command. Set the version input to a release that has it. The grade did not run."
  exit 2
fi

args=(grade "$GRADE_PATH" --no-machine)
[ -n "$FAIL_BELOW" ] && args+=(--fail-below "$FAIL_BELOW")
if [ -n "$EXCLUDE" ]; then
  set -f                                # a pattern is passed to the scanner, never expanded here
  for p in $EXCLUDE; do args+=(--exclude "$p"); done
  set +f
fi

work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
NO_COLOR=1 TERM=dumb "$SG_BIN" "${args[@]}" > "$work/out" 2> "$work/err" < /dev/null
code=$?

# The log gets the text whole. File names come from the repository (on a fork's pull request, a
# stranger's): workflow commands are switched off while it prints, so no line of it can act as one.
token="sunglasses-$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
echo "::stop-commands::$token"
cat "$work/out"
echo "::$token::"

# Without a grade there is no text: the scanner's error line is the heading then.
text="$work/out"
grep -q '[^[:space:]]' "$text" || { grep '[^[:space:]]' "$work/err" | tail -1 > "$work/last"; text="$work/last"; }
{
  printf '\n### '; "$PY_BIN" -I "$HERE/lib/summary_text.py" heading < "$text"
  [ "$text" = "$work/last" ] || { printf '\n'; "$PY_BIN" -I "$HERE/lib/summary_text.py" block < "$text"; }
} >> "$summary"

last_err="$(tr -d '\r' < "$work/err" | sed '/^[[:space:]]*$/d' | tail -1 | "$PY_BIN" -I -c 'import sys,re;print(re.sub(r"[\x00-\x1f\x7f]","",sys.stdin.read().strip())[:300])')"
case "$code" in
  0) exit 0 ;;
  1) echo "::error::sunglasses grade exited 1 (fail-below $FAIL_BELOW)."; exit 1 ;;
  3) if [ "$FOI" = true ]; then echo "::error::sunglasses grade exited 3 (fail-on-incomplete is true)."; exit 1
     else echo "::warning::sunglasses grade exited 3 (fail-on-incomplete is false)."; exit 0; fi ;;
  *) echo "::error::sunglasses grade exited $code. ${last_err//::/: :}"; exit 1 ;;
esac
