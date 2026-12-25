"""Mailpack API til oprettelse af postkasser (bruges af en ekstern administrationsklient).

Kun forbindelser fra godkendte IP-adresser (api.json -> allowed_ips) med et gyldigt Bearer-token (api.json -> token_sha256)
får svar; alt andet afvises uden forklaring (404). Filen ligger i VAR/etc/api.json og oprettes med `mp api-token`:

    {"token_sha256": "<sha256 af tokenet som hex>", "allowed_ips": ["192.0.2.10", "10.0.0.0/24"]}

Endpoints (JSON):
    GET    /api/v1/mailboxes/<email>             -> {"email", "active"} eller 404
    POST   /api/v1/mailboxes                     {"email", "password"}   -> 201, 409 hvis den findes, 422 ved ugyldige data
    POST   /api/v1/mailboxes/<email>/password    {"password"}            -> 200
    DELETE /api/v1/mailboxes/<email>             -> 200
"""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import time
from urllib.parse import unquote

import mplib

CONFIG = os.path.join(mplib.VAR, "etc", "api.json")
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MIN_PASSWORD = 8
failures = {}  # ip -> (antal, sidste forsøg)


def _config():
    try:
        with open(CONFIG) as f:
            data = json.load(f)
        return str(data.get("token_sha256", "")).lower(), [str(x) for x in data.get("allowed_ips", [])]
    except (OSError, ValueError):
        return "", []


def ip_allowed(ip, allowed):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for entry in allowed:
        try:
            if "/" in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


def authorized(handler):
    """Sand, hvis forbindelsen kommer fra en godkendt IP og har det rigtige token."""
    token_hash, allowed = _config()
    ip = handler.client_address[0]
    if not token_hash or not allowed or not ip_allowed(ip, allowed):
        return False
    cnt, last = failures.get(ip, (0, 0))
    if cnt >= 10 and time.time() - last < 300:
        return False
    header = handler.headers.get("Authorization", "")
    supplied = header[7:].strip() if header.lower().startswith("bearer ") else ""
    ok = bool(supplied) and hmac.compare_digest(hashlib.sha256(supplied.encode()).hexdigest(), token_hash)
    if ok:
        failures.pop(ip, None)
    else:
        failures[ip] = (cnt + 1, time.time())
    return ok


def _reply(handler, code, payload):
    handler.send(code, json.dumps(payload), "application/json")


def handle(handler, method):
    """Returnerer True, hvis forespørgslen var til API'et (og er besvaret)."""
    path = handler.path.split("?")[0]
    if not path.startswith("/api/v1/"):
        return False
    if not authorized(handler):
        handler.send(404, "")  # ingen forklaring til uvedkommende
        return True
    parts = [unquote(p) for p in path[len("/api/v1/"):].split("/") if p]  # klienten sender @ som %40
    body = {}
    if method == "POST":
        n = int(handler.headers.get("Content-Length") or 0)
        try:
            body = json.loads(handler.rfile.read(min(n, 65536)).decode() or "{}")
        except ValueError:
            return _reply(handler, 400, {"error": "invalid_json"}) or True
    db = mplib.connect()
    try:
        if parts[:1] == ["mailboxes"]:
            if method == "POST" and len(parts) == 1:
                email = str(body.get("email", "")).strip().lower()
                password = str(body.get("password", ""))
                if not EMAIL.match(email) or len(password) < MIN_PASSWORD:
                    return _reply(handler, 422, {"error": "invalid_email_or_password"}) or True
                if not db.execute("SELECT 1 FROM domains WHERE domain=?", (email.split("@")[1],)).fetchone():
                    return _reply(handler, 422, {"error": "unknown_domain"}) or True
                if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                    return _reply(handler, 409, {"error": "exists"}) or True
                db.execute("INSERT INTO users(email,password) VALUES(?,?)", (email, mplib.hash_password(password)))
                db.commit()
                mplib.write_maps(db)
                return _reply(handler, 201, {"email": email}) or True
            if len(parts) >= 2:
                email = parts[1].strip().lower()
                row = db.execute("SELECT active FROM users WHERE email=?", (email,)).fetchone()
                if method == "GET" and len(parts) == 2:
                    if not row:
                        return _reply(handler, 404, {"error": "not_found"}) or True
                    return _reply(handler, 200, {"email": email, "active": bool(row[0])}) or True
                if method == "POST" and len(parts) == 3 and parts[2] == "password":
                    password = str(body.get("password", ""))
                    if not row:
                        return _reply(handler, 404, {"error": "not_found"}) or True
                    if len(password) < MIN_PASSWORD:
                        return _reply(handler, 422, {"error": "password_too_short"}) or True
                    db.execute("UPDATE users SET password=? WHERE email=?", (mplib.hash_password(password), email))
                    db.commit()
                    return _reply(handler, 200, {"email": email}) or True
                if method == "DELETE" and len(parts) == 2:
                    if not row:
                        return _reply(handler, 404, {"error": "not_found"}) or True
                    for table in ("users", "admins", "passkeys", "totp"):
                        db.execute("DELETE FROM %s WHERE email=?" % table, (email,))
                    db.commit()
                    mplib.write_maps(db)
                    return _reply(handler, 200, {"email": email}) or True
        return _reply(handler, 404, {"error": "unknown_endpoint"}) or True
    finally:
        db.close()
