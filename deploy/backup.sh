#!/bin/sh
# Saves the whole database once a day, and keeps the newest 14 files.
# The "backup" container runs this. Two commands are for you:
#   backup.sh once            save one now
#   backup.sh restore FILE    replace the database with a backup
set -eu

save() {
  file="/backups/seatplan-$(date +%Y-%m-%d-%H%M%S).dump"
  # Rename only when complete, so a half-written file never looks like a backup.
  if pg_dump --format=custom --file="$file.part"; then
    mv "$file.part" "$file"
    echo "Saved $file"
    ls -1 /backups/seatplan-*.dump | sort -r | tail -n +15 | xargs -r rm --
  else
    rm -f "$file.part"
    echo "BACKUP FAILED" >&2
    return 1
  fi
}

if [ "${1:-}" = once ]; then
  save
  exit
fi
if [ "${1:-}" = restore ]; then
  file="/backups/$(basename "$2")"
  # Fill a new database first. If the file is broken, the old one is still there.
  dropdb --if-exists --force seatplan_new
  createdb seatplan_new
  pg_restore --exit-on-error --dbname=seatplan_new "$file"
  dropdb --force seatplan
  psql --quiet --dbname=postgres --command='ALTER DATABASE seatplan_new RENAME TO seatplan'
  echo "Restored $file"
  exit
fi
trap 'exit 0' TERM INT
while true; do
  # Not after every restart, or many restarts would push out the older backups.
  if [ -z "$(find /backups -name 'seatplan-*.dump' -mmin -1430)" ]; then
    save || true # try again in an hour
  fi
  sleep 3600 &
  wait $!
done
