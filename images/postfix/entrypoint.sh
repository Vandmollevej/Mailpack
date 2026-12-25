#!/bin/sh
set -e
postconf -e "myhostname=${MAIL_HOSTNAME}" "mydomain=${MAIL_DOMAIN}"

# Udgående mail via Brevo SMTP-relay (aktiveres når nøglen er sat i .env)
if [ -n "${BREVO_SMTP_KEY}" ] && [ -n "${BREVO_SMTP_LOGIN}" ]; then
  RELAY="[${BREVO_SMTP_HOST:-smtp-relay.brevo.com}]:${BREVO_SMTP_PORT:-587}"
  umask 077
  printf '%s %s:%s\n' "${RELAY}" "${BREVO_SMTP_LOGIN}" "${BREVO_SMTP_KEY}" > /etc/postfix/sasl_passwd
  postmap lmdb:/etc/postfix/sasl_passwd
  postconf -e "relayhost=${RELAY}" \
    "smtp_sasl_auth_enable=yes" \
    "smtp_sasl_password_maps=lmdb:/etc/postfix/sasl_passwd" \
    "smtp_sasl_security_options=noanonymous" \
    "smtp_tls_security_level=encrypt" \
    "smtp_tls_note_starttls_offer=yes"
else
  postconf -e "relayhost=" "smtp_sasl_auth_enable=no"
fi

postfix set-permissions >/dev/null 2>&1 || true
exec postfix start-fg
