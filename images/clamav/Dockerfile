FROM alpine:3.21
RUN apk add --no-cache clamav clamav-daemon freshclam tini ca-certificates
COPY clamd.conf /etc/clamav/clamd.conf
COPY freshclam.conf /etc/clamav/freshclam.conf
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 3310
ENTRYPOINT ["/sbin/tini", "--", "/entrypoint.sh"]
