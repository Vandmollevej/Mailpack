"""Fælles funktioner for Mailpack-administration (bruges af kommandoen `mp` og administrationssiden)."""
import hmac
import os
import re
import sqlite3

TARGET = os.environ.get("TARGET", "/var/packages/Mailpack/target")
VAR = os.environ.get("VAR", "/var/packages/Mailpack/var")
DB = os.path.join(VAR, "data", "mailpack.sqlite")
ETC = os.path.join(VAR, "etc", "postfix")
PREFIX = "{SHA512-CRYPT}"


def connect():
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS admins(email TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE IF NOT EXISTS passkeys(id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL, "
               "public_key TEXT NOT NULL, sign_count INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, last_used INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS totp(email TEXT PRIMARY KEY, secret TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, "
               "last_step INTEGER NOT NULL DEFAULT 0, created INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS totp_fail(email TEXT NOT NULL, ts INTEGER NOT NULL)")
    # Udgående SMTP-konti: én konto kan bruges af flere afsendere (en mailadresse eller @domæne)
    db.execute("CREATE TABLE IF NOT EXISTS smtp_accounts(name TEXT PRIMARY KEY, host TEXT NOT NULL, port INTEGER NOT NULL, "
               "login TEXT NOT NULL, password TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS smtp_senders(sender TEXT PRIMARY KEY, account TEXT NOT NULL)")
    return db


EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
DOMAIN = re.compile(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
HOST = re.compile(r"^[A-Za-z0-9.-]+$")


def save_smtp_account(db, name, host, port, login, password):
    """Opretter eller opdaterer en udgående SMTP-konto (samme navn = opdatering)."""
    name, host, login = name.strip(), host.strip().strip("[]").lower(), login.strip()
    if not name or any(ch in name for ch in "\r\n"):
        raise ValueError("Kontoen skal have et navn")
    if not HOST.match(host):
        raise ValueError("Ugyldig SMTP-server")
    try:
        port = int(str(port).strip() or 587)
    except ValueError:
        raise ValueError("Ugyldig port")
    if not 1 <= port <= 65535:
        raise ValueError("Ugyldig port")
    if not login or ":" in login or any(ch.isspace() for ch in login):
        raise ValueError("Ugyldigt brugernavn")
    if not password or any(ch in password for ch in "\r\n"):
        raise ValueError("Adgangskoden mangler")
    db.execute("INSERT OR REPLACE INTO smtp_accounts(name,host,port,login,password) VALUES(?,?,?,?,?)",
               (name, host, port, login, password))


def del_smtp_account(db, name):
    db.execute("DELETE FROM smtp_senders WHERE account=?", (name,))
    db.execute("DELETE FROM smtp_accounts WHERE name=?", (name,))


def save_smtp_sender(db, sender, account):
    """Lader en afsender (navn@domæne.dk eller @domæne.dk) sende via en SMTP-konto."""
    sender = sender.strip().lower()
    if not (EMAIL.match(sender) or (sender.startswith("@") and DOMAIN.match(sender[1:]))):
        raise ValueError("Afsender skal være en mailadresse eller @domæne")
    if not db.execute("SELECT 1 FROM smtp_accounts WHERE name=?", (account,)).fetchone():
        raise ValueError("SMTP-kontoen findes ikke")
    db.execute("INSERT OR REPLACE INTO smtp_senders(sender,account) VALUES(?,?)", (sender, account))


def hash_password(pw):
    import crypt
    return PREFIX + crypt.crypt(pw, crypt.mksalt(crypt.METHOD_SHA512))


def check_password(pw, stored):
    import crypt
    if not stored or not stored.startswith(PREFIX):
        return False
    h = stored[len(PREFIX):]
    return hmac.compare_digest(crypt.crypt(pw, h), h)


def write_maps(db):
    """Skriver Postfix' opslagsfiler (domæner, postkasser, aliaser) ud fra databasen
    og beder Postfix om at læse dem igen."""
    os.makedirs(ETC, exist_ok=True)
    domains = [d for (d,) in db.execute("SELECT domain FROM domains ORDER BY domain")]
    users = [e for (e,) in db.execute("SELECT email FROM users WHERE active=1 ORDER BY email")]
    aliases = {}
    for s, d in db.execute("SELECT source, destination FROM aliases ORDER BY source, destination"):
        aliases.setdefault(s, []).append(d)
    files = {
        "vdomains": "".join("%s OK\n" % d for d in domains),
        "vmailbox": "".join("%s OK\n" % u for u in users),
        "sender_login": "".join("%s %s\n" % (u, u) for u in users),
        "valias": "".join("%s %s\n" % (s, ", ".join(t)) for s, t in aliases.items()),
    }
    # Udgående SMTP pr. afsender: transport (port 465 = TLS fra start, ellers STARTTLS) og login.
    # Afsendere uden egen konto sender som før (standardrelay eller direkte).
    transport, passwd = [], []
    for sender, host, port, login, pw in db.execute(
            "SELECT s.sender, a.host, a.port, a.login, a.password FROM smtp_senders s "
            "JOIN smtp_accounts a ON a.name = s.account ORDER BY s.sender"):
        transport.append("%s %s:[%s]:%d\n" % (sender, "mprelaywrap" if port == 465 else "mprelay", host, port))
        passwd.append("%s %s:%s\n" % (sender, login, pw))
    files["sender_transport"] = "".join(transport)
    try:
        with open(os.path.join(ETC, "sasl_passwd.default")) as f:
            passwd.append(f.read())
    except OSError:
        pass
    files["sasl_passwd"] = "".join(passwd)
    for name, content in files.items():
        path = os.path.join(ETC, name)
        fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if name == "sasl_passwd" else 0o644)
        with os.fdopen(fd, "w") as f:
            f.write(content)
        os.replace(path + ".tmp", path)
    pidfile = os.path.join(VAR, "spool", "postfix", "pid", "master.pid")
    try:
        with open(pidfile) as f:
            os.kill(int(f.read().strip()), 1)  # SIGHUP: Postfix læser filerne igen
    except (OSError, ValueError):
        pass
