#!/bin/sh
set -e
mkdir -p /run/dovecot /var/lib/dovecot
sievec /etc/dovecot/sieve/spam.sieve
exec dovecot -F
