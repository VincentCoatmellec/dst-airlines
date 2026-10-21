#!/bin/bash
# Weekly backup of the prod Postgres database, in pg_dump's custom format
# (-Fc): compressed, and restorable table-by-table with pg_restore -t
# <table>, instead of only all-or-nothing like a plain SQL dump.
# Keeps the last 4 weeks of backups on the VM, deletes older ones.
set -euo pipefail

BACKUP_DIR="/home/ubuntu/backups"
DB_USER="admin"
DB_NAME="vols_db"
FILE="$BACKUP_DIR/${DB_NAME}_$(date +%F).dump"

mkdir -p "$BACKUP_DIR"

docker exec postgres_vols pg_dump -U "$DB_USER" -Fc "$DB_NAME" > "$FILE.tmp"
mv "$FILE.tmp" "$FILE"

find "$BACKUP_DIR" -name "${DB_NAME}_*.dump" -mtime +28 -delete
echo "$(date '+%F %T') backup OK: $FILE"
