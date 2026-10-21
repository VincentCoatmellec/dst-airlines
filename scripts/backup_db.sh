#!/bin/bash
# Weekly backup of the prod Postgres database, in pg_dump's custom format
# (-Fc): compressed, and restorable table-by-table with pg_restore -t
# <table>, instead of only all-or-nothing like a plain SQL dump.
# Keeps the last 4 weeks of backups on the VM, deletes older ones.
set -euo pipefail

BACKUP_DIR="/home/ubuntu/backups"
mkdir -p "$BACKUP_DIR"

docker exec postgres_vols pg_dump -U postgres -Fc vols_db \
    > "$BACKUP_DIR/vols_db_$(date +%F).dump"

find "$BACKUP_DIR" -name "vols_db_*.dump" -mtime +28 -delete
