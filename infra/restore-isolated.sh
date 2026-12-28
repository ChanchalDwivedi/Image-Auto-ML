#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
fail() { printf 'restore: %s\n' "$*" >&2; exit 1; }
: "${APP_ENV:?Set APP_ENV to test or development}"
: "${RESTORE_DATABASE_URL:?Set RESTORE_DATABASE_URL to an isolated disposable database}"
: "${BACKUP_FILE:?Set BACKUP_FILE to an encrypted backup file}"
: "${RESTORE_STORAGE_ROOT:?Set RESTORE_STORAGE_ROOT to an empty isolated directory}"
: "${BACKUP_AGE_IDENTITY:?Set BACKUP_AGE_IDENTITY from the approved recovery secret store}"
[[ "$APP_ENV" == test || "$APP_ENV" == development ]] || fail 'only test/development environments are allowed'
[[ "$RESTORE_DATABASE_URL" == postgresql* ]] || fail 'restore target must be PostgreSQL'
db_name="${RESTORE_DATABASE_URL##*/}"
[[ "$db_name" == *_test || "$db_name" == *_restore_test ]] || fail 'database name must end in _test or _restore_test'
[[ -f "$BACKUP_FILE" ]] || fail 'backup file does not exist'
[[ ! -e "$RESTORE_STORAGE_ROOT" || -z "$(find "$RESTORE_STORAGE_ROOT" -mindepth 1 -print -quit)" ]] || fail 'restore storage directory must be empty'
[[ "$RESTORE_STORAGE_ROOT" != / && "${RESTORE_STORAGE_ROOT,,}" != *production* && "${RESTORE_STORAGE_ROOT,,}" != *prod-data* ]] || fail 'restore storage path looks unsafe'
command -v age >/dev/null || fail 'age is required'
command -v pg_restore >/dev/null || fail 'pg_restore is required'
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
age --decrypt --identity "$BACKUP_AGE_IDENTITY" "$BACKUP_FILE" | tar -xf - -C "$work"
( cd "$work" && sha256sum --check SHA256SUMS )
pg_restore --list "$work/database.dump" >/dev/null
# Deliberately requires an empty, disposable target. No --clean or --create.
pg_restore --no-owner --no-acl --exit-on-error --dbname="$RESTORE_DATABASE_URL" "$work/database.dump"
mkdir -p "$RESTORE_STORAGE_ROOT"
tar -xf "$work/storage.tar" -C "$RESTORE_STORAGE_ROOT"
printf 'isolated restore completed to database %s; run application smoke checks and record evidence\n' "$db_name"
