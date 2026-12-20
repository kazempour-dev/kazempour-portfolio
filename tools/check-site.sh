#!/usr/bin/env bash
# Warn on this computer's desktop when kazempour.dev is down or its certificate is about to expire.
# Run by the systemd user timer kazempour-check.timer.
SITE=${SITE:-https://kazempour.dev}
warn(){ echo "$1"; command -v notify-send >/dev/null && notify-send -u critical "kazempour.dev" "$1"; exit 1; }
code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 20 --retry 2 --retry-delay 10 "$SITE/") || code=000
[[ "$code" == 200 ]] || warn "The site answers $code instead of 200."
expiry=$(echo | openssl s_client -servername kazempour.dev -connect kazempour.dev:443 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
if [[ -n "$expiry" ]]; then
  days=$(( ($(date -d "$expiry" +%s) - $(date +%s)) / 86400 ))
  (( days >= 14 )) || warn "The HTTPS certificate expires in $days days (Caddy normally renews it at 30)."
fi
echo "ok $code"
