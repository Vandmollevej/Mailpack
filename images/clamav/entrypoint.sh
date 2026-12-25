#!/bin/sh
set -e
mkdir -p /var/lib/clamav /run/clamav
chown clamav:clamav /var/lib/clamav /run/clamav
# Hent virusdatabasen første gang, og opdater hvis den er over 24 timer gammel
if ! ls /var/lib/clamav/daily.c* >/dev/null 2>&1 || [ -n "$(find /var/lib/clamav -name 'daily.c*' -mmin +1440 2>/dev/null)" ]; then
  freshclam --foreground --stdout || echo "freshclam fejlede - bruger eksisterende database"
fi
exec clamd --foreground
