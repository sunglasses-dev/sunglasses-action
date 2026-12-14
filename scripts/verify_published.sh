#!/usr/bin/env bash
# Second-identity check of what PyPI serves for one release.
# usage: verify_published.sh VERSION [WORKDIR]      needs: python3 with pip, gh (any token that can read public repos), git, shasum or sha256sum
# exit 0  every check passed
# exit 1  PyPI serves bytes or provenance that do NOT match the release (a finding)
# exit 2  could not measure (nothing served yet, network): says nothing about the release, retry later
# It reads only public things and writes only inside WORKDIR. It never uploads, yanks or deletes anything.
# Checks, each printed as PASS/FAIL:
#   1 the wheel PyPI serves is byte-identical to the wheel in the release's SHA256SUMS (the files that went to PyPI)
#   2 the wheel carries a Sigstore build attestation signed by release.yml of sunglasses-dev/sunglasses (gh attestation verify)
#   3 the commit that attestation names equals the commit the tag v<VERSION> points at (read from git, not from GitHub's UI)
set -u
VERSION=${1:?usage: verify_published.sh VERSION [WORKDIR]}
WORK=${2:-$(mktemp -d)}
REPO=sunglasses-dev/sunglasses
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
mkdir -p "$WORK/wheel" "$WORK/rel" || exit 2
fail=0; step() { echo "$1 $2"; }
python3 -m pip download "sunglasses==$VERSION" --no-deps --only-binary=:all: -d "$WORK/wheel" -q >/dev/null 2>"$WORK/pip.err" || { echo "could not fetch sunglasses==$VERSION from PyPI: $(tail -1 "$WORK/pip.err")"; exit 2; }
WHL=$(ls "$WORK"/wheel/sunglasses-"$VERSION"-*.whl 2>/dev/null | head -1); [ -n "$WHL" ] || { echo "no wheel for $VERSION in the download"; exit 2; }
gh release download "v$VERSION" --repo "$REPO" -p SHA256SUMS -D "$WORK/rel" --clobber >/dev/null 2>"$WORK/gh.err" || { echo "could not read the release's SHA256SUMS: $(tail -1 "$WORK/gh.err")"; exit 2; }
WANT=$(grep -F "$(basename "$WHL")" "$WORK/rel/SHA256SUMS" | cut -d' ' -f1); GOT=$(sha "$WHL")
if [ -n "$WANT" ] && [ "$WANT" = "$GOT" ]; then step PASS "1 wheel bytes = SHA256SUMS entry ($GOT)"; else step FAIL "1 wheel sha $GOT, release lists '${WANT:-nothing}'"; fail=1; fi
VJ=$(gh attestation verify "$WHL" -R "$REPO" --signer-workflow "$REPO/.github/workflows/release.yml" --format json 2>"$WORK/att.err"); rc=$?
if [ $rc -ne 0 ]; then step FAIL "2 attestation did not verify: $(tail -1 "$WORK/att.err")"; fail=1; ATT_SHA=""; else step PASS "2 attestation verifies, signed by release.yml"; ATT_SHA=$(printf '%s' "$VJ" | python3 -I -c "import sys,json; print(json.load(sys.stdin)[0]['verificationResult']['signature']['certificate']['sourceRepositoryDigest'])" 2>/dev/null); fi
TAG_SHA=$(git ls-remote "https://github.com/$REPO" "refs/tags/v$VERSION^{}" | cut -f1)
[ -n "$TAG_SHA" ] || TAG_SHA=$(git ls-remote "https://github.com/$REPO" "refs/tags/v$VERSION" | cut -f1)
[ -n "$TAG_SHA" ] || { echo "could not read tag v$VERSION"; exit 2; }
if [ -n "$ATT_SHA" ] && [ "$ATT_SHA" = "$TAG_SHA" ]; then step PASS "3 attested commit = tag commit ($TAG_SHA)"; else step FAIL "3 attested commit '${ATT_SHA:-none}', tag v$VERSION is $TAG_SHA"; fail=1; fi
[ $fail -eq 0 ] && echo "RESULT: PyPI serves what v$VERSION built" || echo "RESULT: MISMATCH for v$VERSION"
exit $fail
