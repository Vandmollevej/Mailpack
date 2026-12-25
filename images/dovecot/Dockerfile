FROM alpine:3.21
RUN apk add --no-cache dovecot dovecot-lmtpd dovecot-sqlite dovecot-fts-flatcurve \
      dovecot-pigeonhole-plugin tini ca-certificates \
 && addgroup -g 5000 vmail \
 && adduser -D -u 5000 -G vmail -h /srv/mail -s /sbin/nologin vmail \
 && rm -rf /etc/dovecot/conf.d
COPY dovecot.conf dovecot-sql.conf.ext /etc/dovecot/
COPY sieve/ /etc/dovecot/sieve/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 143 993 24
ENTRYPOINT ["/sbin/tini", "--", "/entrypoint.sh"]
