#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# Scheduled by the deployment platform. Requires pg_dump, age and AWS CLI v2.
# The credentials in this process must be a dedicated backup identity.
fail() { printf 'backup: %s\n' "$*" >&2; exit 1; }
: "${DATABASE_URL:?DATABASE_URL is required}"
: "${CLASVIORA_STORAGE_ROOT:?CLASVIORA_STORAGE_ROOT is required}"
: "${BACKUP_BUCKET:?BACKUP_BUCKET is required}"
: "${BACKUP_AGE_RECIPIENT:?BACKUP_AGE_RECIPIENT is required}"
: "${APP_ENV:?APP_ENV must be explicitly set}"
[[ "$APP_ENV" == production ]] || fail 'APP_ENV must equal production for scheduled production backups'
[[ "$DATABASE_URL" == postgresql* ]] || fail 'DATABASE_URL must be PostgreSQL'
[[ -d "$CLASVIORA_STORAGE_ROOT" && "$CLASVIORA_STORAGE_ROOT" != / ]] || fail 'storage root must exist and cannot be /'
command -v pg_dump >/dev/null || fail 'pg_dump is required'
command -v age >/dev/null || fail 'age is required'
command -v aws >/dev/null || fail 'AWS CLI v2 is required'

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
host="$(hostname -s | tr -cd 'A-Za-z0-9.-')"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
db="$work/database.dump"
files="$work/storage.tar"
pg_dump --format=custom --no-owner --no-acl --file="$db" "$DATABASE_URL"
pg_restore --list "$db" >/dev/null
tar -C "$CLASVIORA_STORAGE_ROOT" -cf "$files" .
tar -tf "$files" >/dev/null
sha256sum "$db" "$files" > "$work/SHA256SUMS"
( cd "$work" && tar -cf - database.dump storage.tar SHA256SUMS ) | age --encrypt --recipient "$BACKUP_AGE_RECIPIENT" > "$work/backup.tar.age"
age --decrypt --identity "${BACKUP_AGE_IDENTITY:?BACKUP_AGE_IDENTITY is required for verification}" "$work/backup.tar.age" | tar -tf - >/dev/null
aws s3 cp "$work/backup.tar.age" "s3://${BACKUP_BUCKET}/clasviora/${stamp}-${host}.tar.age" \
  --sse aws:kms --sse-kms-key-id "${BACKUP_KMS_KEY_ARN:?BACKUP_KMS_KEY_ARN is required}" \
  --only-show-errors
printf 'backup uploaded: s3://%s/clasviora/%s-%s.tar.age (encrypted; local archive verified)\n' "$BACKUP_BUCKET" "$stamp" "$host"
