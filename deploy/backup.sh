#!/bin/sh
# Күнделікті сақтық көшірме (cron: 0 2 * * * /srv/medqueue/deploy/backup.sh) — NFR-09, US-20
# SQLite-тың онлайн .backup командасы жазу кезінде де тұтас көшірме жасайды.
set -eu
DATA=/srv/medqueue/data/medqueue.db
DEST=/srv/medqueue/backups
REMOTE=${BACKUP_REMOTE:-backup@backup-vps:/srv/medqueue-backups}   # екінші VPS (ҚР)
mkdir -p "$DEST"
STAMP=$(date +%Y%m%d-%H%M)
sqlite3 "$DATA" ".backup '$DEST/medqueue-$STAMP.db'"
gzip "$DEST/medqueue-$STAMP.db"
rsync -a "$DEST/medqueue-$STAMP.db.gz" "$REMOTE/"
find "$DEST" -name 'medqueue-*.db.gz' -mtime +14 -delete     # жергілікті 14 күн
echo "$(date -Iseconds) backup ok medqueue-$STAMP.db.gz"
