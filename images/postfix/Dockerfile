FROM alpine:3.21
RUN apk add --no-cache postfix postfix-sqlite postfix-pcre tini ca-certificates cyrus-sasl cyrus-sasl-login
COPY main.cf master.cf /etc/postfix/
COPY sqlite-domains.cf sqlite-mailbox.cf sqlite-alias.cf /etc/postfix/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && chmod 644 /etc/postfix/*.cf
EXPOSE 25 465 587
ENTRYPOINT ["/sbin/tini", "--", "/entrypoint.sh"]
