FROM alpine:3.21
RUN apk add --no-cache sqlite openssl
COPY mp-init /usr/local/bin/mp-init
COPY mp /usr/local/bin/mp
RUN chmod +x /usr/local/bin/mp-init /usr/local/bin/mp
