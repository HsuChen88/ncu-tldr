#!/usr/bin/env bash
# Fetch the current course snapshot and import it. See ADR 0003 and docs/course-sync.md.
#
# Runs on the host next to the NCU-TLDR Compose stack:
#   1. ncu-course-fetcher (one-shot container) scrapes cis.ncu.edu.tw into all.json
#   2. the backend image imports it with `python -m app.cli.course_sync import`
# Every outcome lands in course_sync_runs; failures mail COURSE_SYNC_ALERT_EMAILS.
# Exits non-zero when the fetch or the import failed.
#
# Environment:
#   COMPOSE               required: the Compose command and files of the running stack, e.g.
#                         "docker compose -f docker-compose.yml -f docker-compose.dev.yml"
#   COURSE_SYNC_TRIGGER   scheduled | manual (default manual; the systemd unit sets scheduled)
#   BACKEND_SERVICE       Compose service that runs the backend image (default backend)
#   COURSE_SYNC_WORK_DIR  parent of the per-run scratch directory (default /var/tmp)
#   COURSE_SYNC_LOCK      lock file that keeps two runs from overlapping
set -Eeuo pipefail

# Reviewed upstream commit; bump deliberately.
FETCHER_REF="b39614077dfdca9785208c21427d663039d75552"
FETCHER_IMAGE="ncu-tldr-course-fetcher:${FETCHER_REF:0:12}"

TRIGGER="${COURSE_SYNC_TRIGGER:-manual}"
if [[ -z "${COMPOSE:-}" ]]; then
  printf 'course-sync: set COMPOSE to the Compose command of the running stack\n' >&2
  exit 2
fi
read -r -a COMPOSE_CMD <<<"${COMPOSE}"
BACKEND_SERVICE="${BACKEND_SERVICE:-backend}"
WORK_PARENT="${COURSE_SYNC_WORK_DIR:-/var/tmp}"
LOCK_FILE="${COURSE_SYNC_LOCK:-/tmp/ncu-tldr-course-sync.lock}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}"

log() { printf '%s course-sync: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >&2; }

case "${TRIGGER}" in
  scheduled | manual) ;;
  *) log "COURSE_SYNC_TRIGGER must be scheduled or manual, got '${TRIGGER}'"; exit 2 ;;
esac

if command -v flock >/dev/null 2>&1; then
  exec 9>"${LOCK_FILE}"
  if ! flock -n 9; then
    log "another course sync is running; exiting"
    exit 0
  fi
fi

RUN_DIR="$(mktemp -d "${WORK_PARENT%/}/ncu-tldr-course-sync.XXXXXX")"
trap 'rm -rf "${RUN_DIR}"' EXIT
# The fetcher runs as the image's node user and the backend as nonroot; both need the
# directory, and nothing in it is secret (public course pages).
chmod 0777 "${RUN_DIR}"

backend() {
  "${COMPOSE_CMD[@]}" run --rm --no-deps -T -v "${RUN_DIR}:/snapshots" "${BACKEND_SERVICE}" \
    python -m app.cli.course_sync "$@"
}

if ! docker image inspect "${FETCHER_IMAGE}" >/dev/null 2>&1; then
  log "building ${FETCHER_IMAGE}"
  docker build --build-arg "FETCHER_REF=${FETCHER_REF}" -t "${FETCHER_IMAGE}" -f "${SCRIPT_DIR}/fetcher.Dockerfile" "${SCRIPT_DIR}"
fi

log "fetching (trigger=${TRIGGER})"
fetch_status=0
docker run --rm -v "${RUN_DIR}:/app/data" "${FETCHER_IMAGE}" >"${RUN_DIR}/fetch.log" 2>&1 || fetch_status=$?

if [[ ${fetch_status} -ne 0 || ! -s "${RUN_DIR}/all.json" ]]; then
  log "fetch failed (exit ${fetch_status}); recording and alerting"
  tail -n 20 "${RUN_DIR}/fetch.log" >&2 || true
  backend report-failure --stage fetch --trigger "${TRIGGER}" \
    --message "ncu-course-fetcher exited ${fetch_status} (all.json $([[ -s "${RUN_DIR}/all.json" ]] && echo present || echo missing))" \
    --log-file /snapshots/fetch.log
  exit 1
fi

log "importing"
backend import /snapshots/all.json --trigger "${TRIGGER}"
