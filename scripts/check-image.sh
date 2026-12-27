#!/usr/bin/env bash
# Checks a built image: it starts without AWS and without keys, checks a made-up document, runs the
# tour, is not root, and holds nothing it must not. It starts the image twice: as on a laptop, and as
# online: a read-only filesystem except for a /tmp of 256 MB, 1 GB of memory and half a processor.
#
#   scripts/check-image.sh IMAGE
#
# Needs docker, curl and the usual Linux tools. It removes the containers it starts.
set -euo pipefail

if [ $# -ne 1 ]; then
    echo "Usage: $0 IMAGE" >&2
    exit 2
fi
image=$1
repository=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
document=$repository/backend/data/synthetic/dev/engagement_letter_19.docx
container=docqa-check-$$
readonly_container=$container-readonly
listing=$(mktemp)

cleanup() {
    status=$?
    if [ "$status" -ne 0 ]; then
        for name in "$container" "$readonly_container"; do
            if docker inspect "$name" >/dev/null 2>&1; then
                echo "The last lines of $name:" >&2
                docker logs --tail 50 "$name" >&2 || true
            fi
        done
    fi
    docker rm --force --volumes "$container" "$readonly_container" >/dev/null 2>&1 || true
    rm -f "$listing"
}
trap cleanup EXIT

fail() {
    echo "FAILED: $*" >&2
    exit 1
}

request() {
    curl --silent --show-error --fail --max-time 30 "$@"
}

# The value of a text field in a one-line JSON answer.
field() {
    sed -n "s/.*\"$1\":\"\([^\"]*\)\".*/\1/p"
}

wait_until_ready() {
    local answer state
    for _ in $(seq 180); do
        answer=$(request "$url/runs/$1/status")
        state=$(echo "$answer" | field state)
        case $state in
            ready) return 0 ;;
            checking) sleep 1 ;;
            *) fail "the check ended as: $answer" ;;
        esac
    done
    fail "the check was not ready in time"
}

# Starts a created container, and waits until it answers. Sets url.
start() {
    docker start "$1" >/dev/null
    url=http://$(docker port "$1" 8000/tcp | head -n 1)
    for attempt in $(seq 180); do
        if curl --silent --fail --max-time 5 "$url/health" >/dev/null 2>&1; then
            return 0
        fi
        [ "$(docker inspect --format '{{.State.Running}}' "$1")" = true ] || fail "the container stopped"
        sleep 1
    done
    fail "/health did not answer"
}

# The page, the tour and a check of a made-up document, at url.
use_the_app() {
    local page script run_id
    echo "Opening the page"
    page=$(request "$url/")
    echo "$page" | grep -q 'id="root"' || fail "/ is not the web page"
    script=$(echo "$page" | grep -o '/assets/[^"]*\.js' | head -n 1)
    [ -n "$script" ] || fail "the page names no script"
    request --output /dev/null "$url$script"

    echo "Running the tour"
    run_id=$(request --request POST "$url/sample" | field run_id)
    [ -n "$run_id" ] || fail "/sample gave no run ID"
    wait_until_ready "$run_id"
    request "$url/runs/$run_id/review" | grep -q '"findings":\[{' || fail "the tour has no findings"

    echo "Checking a made-up document"
    run_id=$(request --form "file=@$document" --form document_type=us --form font=arial_10 "$url/check" | field run_id)
    [ -n "$run_id" ] || fail "/check gave no run ID"
    wait_until_ready "$run_id"
    request --output /dev/null "$url/runs/$run_id/review"
}

# Created but not started, so the listing shows the image as it is.
# Docker picks a free port of this computer. Only this computer can reach it.
docker create --name "$container" --publish 127.0.0.1::8000 "$image" >/dev/null

echo "Looking for files that must not be in the image"
docker export "$container" | tar -t >"$listing"
grep -q '^app/backend/src/docqa/api\.py$' "$listing" || fail "the listing of the image has no app"
forbidden='(^|/)(\.env[^/]*|\.git|node_modules)(/|$)'
forbidden+='|\.db(-[a-z]+)?$'
forbidden+='|^(app|data)/(.*/)?(uploads|checking|logs|eval|tests)(/|$)'
forbidden+='|(site-packages|dist-packages)/_?(pytest|moto|ruff)([-./]|$)'
forbidden+='|(^|/)bin/(pytest|py\.test|ruff|moto_server)$'
if grep -E "$forbidden" "$listing"; then
    fail "the image holds the files above"
fi
if docker image inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$image" \
    | grep -E '^(ANTHROPIC_API_KEY|LANGFUSE_PUBLIC_KEY|LANGFUSE_SECRET_KEY|DOCQA_ACCESS_CODE|AWS_[A-Z_]*)=' \
    | cut -d= -f1 | grep .; then
    fail "the image sets the variables above"
fi

echo "Starting the image"
start "$container"

echo "Checking the user and the main process"
user=$(docker exec "$container" id -u)
[ "$user" != 0 ] || fail "the app runs as root"
# shellcheck disable=SC2016  # read inside the container
main_user=$(docker exec "$container" sh -c 'awk "/^Uid:/ {print \$2}" /proc/1/status')
[ "$main_user" != 0 ] || fail "the main process is root"
docker exec "$container" cat /proc/1/cmdline | tr '\0' ' ' | grep -q 'uvicorn docqa\.api:app' \
    || fail "uvicorn is not the main process"

use_the_app

echo "Looking for writes outside /data and /tmp"
# docker diff also names the parent folders of what changed.
if docker diff "$container" | grep -vE '^[ACD] /(data|tmp)(/|$)'; then
    fail "the app changed the files above"
fi

echo "Stopping"
docker stop --time 30 "$container" >/dev/null
exit_code=$(docker inspect --format '{{.State.ExitCode}}' "$container")
[ "$exit_code" = 0 ] || fail "the app did not stop cleanly (exit code $exit_code)"

echo "Starting the image with a read-only filesystem"
docker create --name "$readonly_container" --publish 127.0.0.1::8000 \
    --read-only --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m --memory 1g --cpus 0.5 \
    --env DOCQA_DB_PATH=/tmp/docqa.db --env DOCQA_LOG_DIR=/tmp/logs \
    "$image" >/dev/null
start "$readonly_container"
use_the_app

echo "OK: $image passed"
