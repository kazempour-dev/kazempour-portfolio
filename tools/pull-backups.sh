#!/usr/bin/env bash
# Copy the server's nightly backups to this computer (a second place, off the server).
# Run by the systemd user timer kazempour-backups.timer; safe to run by hand.
set -euo pipefail
HOST=${DEPLOY_HOST:-root@91.107.148.16}
KEY=${DEPLOY_KEY:-$HOME/.ssh/kazempour_deploy}
TARGET=${BACKUP_TARGET:-$HOME/kazempour-backups}
install -d -m 700 "$TARGET"
rsync -a --chmod=D700,F600 -e "ssh -i $KEY -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  "$HOST:/srv/kazempour/shared/backups/" "$TARGET/"
# Check the newest database dump is complete, then keep 60 days here.
newest=$(ls -t "$TARGET"/database-*.dump | head -1)
[[ $(head -c 5 "$newest") == "PGDMP" ]] || { echo "Newest dump looks broken: $newest"; exit 1; }
find "$TARGET" -name 'database-*.dump' -mtime +60 -delete
find "$TARGET" -name 'media-*.tar.gz' -mtime +60 -delete
echo "$(date -Is) ok: $newest" >> "$TARGET/pull.log"
