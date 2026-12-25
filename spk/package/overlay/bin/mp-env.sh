#!/bin/sh
# Fælles miljø for alle Mailpack-scripts. Kan overstyres til test med TARGET og VAR.
TARGET=${TARGET:-/var/packages/Mailpack/target}
VAR=${VAR:-/var/packages/Mailpack/var}
export TARGET VAR

# Indstillinger (skrives af installationsguiden, kan redigeres)
HOSTNAME_FQDN=mail.example.com
MAIL_DOMAIN=example.com
LISTEN_ADDR=0.0.0.0
PORT_SMTP=2525
PORT_SMTPS=4465
PORT_SUBMISSION=5587
PORT_IMAP=1143
PORT_IMAPS=9993
PORT_WEB=8088
PORT_ADMIN=8089
CLAM_IDLE_SECONDS=600
RELAY_HOST=
RELAY_LOGIN=
RELAY_KEY=
[ -f "$VAR/mailpack.conf" ] && . "$VAR/mailpack.conf"

ME=$(id -un)
MYGROUP=$(id -gn)
MYUID=$(id -u)
MYGID=$(id -g)
export ME MYGROUP MYUID MYGID

ETC=$VAR/etc
RUN=$VAR/run
LOG=$VAR/log
DATA=$VAR/data
MAILDIR_ROOT=${MAILDIR_ROOT:-$VAR/mail}
# Certifikat: DSM's certifikat kopieres hertil af opgaven "Mailpack-certifikat" i
# Opgaveplanlægger (se root-task.sh). Før den har kørt, bruges et selvsigneret.
SELF_CERT=$VAR/certs/fullchain.pem
SELF_KEY=$VAR/certs/privkey.pem
if [ -f "$VAR/certs/dsm/fullchain.pem" ] && [ -f "$VAR/certs/dsm/privkey.pem" ]; then
  CERT_POSTFIX=$VAR/certs/dsm/fullchain.pem; KEY_POSTFIX=$VAR/certs/dsm/privkey.pem
  CERT_DOVECOT=$CERT_POSTFIX; KEY_DOVECOT=$KEY_POSTFIX
else
  CERT_POSTFIX=$SELF_CERT; KEY_POSTFIX=$SELF_KEY
  CERT_DOVECOT=$SELF_CERT; KEY_DOVECOT=$SELF_KEY
fi

PATH=$TARGET/bin:$TARGET/sbin:$TARGET/usr/bin:$TARGET/usr/sbin:$PATH
export PATH
