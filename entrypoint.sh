#!/usr/bin/env bash
# Sunglasses GitHub Action — scan agent-readable files for prompt injection / tool poisoning.
#
# v1.1 exit contract (measured 2026-09-06 against sunglasses 0.5.5 from PyPI and
# the 0.5.6 build; the matrix lives in tests/):
#
#   0  inspected, nothing found      -> reported as inspected, NOT as "safe"
#   1  finding                       -> ::error, fails per fail-on-threat
#   2  usage / operational error     -> ::error saying the file was NOT scanned,
#                                       fails the job, never the wording of a finding
#   3  incomplete inspection         -> ::warning "not inspected: <reason>",
#                                       fails per fail-on-incomplete (default true)
#   anything else, or a crash        -> treated as 2
#
# The exit code is a hint. The meaning comes from the scanner's own JSON
# document (see lib/classify.py), because a scanner that crashes exits 1 -- the
# same code as a real threat -- and v1 turned that into
# "Sunglasses detected an agent-targeted injection in <file>" on a stranger's PR.
#
# Written to run on any POSIX-ish bash (3.2+), no associative arrays / globstar.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SG_BIN="${SUNGLASSES_BIN:-sunglasses}"
PY_BIN="${PYTHON_BIN:-python3}"

FAIL_ON_THREAT="${INPUT_FAIL_ON_THREAT:-true}"
FAIL_ON_INCOMPLETE="${INPUT_FAIL_ON_INCOMPLETE:-true}"

work="$(mktemp -d)"
list="$work/list"
: > "$list"
# One line per non-clean outcome, for the summary. Kept in files rather than
# arrays so the counts and the report can never drift apart.
: > "$work/threats"
: > "$work/incomplete"
: > "$work/errors"
: > "$work/notes"
: > "$work/later"

# A file name may hold any sign, a line break too: it is never printed raw. See lib/names.py.
shown() { "$PY_BIN" -I "$HERE/lib/names.py" "$1" "$2" < /dev/null; }

cleanup() { rm -rf "$work"; }
trap cleanup EXIT

# The one file written in the checkout. See lib/report.py.
report="sunglasses.sarif"
"$PY_BIN" -I "$HERE/lib/report.py" clear "$report" < /dev/null

# ---------------------------------------------------------------- discovery --
# What `paths` names, or the default set. A directory is walked, and a path that is not there is REPORTED
# rather than dropped. The list is made in lib/listing.py, so that no file name is ever run as a word of a
# command or handed to a tool while it is made. NUL-separated.
# bash expands the patterns of `paths` as it always has (classes such as [[:upper:]], ranges, a backslash):
# each word, what it expands to, then an empty field. Nothing a pattern finds is split again or run.
words="$work/words"
: > "$words"
if [ -n "${INPUT_PATHS:-}" ]; then
  set -f
  for g in $INPUT_PATHS; do
    set +f
    printf '%s\0' "$g" >> "$words"
    oifs="$IFS"; IFS=''
    for f in $g; do printf '%s\0' "$f" >> "$words"; done
    IFS="$oifs"
    printf '\0' >> "$words"
  done
  set +f
fi

"$PY_BIN" -I "$HERE/lib/listing.py" "$list" "$work/incomplete" "$work/notes" "$words" < /dev/null || {
  echo "::error::Sunglasses could not make the list of files. Nothing was inspected."
  exit 2
}

# Before anything is opened: what resolves to a place outside the checkout leaves the list and is reported
# as not inspected (lib/inside.py).
"$PY_BIN" -I "$HERE/lib/inside.py" "$list" "$work/incomplete" < /dev/null || {
  echo "::error::Sunglasses could not check where the files lead. Nothing was inspected."
  exit 2
}

summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
printf '## 😎 Sunglasses — agent file scan\n\n' >> "$summary"

count="$(tr -cd '\000' < "$list" | wc -c | tr -d ' ')"
skipped_pre="$(wc -l < "$work/incomplete" | tr -d ' ')"

add_notes() {
  if [ -s "$work/notes" ]; then
    { printf '\n'; while IFS= read -r n; do printf -- '_%s_\n' "$n"; done < "$work/notes"; } >> "$summary"
  fi
}

