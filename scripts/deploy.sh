#!/bin/bash
# Deploys one commit of main on the prod VM, with images already built by
# GitHub Actions and pushed to the GitHub registry (ghcr.io): nothing is
# built here, the VM only downloads the images and restarts.
#
#   ./scripts/deploy.sh <registry> <commit sha>
#   e.g. ./scripts/deploy.sh ghcr.io/vince-coat 1337b9c...(40 characters)
#
# Run by the "Deploy" GitHub Action (.github/workflows/deploy.yml) over
# SSH. The deploy key is restricted to this script on the VM: SSH then
# passes the arguments in $SSH_ORIGINAL_COMMAND, and the Action sends a
# short-lived registry token on stdin (only valid while the Action runs).
#
# Steps: download the images (nothing changes if that fails), backup,
# move the code to that commit, swap the images, restart api + ui, check
# that the API answers.
#
# What it never does: dbt run, training, moving the "champion" alias,
# touching MLflow or Postgres, or `docker compose down`. Those stay manual.
#
# The jobs service (cron) uses the same image as the API, so this also
# updates the code the cron jobs run.
#
# Everything is inside main(), called on the last line: bash reads a
# script as it runs it, and the deploy may rewrite this very file. Bash
# reads a whole function before running it, so the steps can't change
# halfway through.
set -euo pipefail

REPO_DIR="/home/ubuntu/dst-airlines"
HEALTH_URL="http://127.0.0.1:8000/health"
# Local names used by docker-compose.yml (api + jobs, and ui).
APP_IMAGE="dst_airlines_app"
UI_IMAGE="dst_airlines_ui"
# Cron jobs (scripts/crontab.txt) run between 5:00 and 8:00: don't restart
# anything under their feet.
CRON_WINDOW_START=5
CRON_WINDOW_END=8

log() { echo "$(date '+%F %T') $*"; }
stop() { log "STOP: $*"; exit 1; }

main() {
    local registry sha token=""
    if [[ -n "${SSH_ORIGINAL_COMMAND:-}" ]]; then
        read -r registry sha <<< "$SSH_ORIGINAL_COMMAND"
    else
        registry="${1:-}"
        sha="${2:-}"
    fi
    # Strict format checks: these come from outside, never trust them.
    [[ "$registry" =~ ^ghcr\.io/[a-z0-9-]+$ ]] || stop "registry must look like ghcr.io/<owner>, got '$registry'."
    [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || stop "expected a full commit sha (40 characters), got '$sha'."
    # Registry token on stdin when run by the Action (not from a terminal).
    if [[ ! -t 0 ]]; then
        read -r token || true
    fi

    cd "$REPO_DIR"

    # --- Safety checks: stop before touching anything ---
    local hour
    hour=$((10#$(date +%H)))
    if (( hour >= CRON_WINDOW_START && hour < CRON_WINDOW_END )); then
        stop "cron jobs run between ${CRON_WINDOW_START}h and ${CRON_WINDOW_END}h, deploy later."
    fi
    [[ "$(git rev-parse --abbrev-ref HEAD)" == "main" ]] || stop "the VM is not on the main branch."
    [[ -z "$(git status --porcelain --untracked-files=no)" ]] \
        || stop "files were edited by hand on the VM (git status), sort them out first."
    git fetch origin main
    git merge-base --is-ancestor "$sha" origin/main || stop "$sha is not a commit of main."

    # --- Download the images. Nothing has changed yet if this fails ---
    log "Download the images of $sha"
    (
        # Throwaway Docker config: the registry token is never saved on the VM.
        DOCKER_CONFIG="$(mktemp -d)"
        export DOCKER_CONFIG
        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
        if [[ -n "$token" ]]; then
            echo "$token" | docker login ghcr.io -u deploy --password-stdin
        fi
        docker pull "$registry/dst-airlines-app:$sha"
        docker pull "$registry/dst-airlines-ui:$sha"
    )

    # --- Deploy ---
    log "Backup of the database"
    ./scripts/backup_db.sh

    log "Code before: $(git log --oneline -1)"
    git merge --ff-only "$sha"
    log "Code after:  $(git log --oneline -1)"

    # Give the downloaded images the names docker-compose.yml uses.
    docker tag "$registry/dst-airlines-app:$sha" "$APP_IMAGE"
    docker tag "$registry/dst-airlines-ui:$sha" "$UI_IMAGE"

    log "Restart api + ui"
    docker compose up -d --no-build api ui

    # --- Check: the API loads the models at startup, give it a minute ---
    for attempt in $(seq 1 12); do
        if curl -fsS "$HEALTH_URL"; then
            echo
            log "Deploy OK: $sha"
            exit 0
        fi
        log "API not ready yet (attempt $attempt/12)"
        sleep 5
    done
    stop "the API doesn't answer. Check: docker compose logs --tail 50 api"
}

main "$@"
