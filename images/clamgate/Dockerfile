FROM alpine:3.21
RUN apk add --no-cache python3 tini
COPY gate.py /gate.py
EXPOSE 3310
ENTRYPOINT ["/sbin/tini", "--", "python3", "-u", "/gate.py"]
