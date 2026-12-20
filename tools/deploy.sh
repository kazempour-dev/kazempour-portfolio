#!/usr/bin/env bash
# Publish this folder to kazempour.dev in one command:
#   tools/deploy.sh            (the working tree must be committed)
#   tools/deploy.sh --force    (publish uncommitted changes anyway)
# Steps: local tests -> server backup -> upload to a new release folder -> tests on the server ->
# migrate + collectstatic -> switch the "current" link -> health check -> automatic rollback on failure.
set -euo pipefail
cd "$(dirname "$0")/.."

HOST=${DEPLOY_HOST:-root@91.107.148.16}
KEY=${DEPLOY_KEY:-$HOME/.ssh/kazempour_deploy}
SITE=${DEPLOY_SITE:-https://kazempour.dev}
SSH_OPTIONS=(-i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes)
FILES=(config portfolio templates static locale tools README.md .env.example .gitignore requirements.txt manage.py)

if [[ "${1:-}" != "--force" ]] && [[ -n "$(git status --porcelain 2>/dev/null)" ]]; then
  echo "Uncommitted changes. Commit them first (git add -A && git commit) or run: tools/deploy.sh --force"; exit 1
fi
REVISION=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
RELEASE=$(date +%Y%m%d-%H%M%S)
R=/srv/kazempour/releases/$RELEASE

echo "== 1/5 local tests"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python manage.py test portfolio -v 0

echo "== 2/5 server backup and upload ($RELEASE, revision $REVISION)"
ssh "${SSH_OPTIONS[@]}" "$HOST" "set -e; test ! -e $R; install -d -o portfolio -g portfolio -m 750 $R; setfacl -m u:caddy:--x $R
  systemctl start kazempour-backup.service
  cd /srv/kazempour/shared/backups; d=\$(ls -t database-*.dump | head -1); test -n \"\$(find \$d -mmin -5)\"; pg_restore -l \$d >/dev/null
  echo \"backup \$d ok\""
rsync -rc --chmod=D755,F644 --exclude __pycache__ -e "ssh ${SSH_OPTIONS[*]}" "${FILES[@]}" "$HOST:$R/"

echo "== 3/5 tests, migrations and static files on the server"
ssh "${SSH_OPTIONS[@]}" "$HOST" "R=$R REVISION=$REVISION bash -s" <<'REMOTE'
set -uo pipefail
echo "$REVISION" > "$R/REVISION"
chown -R portfolio:portfolio "$R"
app(){ sudo -u portfolio env PYTHONDONTWRITEBYTECODE=1 bash -euo pipefail -c "cd $R; set -a; . /etc/kazempour/kazempour.env; set +a; PY=/srv/kazempour/venv/bin/python; $1"; }
OLD=$(readlink -f /srv/kazempour/current)
sudo -u portfolio env PYTHONDONTWRITEBYTECODE=1 bash -c "cd $R && /srv/kazempour/venv/bin/python manage.py test portfolio -v 0" || { echo "STOP: tests failed on the server; the live site is unchanged"; exit 1; }
sudo -u portfolio rm -f "$R/db.sqlite3"
sudo -u portfolio ln -s /srv/kazempour/shared/media "$R/media"
sudo -u portfolio mkdir "$R/staticfiles" && setfacl -m u:caddy:r-x,d:u:caddy:r-x "$R/staticfiles"
app '$PY manage.py check --deploy --fail-level WARNING; $PY manage.py migrate --noinput | tail -2; $PY manage.py collectstatic --noinput | tail -1' || { echo "STOP: the live site is unchanged"; exit 1; }

echo "== 4/5 switch"
point(){ ln -sfn "$1" /srv/kazempour/current.new && mv -T /srv/kazempour/current.new /srv/kazempour/current && systemctl restart kazempour; }
alive(){ curl -sf -o /dev/null --retry 15 --retry-all-errors --retry-delay 1 --max-time 10 --unix-socket /run/kazempour/gunicorn.sock -H 'Host: kazempour.dev' -H 'X-Forwarded-Proto: https' http://localhost/ && systemctl is-active --quiet kazempour; }
point "$R"
if ! alive; then
  journalctl -u kazempour -n 30 --no-pager
  point "$OLD"; alive && echo "ROLLED BACK to $OLD"; exit 1
fi
echo "live: $(readlink -f /srv/kazempour/current) (previous: $OLD)"
# Keep the five newest releases; never the live one.
ls -1d /srv/kazempour/releases/*/ | sort | head -n -5 | while read -r old; do [[ "$(readlink -f /srv/kazempour/current)/" == "$old" ]] || rm -rf "$old"; done
REMOTE

echo "== 5/5 public check"
for path in / /en/ /fa/ /de/ /about/ /projects/ /contact/ /robots.txt /sitemap.xml; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$SITE$path"); echo "$code $path"; [[ "$code" == 200 ]] || { echo "WARNING: $path answered $code"; exit 1; }
done
echo "Published $RELEASE."
