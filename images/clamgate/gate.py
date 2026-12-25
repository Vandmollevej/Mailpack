"""Starter virusscanneren (ClamAV) kun når en mail skal scannes, og stopper den igen
efter en pause, så den ikke fylder RAM hele døgnet.

Rspamd forbinder til denne port som var det clamd. Første forbindelse efter en pause
starter ClamAV-containeren, venter til den svarer, og sender derefter trafikken videre."""
import http.client
import os
import socket
import threading
import time

DOCKER_SOCK = "/var/run/docker.sock"
CONTAINER = os.environ.get("CLAM_CONTAINER", "mailpack-clamav")
BACKEND = (os.environ.get("CLAM_HOST", "clamav"), 3310)
IDLE = int(os.environ.get("IDLE_SECONDS", "600"))
START_TIMEOUT = int(os.environ.get("START_TIMEOUT", "240"))

lock = threading.Lock()
active = 0
last_use = time.time()
running = False


class DockerConn(http.client.HTTPConnection):
    def __init__(self):
        super().__init__("localhost")

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(DOCKER_SOCK)


def docker(method, path):
    conn = DockerConn()
    try:
        conn.request(method, path)
        resp = conn.getresponse()
        resp.read()
        return resp.status
    finally:
        conn.close()


def ping():
    try:
        with socket.create_connection(BACKEND, timeout=3) as s:
            s.sendall(b"zPING\0")
            return s.recv(16).startswith(b"PONG")
    except OSError:
        return False


def ensure_up():
    global running
    with lock:
        if running and ping():
            return True
        print("starter ClamAV", flush=True)
        docker("POST", "/containers/%s/start" % CONTAINER)
        deadline = time.time() + START_TIMEOUT
        while time.time() < deadline:
            if ping():
                running = True
                print("ClamAV klar", flush=True)
                return True
            time.sleep(1)
        print("ClamAV startede ikke i tide", flush=True)
        return False


def pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle(client):
    global active, last_use
    with lock:
        active += 1
    try:
        if not ensure_up():
            return
        backend = socket.create_connection(BACKEND, timeout=30)
        backend.settimeout(None)
        t = threading.Thread(target=pipe, args=(client, backend), daemon=True)
        t.start()
        pipe(backend, client)
        t.join(timeout=5)
        backend.close()
    except OSError as e:
        print("fejl:", e, flush=True)
    finally:
        client.close()
        with lock:
            active -= 1
            last_use = time.time()


def reaper():
    global running
    while True:
        time.sleep(15)
        with lock:
            idle = time.time() - last_use
            if active == 0 and idle > IDLE:
                if running or docker("GET", "/containers/%s/json" % CONTAINER) == 200:
                    docker("POST", "/containers/%s/stop?t=5" % CONTAINER)
                    if running:
                        print("stopper ClamAV (ro i %ds)" % IDLE, flush=True)
                    running = False


def main():
    threading.Thread(target=reaper, daemon=True).start()
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 3310))
    srv.listen(16)
    print("clamgate lytter paa 3310", flush=True)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle, args=(c,), daemon=True).start()


main()
