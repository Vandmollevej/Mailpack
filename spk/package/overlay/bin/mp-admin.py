"""Mailpack administrationsside: domæner, brugere og aliaser.
Log ind med en mailadresse, der står som administrator (mp admin add <email>)."""
import html
import os
import re
import secrets
import sys
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mplib  # noqa: E402
import mpapi  # noqa: E402

LISTEN = (os.environ.get("ADMIN_LISTEN", "0.0.0.0"), int(os.environ.get("PORT_ADMIN", "8089")))
LOGO = os.path.join(mplib.TARGET, "share", "mailpack", "admin", "logo.png")
SESSION_SECONDS = 3600
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
DOMAIN = re.compile(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

sessions = {}   # token -> {email, csrf, expires, flash}
failures = {}   # ip -> (antal, sidste forsøg)

CSS = """
body{margin:0;background:#F9F2E6;color:#62200C;font:15px/1.4 sans-serif}
header{background:#0255C9;color:#F9F2E6;padding:10px 20px;display:flex;align-items:center;gap:12px}
header img{height:32px}header .sp{flex:1}
header button{background:none;border:1px solid #F9F2E6;color:#F9F2E6;padding:4px 12px;cursor:pointer}
main{max-width:860px;margin:0 auto;padding:20px}
h2{margin:28px 0 8px;color:#0255C9}
table{width:100%;border-collapse:collapse;background:#fff}
td,th{padding:6px 10px;border-bottom:1px solid #E0D0C0;text-align:left}
form.inline{display:inline;margin:0}
input,select{padding:5px 8px;border:1px solid #E0D0C0;background:#fff;color:#62200C}
button{background:#0255C9;color:#F9F2E6;border:0;padding:6px 14px;cursor:pointer}
button.del{background:#62200C}
.add{margin-top:8px;display:flex;gap:6px;flex-wrap:wrap}
.flash{background:#fff;border:1px solid #0255C9;padding:10px 14px;margin-bottom:12px}
.login{max-width:320px;margin:80px auto;text-align:center}
.login input{display:block;width:100%;box-sizing:border-box;margin:8px 0}
code{background:#E0D0C0;padding:1px 6px}
"""


def page(body, user=None, csrf=""):
    head = '<header><img src="/logo.png" alt=""><b>Mailpack administration</b><span class="sp"></span>'
    if user:
        head += '<span>%s</span><form class="inline" method="post" action="/logout"><input type="hidden" name="csrf" value="%s"><button>Log ud</button></form>' % (html.escape(user), csrf)
    head += "</header>"
    return ('<!doctype html><html lang="da"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>Mailpack administration</title><style>%s</style>%s%s</html>" % (CSS, head, body))


def login_page(msg=""):
    m = '<div class="flash">%s</div>' % html.escape(msg) if msg else ""
    return page('<main><form class="login" method="post" action="/login">%s<input name="email" placeholder="Mailadresse" autocomplete="username" required>'
                '<input name="password" type="password" placeholder="Adgangskode" autocomplete="current-password" required><button>Log ind</button></form></main>' % m)


def form(action, csrf, fields, label, cls="", confirm=""):
    hidden = "".join('<input type="hidden" name="%s" value="%s">' % (k, html.escape(v)) for k, v in fields.items())
    on = ' onsubmit="return confirm(\'%s\')"' % html.escape(confirm) if confirm else ""
    return ('<form class="inline" method="post" action="/%s"%s><input type="hidden" name="csrf" value="%s">%s<button class="%s">%s</button></form>'
            % (action, on, csrf, hidden, cls, label))


def dashboard(sess):
    db = mplib.connect()
    c = sess["csrf"]
    out = ["<main>"]
    if sess.get("flash"):
        out.append('<div class="flash">%s</div>' % sess.pop("flash"))
    out.append("<h2>Domæner</h2><table>")
    for (d,) in db.execute("SELECT domain FROM domains ORDER BY domain"):
        out.append("<tr><td>%s</td><td style='text-align:right'>%s</td></tr>" % (
            html.escape(d), form("domain_del", c, {"domain": d}, "Fjern", "del", "Fjerne domænet %s?" % d)))
    out.append('</table><form class="add" method="post" action="/domain_add"><input type="hidden" name="csrf" value="%s">'
               '<input name="domain" placeholder="domæne.dk" required><button>Tilføj domæne</button></form>' % c)

    admins = {e for (e,) in db.execute("SELECT email FROM admins")}
    out.append("<h2>Brugere</h2><table>")
    for e, active in db.execute("SELECT email, active FROM users ORDER BY email"):
        tag = " (administrator)" if e in admins else ""
        out.append("<tr><td>%s%s</td><td style='text-align:right'>%s %s %s</td></tr>" % (
            html.escape(e), tag,
            form("user_passwd", c, {"email": e}, "Ny adgangskode"),
            form("user_reset2fa", c, {"email": e}, "Nulstil passkeys og engangskode", "", "Fjerne alle passkeys og engangskode for %s?" % e),
            form("user_del", c, {"email": e}, "Fjern", "del", "Fjerne brugeren %s? Postkassen på disken beholdes." % e)))
    out.append('</table><form class="add" method="post" action="/user_add"><input type="hidden" name="csrf" value="%s">'
               '<input name="email" placeholder="navn@domæne.dk" required><input name="password" placeholder="Adgangskode (tom = lav en)">'
               '<button>Tilføj bruger</button></form>' % c)

    out.append("<h2>Aliaser</h2><table>")
    for s, d in db.execute("SELECT source, destination FROM aliases ORDER BY source, destination"):
        out.append("<tr><td>%s &rarr; %s</td><td style='text-align:right'>%s</td></tr>" % (
            html.escape(s), html.escape(d), form("alias_del", c, {"source": s, "destination": d}, "Fjern", "del", "Fjerne aliaset %s?" % s)))
    out.append('</table><form class="add" method="post" action="/alias_add"><input type="hidden" name="csrf" value="%s">'
               '<input name="source" placeholder="alias@domæne.dk" required><input name="destination" placeholder="modtager@domæne.dk" required>'
               '<button>Tilføj alias</button></form>' % c)

    # Udgående SMTP-konti: én konto kan deles af flere afsendere (mailadresser eller hele domæner)
    accounts = db.execute("SELECT name, host, port, login FROM smtp_accounts ORDER BY name").fetchall()
    out.append("<h2>Udgående SMTP-konti</h2><table>")
    for n, h, p, lg in accounts:
        out.append("<tr><td>%s &ndash; %s:%d (%s)</td><td style='text-align:right'>%s</td></tr>" % (
            html.escape(n), html.escape(h), p, html.escape(lg),
            form("smtp_del", c, {"name": n}, "Fjern", "del", "Fjerne SMTP-kontoen %s? Dens afsendere sender så via standardkontoen." % n)))
    out.append('</table><form class="add" method="post" action="/smtp_add"><input type="hidden" name="csrf" value="%s">'
               '<input name="name" placeholder="Navn" required><input name="host" placeholder="SMTP-server" required>'
               '<input name="port" placeholder="Port (587)" inputmode="numeric"><input name="login" placeholder="Brugernavn" required>'
               '<input name="password" type="password" placeholder="Adgangskode" autocomplete="new-password" required>'
               '<button>Tilføj SMTP-konto</button></form>' % c)

    out.append("<h2>Afsendere med egen SMTP-konto</h2><table>")
    for sd, a in db.execute("SELECT sender, account FROM smtp_senders ORDER BY sender"):
        out.append("<tr><td>%s &rarr; %s</td><td style='text-align:right'>%s</td></tr>" % (
            html.escape(sd), html.escape(a), form("sender_del", c, {"sender": sd}, "Fjern", "del", "Lade %s sende via standardkontoen igen?" % sd)))
    out.append("</table>")
    if accounts:
        opts = "".join('<option value="%s">%s</option>' % (html.escape(n), html.escape(n)) for n, _, _, _ in accounts)
        out.append('<form class="add" method="post" action="/sender_add"><input type="hidden" name="csrf" value="%s">'
                   '<input name="sender" placeholder="navn@domæne.dk eller @domæne.dk" required><select name="account">%s</select>'
                   '<button>Tilføj afsender</button></form>' % (c, opts))
    out.append("</main>")
    return page("".join(out), sess["email"], c)


class Handler(BaseHTTPRequestHandler):
    server_version = "Mailpack"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="text/html; charset=utf-8", headers=()):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self'")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, where="/", headers=()):
        self.send(303, "", headers=[("Location", where)] + list(headers))

    def session(self):
        now = time.time()
        for t in [t for t, s in sessions.items() if s["expires"] < now]:
            del sessions[t]
        ck = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        tok = ck["mp"].value if "mp" in ck else ""
        s = sessions.get(tok)
        if s:
            s["expires"] = now + SESSION_SECONDS
        return tok, s

    def do_GET(self):
        if mpapi.handle(self, "GET"):
            return
        if self.path == "/logo.png":
            try:
                with open(LOGO, "rb") as f:
                    return self.send(200, f.read(), "image/png")
            except OSError:
                return self.send(404, "")
        tok, s = self.session()
        self.send(200, dashboard(s) if s else login_page())

    def do_DELETE(self):
        if not mpapi.handle(self, "DELETE"):
            self.send(404, "")

    def do_POST(self):
        if mpapi.handle(self, "POST"):
            return
        n = int(self.headers.get("Content-Length") or 0)
        f = {k: v[0] for k, v in parse_qs(self.rfile.read(min(n, 65536)).decode(), keep_blank_values=True).items()}
        path = self.path.split("?")[0].strip("/")
        if path == "login":
            return self.login(f)
        tok, s = self.session()
        if not s or not secrets.compare_digest(f.get("csrf", ""), s["csrf"]):
            return self.send(403, login_page("Sessionen er udløbet. Log ind igen."))
        if path == "logout":
            sessions.pop(tok, None)
            return self.redirect("/", [("Set-Cookie", "mp=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict")])
        try:
            s["flash"] = self.action(path, f, s)
        except Exception as e:  # fejl vises for administratoren i stedet for at vælte siden
            s["flash"] = "Fejl: " + html.escape(str(e))
        self.redirect("/")

    def login(self, f):
        ip = self.client_address[0]
        cnt, last = failures.get(ip, (0, 0))
        if cnt >= 5 and time.time() - last < 300:
            return self.send(429, login_page("For mange forsøg. Vent fem minutter."))
        email = f.get("email", "").strip().lower()
        db = mplib.connect()
        row = db.execute("SELECT password FROM users WHERE email=? AND active=1", (email,)).fetchone()
        is_admin = db.execute("SELECT 1 FROM admins WHERE email=?", (email,)).fetchone()
        if row and is_admin and mplib.check_password(f.get("password", ""), row[0]):
            failures.pop(ip, None)
            tok = secrets.token_urlsafe(32)
            sessions[tok] = {"email": email, "csrf": secrets.token_urlsafe(16), "expires": time.time() + SESSION_SECONDS}
            return self.redirect("/", [("Set-Cookie", "mp=%s; Path=/; HttpOnly; SameSite=Strict" % tok)])
        failures[ip] = (cnt + 1, time.time())
        time.sleep(1)
        self.send(401, login_page("Forkert mailadresse eller adgangskode."))

    def action(self, path, f, s):
        db = mplib.connect()
        domain = f.get("domain", "").strip().lower()
        email = f.get("email", "").strip().lower()
        msg = "Gemt."
        if path == "domain_add":
            if not DOMAIN.match(domain):
                raise ValueError("Ugyldigt domæne")
            db.execute("INSERT OR IGNORE INTO domains VALUES(?)", (domain,))
        elif path == "domain_del":
            db.execute("DELETE FROM domains WHERE domain=?", (domain,))
        elif path in ("user_add", "user_passwd"):
            if not EMAIL.match(email):
                raise ValueError("Ugyldig mailadresse")
            pw = f.get("password", "") or secrets.token_urlsafe(9)
            if len(pw) < 8:
                raise ValueError("Adgangskoden skal være mindst 8 tegn")
            h = mplib.hash_password(pw)
            if path == "user_add":
                if not db.execute("SELECT 1 FROM domains WHERE domain=?", (email.split("@")[1],)).fetchone():
                    raise ValueError("Domænet findes ikke – tilføj det først")
                db.execute("INSERT INTO users(email,password) VALUES(?,?)", (email, h))
            else:
                db.execute("UPDATE users SET password=? WHERE email=?", (h, email))
            msg = "%s – adgangskode: <code>%s</code> (vises kun nu)" % (html.escape(email), html.escape(pw))
        elif path == "user_del":
            if email == s["email"]:
                raise ValueError("Du kan ikke fjerne dig selv")
            db.execute("DELETE FROM users WHERE email=?", (email,))
            db.execute("DELETE FROM admins WHERE email=?", (email,))
            db.execute("DELETE FROM passkeys WHERE email=?", (email,))
            db.execute("DELETE FROM totp WHERE email=?", (email,))
        elif path == "user_reset2fa":
            db.execute("DELETE FROM passkeys WHERE email=?", (email,))
            db.execute("DELETE FROM totp WHERE email=?", (email,))
            msg = "%s – passkeys og engangskode er fjernet" % html.escape(email)
        elif path == "alias_add":
            src, dst = f.get("source", "").strip().lower(), f.get("destination", "").strip().lower()
            if not (EMAIL.match(src) and EMAIL.match(dst)):
                raise ValueError("Ugyldig mailadresse")
            db.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)", (src, dst))
        elif path == "alias_del":
            db.execute("DELETE FROM aliases WHERE source=? AND destination=?", (f.get("source", ""), f.get("destination", "")))
        elif path == "smtp_add":
            mplib.save_smtp_account(db, f.get("name", ""), f.get("host", ""), f.get("port", ""), f.get("login", ""), f.get("password", ""))
        elif path == "smtp_del":
            mplib.del_smtp_account(db, f.get("name", ""))
        elif path == "sender_add":
            mplib.save_smtp_sender(db, f.get("sender", ""), f.get("account", ""))
        elif path == "sender_del":
            db.execute("DELETE FROM smtp_senders WHERE sender=?", (f.get("sender", ""),))
        else:
            raise ValueError("Ukendt handling")
        db.commit()
        mplib.write_maps(db)
        return msg


if __name__ == "__main__":
    ThreadingHTTPServer(LISTEN, Handler).serve_forever()
