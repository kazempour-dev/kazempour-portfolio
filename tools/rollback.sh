#!/usr/bin/env bash
# Put the previous release back online: tools/rollback.sh
# (Code only: if the newer release changed the database, restore the backup made just before it.)
set -euo pipefail
HOST=${DEPLOY_HOST:-root@91.107.148.16}
KEY=${DEPLOY_KEY:-$HOME/.ssh/kazempour_deploy}
ssh -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes "$HOST" 'set -euo pipefail
current=$(readlink -f /srv/kazempour/current)
previous=$(ls -1d /srv/kazempour/releases/*/ | sed "s#/\$##" | sort | grep -B1 -x "$current" | head -1)
[[ -n "$previous" && "$previous" != "$current" ]] || { echo "No older release found."; exit 1; }
ln -sfn "$previous" /srv/kazempour/current.new && mv -T /srv/kazempour/current.new /srv/kazempour/current
systemctl restart kazempour
curl -sf -o /dev/null --retry 15 --retry-all-errors --retry-delay 1 --unix-socket /run/kazempour/gunicorn.sock -H "Host: kazempour.dev" -H "X-Forwarded-Proto: https" http://localhost/
echo "Live again: $previous"'
