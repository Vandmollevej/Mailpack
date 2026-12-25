"""Starter virusscanneren (ClamAV) kun når en mail skal scannes, og stopper den igen
efter en pause, så den ikke fylder RAM hele døgnet.

Rspamd forbinder til denne port (3310) som var det clamd. Første forbindelse efter en
pause starter clamd, venter til den svarer, og sender derefter trafikken videre."""
import os
import signal
import socket
import subprocess
import threading
import time

TARGET = os.environ["TARGET"]
VAR = os.environ["VAR"]
LISTEN = ("127.0.0.1", int(os.environ.get("CLAMGATE_PORT", "13311")))
BACKEND = ("127.0.0.1", 13310)
IDLE = int(os.environ.get("CLAM_IDLE_SECONDS", "600"))
START_TIMEOUT = int(os.environ.get("START_TIMEOUT", "240"))
DB_DIR = os.path.join(VAR, "data", "clamav")

lock = threading.Lock()
active = 0
last_use = time.time()
proc = None


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def db_is_stale():
    try:
        files = [f for f in os.listdir(DB_DIR) if f.startswith("daily.c")]
        if not files:
            return True
        newest = max(os.path.getmtime(os.path.join(DB_DIR, f)) for f in files)
        return time.time() - newest > 24 * 3600
    except OSError:
        return True


def ping():
    try:
        with socket.create_connection(BACKEND, timeout=3) as s:
            s.sendall(b"zPING\0")
            return s.recv(16).startswith(b"PONG")
    except OSError:
        return False


def ensure_up():
    global proc
    with lock:
        if proc and proc.poll() is None and ping():
            return True
        if db_is_stale():
            log("opdaterer virusdatabasen")
            subprocess.run([os.path.join(TARGET, "usr/bin/freshclam"), "--config-file",
                            os.path.join(VAR, "etc/clamav/freshclam.conf")], check=False)
        log("starter ClamAV")
        proc = subprocess.Popen([os.path.join(TARGET, "usr/sbin/clamd"), "--config-file",
                                 os.path.join(VAR, "etc/clamav/clamd.conf")])
        deadline = time.time() + START_TIMEOUT
        while time.time() < deadline:
            if proc.poll() is not None:
                log("clamd stoppede uventet")
                return False
            if ping():
                log("ClamAV klar")
                return True
            time.sleep(1)
        log("ClamAV startede ikke i tide")
        return False


def stop_clamd():
    global proc
    if proc and proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        log("stopper ClamAV (ro i %ds)" % IDLE)
    proc = None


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
        log("fejl: %s" % e)
    finally:
        client.close()
        with lock:
            active -= 1
            last_use = time.time()


def reaper():
    while True:
        time.sleep(15)
        with lock:
            if proc and active == 0 and time.time() - last_use > IDLE:
                stop_clamd()


def shutdown(*_):
    with lock:
        stop_clamd()
    os._exit(0)


def main():
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    threading.Thread(target=reaper, daemon=True).start()
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(LISTEN)
    srv.listen(16)
    log("clamgate lytter paa %s:%d" % LISTEN)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle, args=(c,), daemon=True).start()


main()