if [ "$count" -eq 0 ] && [ "$skipped_pre" -eq 0 ]; then
  echo "Sunglasses: no agent-readable files matched. Nothing to scan."
  printf '_No agent-readable files matched the configured paths. **Nothing was inspected** — this is not a clean result._\n' >> "$summary"
  add_notes
  exit 0
fi

echo "Sunglasses: scanning $count agent-readable file(s)…"
sarif_dir="$work/sarif"
mkdir -p "$sarif_dir"

threats=0
incomplete="$skipped_pre"
errors=0
clean=0
both=0

# not_inspected <file> <reason>
not_inspected() {
  incomplete=$((incomplete + 1))
  printf '%s\t%s\n' "$(shown markdown "$1")" "$(shown markdown "${2:-not fully inspected}")" >> "$work/incomplete"
  echo "::warning file=$(shown property "$1")::not inspected: $(shown data "${2:-the file was not fully inspected}")"
}

while IFS= read -r -d '' f; do
  [ -n "$f" ] || continue

  # ONE scan per file. `--json` is deliberate: on the published 0.5.5,
  # `--output json` is silently ignored and prints the human screen, while
  # `--json` returns a real document on both builds. Do not change this to
  # `--output json` without re-running tests/ against 0.5.5.
  # `< /dev/null` matters: without it the scanner inherits this loop's stdin and
  # can swallow the rest of the file list, so later files are silently never
  # scanned -- under-coverage reported as a pass, the exact bug class v1.1 fixes.
  out="$("$SG_BIN" scan --file="$f" --json 2>"$work/stderr" < /dev/null)"
  code=$?

  verdict="$(printf '%s' "$out" | "$PY_BIN" -I "$HERE/lib/classify.py" "$code" "$f" 2>/dev/null)"
  if [ -z "$verdict" ]; then
    verdict='{"kind":"error","reasons":["the Action could not classify the scanner output"],"detail":"","findings_count":0}'
  fi

  kind="$(printf '%s' "$verdict" | "$PY_BIN" -I -c 'import json,sys;print(json.load(sys.stdin).get("kind","error"))' 2>/dev/null)"
  reason="$(printf '%s' "$verdict" | "$PY_BIN" -I -c 'import json,sys;print("; ".join(json.load(sys.stdin).get("reasons") or []))' 2>/dev/null)"
  detail="$(printf '%s' "$verdict" | "$PY_BIN" -I -c 'import json,sys;print(json.load(sys.stdin).get("detail",""))' 2>/dev/null)"
  partly="$(printf '%s' "$verdict" | "$PY_BIN" -I -c 'import json,sys;print("yes" if json.load(sys.stdin).get("partly") else "")' 2>/dev/null)"
  [ -n "$kind" ] || kind="error"

  case "$kind" in
    threat)
      threats=$((threats + 1))
      printf '%s\t%s\n' "$(shown markdown "$f")" "$(shown markdown "${reason:-finding}")" >> "$work/threats"
      # GitHub shows the first ten error annotations of a step: every file gets its first one before any
      # file gets a second.
      printf '%s' "$verdict" | "$PY_BIN" -I -c 'import json,sys;sys.stdout.buffer.write("".join(a+"\n" for a in json.load(sys.stdin).get("annotations") or []).encode("utf-8","surrogateescape"))' > "$work/these" 2>/dev/null
      if [ -s "$work/these" ]; then
        head -n 1 "$work/these"
        tail -n +2 "$work/these" >> "$work/later"
      else
        echo "::error file=$(shown property "$f")::A Sunglasses rule matched in $(shown data "$f"): a line to read. An honest file can match too, so this is not proof of an attack."
      fi
      # SARIF only for real findings. A file we could not inspect must never
      # arrive in the security tab as an alert -- see lib/merge_sarif.py.
      # The running threat count leads the name, so two different paths that
      # flatten to the same text (a/b.md, a_b.md, "a b.md") can never share a
      # file and overwrite each other's findings before the merge.
      safe_name="$(printf '%s' "$f" | tr -c 'A-Za-z0-9._-' '_' | cut -c1-120)"
      "$SG_BIN" scan --file="$f" --output sarif > "$sarif_dir/$threats-$safe_name.sarif" 2>/dev/null < /dev/null || true
      {
        printf '<details><summary>⛔ <code>%s</code> — a rule matched, a line to read</summary>\n\n' "$(shown markdown "$f")"
        printf '```\n'
        printf '%s\n' "$detail" | head -40
        printf '```\n</details>\n'
      } >> "$summary"
      # Read only in part: the match stands, and the file is named and counted as not inspected too.
      if [ -n "$partly" ]; then
        both=$((both + 1))
        not_inspected "$f" "$reason"
      fi
      ;;
    incomplete)
      not_inspected "$f" "$reason"
      ;;
    clean)
      clean=$((clean + 1))
      echo "inspected, nothing found: $(shown text "$f")"
      ;;
    *)
      errors=$((errors + 1))
      printf '%s\t%s\n' "$(shown markdown "$f")" "$(shown markdown "${reason:-the scanner failed}")" >> "$work/errors"
      # Deliberately NOT the wording of a finding. The scan did not happen.
      echo "::error file=$(shown property "$f")::Sunglasses could not scan $(shown data "$f") ($(shown data "${reason:-scanner error}")). It was NOT inspected — this is not a clean result."
      ;;
  esac
