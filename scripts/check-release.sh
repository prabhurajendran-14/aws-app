#!/usr/bin/env bash
# Checks a release from outside, as a visitor would reach it: the right version answers, the page opens, and nobody
# gets further without the access code. It sends no code, and it changes nothing.
#
#   scripts/check-release.sh ADDRESS COMMIT
set -euo pipefail

if [ $# -ne 2 ]; then
    echo "Usage: $0 ADDRESS COMMIT" >&2
    exit 2
fi
address=${1%/}
commit=$2
tries=${TRIES:-30} # 10 seconds apart, so 5 minutes

fail() {
    echo "FAILED: $*" >&2
    exit 1
}

# The status code of an answer. 000 when there is none.
status_of() {
    curl --silent --output /dev/null --max-time 15 --write-out '%{http_code}' "$address$1" || true
}

echo "Waiting for the new version"
version=
for try in $(seq "$tries"); do
    version=$(curl --silent --max-time 15 "$address/health" | sed -n 's/.*"version":"\([^"]*\)".*/\1/p' || true)
    [ "$version" != "$commit" ] || break
    [ "$try" = "$tries" ] || sleep 10
done
# After a failed release ECS goes back, and the version before it answers here.
[ "$version" = "$commit" ] || fail "/health says version '${version:-none}', not '$commit'"

echo "Opening the page"
status=$(status_of /)
[ "$status" = 200 ] || fail "the page answers $status, not 200"

echo "Asking for data without the access code"
closed=/runs/00000000-0000-0000-0000-000000000000/review # no such document, but the code is asked for first
status=$(status_of "$closed")
[ "$status" = 401 ] || fail "$closed answers $status without the code, not 401"

echo "OK: version $commit is live and asks for the access code"
