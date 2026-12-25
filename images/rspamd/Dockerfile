FROM alpine:3.21
RUN apk add --no-cache rspamd rspamd-proxy rspamd-controller tini ca-certificates \
 && mkdir -p /run/rspamd /var/lib/rspamd && chown rspamd:rspamd /run/rspamd /var/lib/rspamd
COPY local.d/ /etc/rspamd/local.d/
EXPOSE 11332
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["rspamd", "-f", "-u", "rspamd", "-g", "rspamd"]