done < "$list"
cat "$work/later"

# A run with zero results (not an empty runs array) is what lets code scanning
# clear alerts we reported on a previous commit.
"$PY_BIN" -I "$HERE/lib/merge_sarif.py" "$sarif_dir" > "$work/report" 2>/dev/null \
  || printf '{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"Sunglasses","rules":[]}},"results":[]}]}' > "$work/report"
# The upload step runs only when this run wrote the report, so that no other file is ever sent as ours.
if "$PY_BIN" -I "$HERE/lib/report.py" write "$report" < "$work/report" && [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "report=written" >> "$GITHUB_OUTPUT"
fi

# ------------------------------------------------------------------ summary --
# Every bucket is counted separately. An incomplete or failed file is never
# folded into "clean" -- that fold is the bug this release exists to remove.
# A file that is a finding and not inspected is not counted as inspected.
inspected=$((clean + threats - both))
{
  printf '\n| outcome | files |\n|---|---|\n'
  printf '| ⛔ a rule matched, a line to read | %s |\n' "$threats"
  printf '| ⚠️ not inspected (incomplete) | %s |\n' "$incomplete"
  printf '| 🔴 scan failed (operational) | %s |\n' "$errors"
  printf '| ✅ inspected, nothing found | %s |\n' "$clean"
  printf '\n**%s inspected · %s with findings · %s not inspected · %s failed**\n' \
    "$inspected" "$threats" "$incomplete" "$errors"
} >> "$summary"

if [ -s "$work/incomplete" ]; then
  {
    printf '\n<details><summary>⚠️ Files NOT inspected (%s)</summary>\n\n' "$incomplete"
    while IFS="$(printf '\t')" read -r p r; do printf -- '- <code>%s</code> — %s\n' "$p" "$r"; done < "$work/incomplete"
    printf '\n</details>\n'
  } >> "$summary"
fi
if [ -s "$work/errors" ]; then
  {
    printf '\n<details><summary>🔴 Files that could not be scanned (%s)</summary>\n\n' "$errors"
    while IFS="$(printf '\t')" read -r p r; do printf -- '- <code>%s</code> — %s\n' "$p" "$r"; done < "$work/errors"
    printf '\n</details>\n'
  } >> "$summary"
fi
add_notes

echo ""
echo "Sunglasses: $inspected inspected, $threats with findings, $incomplete not inspected, $errors failed."

# --------------------------------------------------------------------- gate --
fail=0
if [ "$threats" -gt 0 ] && [ "$FAIL_ON_THREAT" = "true" ]; then
  echo "Failing check: $threats agent-readable file(s) contain findings."
  fail=1
fi
if [ "$errors" -gt 0 ]; then
  # Not configurable: a scan that did not run cannot be reported as a pass.
  echo "Failing check: $errors file(s) could not be scanned."
  fail=1
fi
if [ "$incomplete" -gt 0 ] && [ "$FAIL_ON_INCOMPLETE" = "true" ]; then
  echo "Failing check: $incomplete file(s) were not fully inspected (set fail-on-incomplete: false to report only)."
  fail=1
fi
exit "$fail"
