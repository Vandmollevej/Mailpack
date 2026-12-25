#!/bin/sh
# Mailpack: køres som root i DSM Opgaveplanlægger (Bruger-defineret script, bruger root).
# Opret den ved opstart og som daglig opgave. Den kopierer DSM's certifikat til Mailpack, så
# fornyelser følger med. Sæt REDIRECT=yes først når MailPlus er slukket (ved skiftet).
# Sæt dit eget værtsnavn her (eller sæt MAILPACK_HOST i opgavens script):
HOST=${MAILPACK_HOST:-mail.example.com}
# Valgfrit: mønster (regulært udtryk) for et reservecertifikat, fx '\*\.example\.synology\.me':
FALLBACK_SAN=${MAILPACK_FALLBACK_SAN:-}
PARENT=$(echo "${HOST#*.}" | sed 's/\./\\./g')
REDIRECT=yes

PKGVAR=/var/packages/Mailpack/var
CERTS=$PKGVAR/certs/dsm
exec >> /volume1/docker/mailpack-build/root-task.log 2>&1
echo "== $(date)"
[ -d "$PKGVAR" ] || { echo "pakken findes ikke"; exit 0; }

# 1) Certifikat: find det DSM-certifikat, der gælder for værtsnavnet, og kopiér det
SRC=""; FALLBACK=""
for d in /usr/syno/etc/certificate/_archive/*/; do
  [ -f "${d}cert.pem" ] || continue
  san=$(openssl x509 -in "${d}cert.pem" -noout -ext subjectAltName 2>/dev/null | tr -d '\n')
  echo "DSM-certifikat ${d}: $san"
  if echo "$san" | grep -q -E "DNS:($HOST|\*\.$PARENT)([, ]|$)"; then SRC=$d
  elif [ -n "$FALLBACK_SAN" ] && echo "$san" | grep -q -E "DNS:$FALLBACK_SAN"; then FALLBACK=$d; fi
done
[ -z "$SRC" ] && SRC=$FALLBACK
[ -z "$SRC" ] && echo "intet passende DSM-certifikat fundet (selvsigneret bruges)"
if [ -n "$SRC" ]; then
  echo "certifikat valgt: $SRC"
  mkdir -p "$CERTS"
  cp "${SRC}fullchain.pem" "$CERTS/fullchain.pem.new"
  cp "${SRC}privkey.pem" "$CERTS/privkey.pem.new"
  chown -R Mailpack:Mailpack "$CERTS" 2>/dev/null
  chmod 600 "$CERTS/privkey.pem.new"
  if ! cmp -s "$CERTS/fullchain.pem.new" "$CERTS/fullchain.pem"; then
    mv "$CERTS/fullchain.pem.new" "$CERTS/fullchain.pem"
    mv "$CERTS/privkey.pem.new" "$CERTS/privkey.pem"
    # Dovecot og Postfix læser det nye certifikat uden afbrydelse
    [ -f "$PKGVAR/run/dovecot/master.pid" ] && kill -HUP "$(cat "$PKGVAR/run/dovecot/master.pid")" 2>/dev/null
    [ -f "$PKGVAR/spool/postfix/pid/master.pid" ] && kill -HUP "$(cat "$PKGVAR/spool/postfix/pid/master.pid")" 2>/dev/null
  else
    rm -f "$CERTS/fullchain.pem.new" "$CERTS/privkey.pem.new"
  fi
fi

# 2) Standardporte ledes over til Mailpacks høje porte (kun ved skiftet fra MailPlus)
if [ "$REDIRECT" = "yes" ]; then
  for pair in 25:2525 465:4465 587:5587 143:1143 993:9993; do
    from=${pair%%:*}; to=${pair##*:}
    iptables -t nat -C PREROUTING -p tcp --dport "$from" -j REDIRECT --to-ports "$to" 2>/dev/null \
      || iptables -t nat -A PREROUTING -p tcp --dport "$from" -j REDIRECT --to-ports "$to"
  done
fi
exit 0
