"""RupeeBloom repository. SQL parameters are always bound separately."""
from contextlib import contextmanager
from datetime import datetime, date
import hashlib
import secrets
import hmac
import json
import re
import sqlite3
import time
import uuid
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
import psycopg
from psycopg.rows import dict_row

HASHER = PasswordHasher()
DUMMY = HASHER.hash(uuid.uuid4().hex)


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def require(condition, msg="Check the submitted values."):
    if not condition:
        raise ValueError(msg)


def text(value, limit=64):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit)
    return value.strip()


def money(n, minimum=0):
    require(type(n) is int and minimum <= n < 100_000_000_000)
    return n


def as_date(value):
    d = date.fromisoformat(text(value, 10))
    require(str(d) == value and date(2000, 1, 1) <= d <= today())
    return d


def period(d, frequency):
    if frequency == "Weekly":
        return (d.toordinal() - 1) // 7
    if frequency == "Monthly":
        return 12 * d.year + d.month
    require(frequency == "Daily")
    return d.toordinal()


def validate(data):
    require(isinstance(data, dict) and len(json.dumps(data)) <= 650000)
    text(data["name"])
    money(data["opening"])
    for field, maximum in (("tx",3000),("assets",500),("goals",100),("habits",40)):
        rows = data[field]
        require(isinstance(rows, list) and len(rows) <= maximum)
        require(len({text(row["id"],50) for row in rows}) == len(rows))
        for row in rows:
            text(row["name"])
    month = today().isoformat()[:7]
    entries = done = periods = progress = 0
    categories = {
        "Income": ["Salary","Freelance","Interest","Gift","Other"],
        "Expense": ["Food","Housing","Travel","Shopping","Health","Bills","Education","Leisure","Other"],
        "Investment": ["Mutual funds","Stocks","Deposit","Other"]
    }
    for t in data["tx"]:
        money(t["amount"], 1)
        as_date(t["date"])
        require(t["category"] in categories[t["type"]])
        entries += t["date"].startswith(month)
    seen = set()
    for a in data["assets"]:
        require(a["type"] in ("Asset","Debt"))
        key = (a["name"].strip().lower(), a["type"], as_date(a["date"]))
        require(key not in seen)
        seen.add(key)
        money(a["amount"])
    for g in data["goals"]:
        date.fromisoformat(g["due"])
        progress += min(1, money(g["saved"]) / money(g["target"], 1))
    for h in data["habits"]:
        start, freq = as_date(h["start"]), h["freq"]
        require(type(h["remind"]) is bool and isinstance(h["log"],list) and len(h["log"])<=4000)
        logs = [as_date(v) for v in h["log"]]
        require(all(v >= start for v in logs))
        require(len({period(v,freq) for v in logs}) == len(logs))
        periods += period(today(),freq) - period(start,freq) + 1
        done += len(logs)
    return dict(done=done,total=periods,goals=len(data["goals"]),progress=progress,
                entries=entries,month=month)


class Store:
    def __init__(self, url, key, admin_code, local_file="rupeebloom.db"):
        self.url, self.path = url, local_file
        self.cipher = Fernet(key)
        self.code = admin_code
        require(len(admin_code) >= 24, "Generate a private admin code first.")
        with self.connect() as sql:
            sql("""CREATE TABLE IF NOT EXISTS rb_users (
                uid TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, passhash TEXT NOT NULL,
                name TEXT NOT NULL, admin INTEGER NOT NULL, locked INTEGER DEFAULT 0,
                vault TEXT NOT NULL, rev INTEGER DEFAULT 1, seen TEXT, stats TEXT,
                fails INTEGER DEFAULT 0, retry BIGINT DEFAULT 0)""")
            sql("""CREATE TABLE IF NOT EXISTS rb_feedback (
                id TEXT PRIMARY KEY, uid TEXT NOT NULL, message TEXT, created TEXT,
                resolved INTEGER DEFAULT 0)""")

            sql("""CREATE TABLE IF NOT EXISTS rb_recovery (
                uid TEXT PRIMARY KEY REFERENCES rb_users(uid) ON DELETE CASCADE,
                otp TEXT, expires BIGINT DEFAULT 0, attempts INTEGER DEFAULT 0,
                sent_at BIGINT DEFAULT 0, window_start BIGINT DEFAULT 0, requests INTEGER DEFAULT 0,
                backup TEXT, backup_until BIGINT DEFAULT 0, backup_attempts INTEGER DEFAULT 0,
                backup_retry BIGINT DEFAULT 0)""")

            sql("""CREATE TABLE IF NOT EXISTS rb_signup (
                tag TEXT PRIMARY KEY, challenge TEXT NOT NULL, proof TEXT,
                sent_at BIGINT NOT NULL, window_start BIGINT NOT NULL,
                requests INTEGER NOT NULL, attempts INTEGER NOT NULL)""")

    @contextmanager
    def connect(self):
        local = self.url == "local"
        if local:
            db = sqlite3.connect(self.path, timeout=10)
            db.row_factory = sqlite3.Row
        else:
            require(self.url.startswith(("postgresql://","postgres://")))
            db = psycopg.connect(self.url, row_factory=dict_row, connect_timeout=10,
                                 sslmode="require",prepare_threshold=None)
        try:
            with db:
                yield lambda q, *params: db.execute(q if local else q.replace("?", "%s"), params)
        finally:
            db.close()

    def encrypt(self, uid, data):
        return self.cipher.encrypt(json.dumps([uid,data]).encode()).decode()

    def begin_signup(self, name, email, password, admin_code, deliver):
        email = text(email,254).lower()
        require(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email),"Enter a valid email address.")
        require(12 <= len(password) <= 128, "Use 12–128 characters for your password.")
        admin = bool(admin_code) and hmac.compare_digest(admin_code.encode(),self.code.encode())
        require(not admin_code or admin, "Invalid administrator code.")
        # Kept only in server session state. Never retain the raw password or admin code.
        pending = dict(name=text(name), email=email, hashed=HASHER.hash(password), admin=admin)
        self.send_signup(pending, deliver)
        return pending

    def send_signup(self, pending, deliver):
        now = int(time.time())
        tag = self._proof(pending["email"], "signup-address", "", "")
        challenge = uuid.uuid4().hex
        code = f"{secrets.randbelow(100_000_000):08d}"
        details = {k: pending[k] for k in ("name","email","hashed","admin")}
        proof = self._proof(challenge, "signup", details, code)
        with self.connect() as sql:
            sql("DELETE FROM rb_signup WHERE sent_at<=?", now-3600)
            existing = sql("SELECT 1 FROM rb_users WHERE email=?",pending["email"]).fetchone()
            require(not existing, "This email is already registered. Sign in or use Forgot password.")
            changed = sql("""INSERT INTO rb_signup
                (tag,challenge,proof,sent_at,window_start,requests,attempts)
                VALUES(?,?,?,?,?,1,0)
                ON CONFLICT(tag) DO UPDATE SET challenge=excluded.challenge,proof=excluded.proof,
                    sent_at=excluded.sent_at,attempts=0,
                    requests=CASE WHEN rb_signup.window_start<=? THEN 1 ELSE rb_signup.requests+1 END,
                    window_start=CASE WHEN rb_signup.window_start<=? THEN excluded.window_start ELSE rb_signup.window_start END
                WHERE rb_signup.sent_at<=? AND (rb_signup.window_start<=? OR rb_signup.requests<3)""",
                tag,challenge,proof,now,now,now-3600,now-3600,now-60,now-3600)
            require(changed.rowcount==1, "Wait 60 seconds between codes. Limit of three requests per hour.")
        try:
            deliver(pending["email"], code)
        except Exception:
            with self.connect() as sql:
                sql("UPDATE rb_signup SET proof=NULL WHERE tag=? AND challenge=?",tag,challenge)
            raise
        pending["challenge"] = challenge

    def verify_signup(self, pending, code):
        error = "Invalid or expired code. Use the latest code in the tab where you requested it."
        token = code.strip()
        require(re.fullmatch(r"[0-9]{8}",token), "Enter the eight digits from your email.")
        challenge = pending["challenge"]
        details = {k: pending[k] for k in ("name","email","hashed","admin")}
        tag = self._proof(details["email"], "signup-address", "", "")
        with self.connect() as sql:
            # Lock the challenge before checking it. Failed guesses commit, successful
            # consumption and account creation either both commit or both roll back.
            result = sql("""UPDATE rb_signup SET attempts=attempts+1
                WHERE tag=? AND challenge=? AND sent_at>? AND attempts<5 AND proof IS NOT NULL""",
                tag,challenge,int(time.time())-600)
            require(result.rowcount==1,error)
            proof = sql("SELECT proof FROM rb_signup WHERE tag=?",tag).fetchone()["proof"]
            if hmac.compare_digest(proof,self._proof(challenge,"signup",details,token)):
                uid = uuid.uuid4().hex
                data = dict(name=details["name"],opening=0,tx=[],habits=[],goals=[],assets=[])
                result = sql("""INSERT INTO rb_users(uid,name,email,passhash,admin,vault,seen,stats)
                    VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING""",
                    uid,data["name"],details["email"],details["hashed"],int(details["admin"]),
                    self.encrypt(uid,data),str(today()),json.dumps(validate(data)))
                require(result.rowcount==1, "Account already exists. Try signing in.")
                sql("DELETE FROM rb_signup WHERE tag=?",tag)
                return self._session(uid,details["hashed"])
        raise ValueError(error)

    def login(self, email, password):
        now = int(time.time())
        message = "Sign-in failed. Check your details or try again later."
        with self.connect() as sql:
            u = sql("SELECT * FROM rb_users WHERE email=?",text(email,254).lower()).fetchone()
            require(not u or u["retry"] <= now, message)
            try:
                valid = HASHER.verify(u["passhash"] if u else DUMMY,password)
            except VerifyMismatchError:
                valid = False
            if u and valid and not u["locked"]:
                sql("UPDATE rb_users SET fails=0,retry=0,seen=? WHERE uid=?",str(today()),u["uid"])
                return self._session(u["uid"],u["passhash"])
            if u:
                sql("""UPDATE rb_users SET fails=fails+1,
                    retry=CASE WHEN fails>=4 THEN ? ELSE 0 END WHERE uid=?""",now+300,u["uid"])
        raise ValueError(message)

    @staticmethod
    def _session(uid, passhash):
        # Kept only in Python session state. Rotating the password revokes old sessions.
        return uid, hashlib.sha256(passhash.encode()).digest()

    def _proof(self, uid, purpose, passhash, code):
        payload = json.dumps([uid, purpose, passhash, code]).encode()
        return hmac.digest(self.code.encode(), payload, "sha256").hex()

    def backup_code(self, session, password):
        uid, stamp = session
        with self.connect() as sql:
            row = sql("SELECT email,passhash FROM rb_users WHERE uid=? AND locked=0",uid).fetchone()
        require(row and self._session(uid,row["passhash"]) == session, "Sign in again.")
        require(self.login(row["email"],password) == session, "Sign in again.")
        code = secrets.token_hex(16)
        proof = self._proof(uid,"backup",row["passhash"],code)
        with self.connect() as sql:
            sql("""INSERT INTO rb_recovery(uid, backup, backup_until) VALUES(?,?,?)
                   ON CONFLICT(uid) DO UPDATE SET backup=excluded.backup,
                   backup_until=excluded.backup_until,backup_attempts=0,backup_retry=0""",uid,proof,int(time.time())+365*86400)
        return "-".join(code[i:i+4] for i in range(0,len(code),4))

    def request_reset(self, email, deliver):
        # Executed by a background worker to keep mail timing off the sign-in page.
        now = int(time.time())
        with self.connect() as sql:
            row = sql("SELECT uid,email,passhash FROM rb_users WHERE email=? AND locked=0",
                      email.strip().lower()).fetchone()
            if not row:
                return
            uid = row["uid"]
            code = f"{secrets.randbelow(100_000_000):08d}"
            proof = self._proof(uid,"email",row["passhash"],code)
            result = sql("""INSERT INTO rb_recovery
                    (uid,otp,expires,sent_at,window_start,requests,attempts) VALUES(?,?,?,?,?,1,0)
                    ON CONFLICT(uid) DO UPDATE SET otp=excluded.otp, expires=excluded.expires,
                    sent_at=excluded.sent_at, attempts=0,
                    requests=CASE WHEN rb_recovery.window_start<=? THEN 1 ELSE rb_recovery.requests+1 END,
                    window_start=CASE WHEN rb_recovery.window_start<=? THEN excluded.window_start ELSE rb_recovery.window_start END
                    WHERE rb_recovery.sent_at<=? AND (rb_recovery.window_start<=? OR rb_recovery.requests<3)""",
                    uid,proof,now+600,now,now,now-3600,now-3600,now-60,now-3600)
            if result.rowcount != 1:
                return
        try:
            deliver(row["email"],code)
        except Exception:
            # Keep throttling even when the provider refuses a message.
            with self.connect() as sql:
                sql("UPDATE rb_recovery SET otp=NULL WHERE uid=? AND otp=?",uid,proof)
            raise

    def reset_password(self, email, code, password, confirm):
        require(password == confirm, "Passwords do not match.")
        require(12 <= len(password) <= 128, "Use 12–128 characters for your new password.")
        error = "Invalid or expired code. Check the email address and use the latest code."
        token = code.strip().replace("-","").replace(" ","").lower()
        via_email = bool(re.fullmatch(r"[0-9]{8}",token))
        require(via_email or re.fullmatch(r"[0-9a-f]{32}",token),error)
        with self.connect() as sql:
            user = sql("SELECT uid,passhash FROM rb_users WHERE email=? AND locked=0",
                       email.strip().lower()).fetchone()
            require(user,error)
            uid, old = user["uid"], user["passhash"]
            # The write locks this recovery row until commit, including on concurrent requests.
            now = int(time.time())
            if via_email:
                changed = sql("""UPDATE rb_recovery SET attempts=attempts+1
                              WHERE uid=? AND otp IS NOT NULL AND expires>? AND attempts<5""",uid,now)
            else:
                changed = sql("""UPDATE rb_recovery SET backup_attempts=CASE WHEN backup_attempts>=4 THEN 0 ELSE backup_attempts+1 END,
                              backup_retry=CASE WHEN backup_attempts>=4 THEN ? ELSE 0 END
                              WHERE uid=? AND backup IS NOT NULL AND backup_until>? AND backup_retry<=?""",
                              now+300,uid,now,now)
            require(changed.rowcount == 1,error)
            saved = sql("SELECT otp,backup FROM rb_recovery WHERE uid=?",uid).fetchone()
            proof = self._proof(uid,"email" if via_email else "backup",old,token)
            if hmac.compare_digest(saved["otp" if via_email else "backup"],proof):
                changed = sql("""UPDATE rb_users SET passhash=?, fails=0, retry=0
                              WHERE uid=? AND passhash=? AND locked=0""",HASHER.hash(password),uid,old)
                require(changed.rowcount == 1,error)
                sql("""UPDATE rb_recovery SET otp=NULL,backup=NULL,backup_attempts=0,
                       backup_retry=0 WHERE uid=?""",uid)
                return
        # Raise after commit so a wrong guess still consumes one attempt.
        raise ValueError(error)

    def handle(self, session, action, body=None):
        uid, stamp = session
        body = body or {}
        with self.connect() as sql:
            u = sql("SELECT * FROM rb_users WHERE uid=?",uid).fetchone()
            require(u and not u["locked"],"Account unavailable. Sign out and contact the administrator.")
            require(hmac.compare_digest(stamp,self._session(uid,u["passhash"])[1]),"Please sign in again.")
            if action == "load":
                owner, data = json.loads(self.cipher.decrypt(u["vault"].encode()))
                require(owner == uid)
                return dict(admin=bool(u["admin"]),name=u["name"],rev=u["rev"],data=data)
            if action == "save":
                data = body["data"]
                summary = validate(data)
                rev = body["rev"]
                require(type(rev) is int)
                result = sql("""UPDATE rb_users SET name=?,vault=?,stats=?,seen=?,rev=rev+1
                       WHERE uid=? AND rev=? AND locked=0""",data["name"],self.encrypt(uid,data),
                       json.dumps(summary),str(today()),uid,rev)
                require(result.rowcount==1,"Stale version. Refresh and sign in again.")
                return {"rev":rev+1}
            if action == "feedback":
                sql("INSERT INTO rb_feedback(id,uid,message,created) VALUES(?,?,?,?)",
                    uuid.uuid4().hex,uid,text(body["message"],600),str(today()))
                return {"ok":True}
            require(u["admin"] and action in {"report","resolve","toggle"},"Admin access required.")
            if action == "toggle":
                sql("UPDATE rb_users SET locked=1-locked WHERE uid=? AND admin=0",body["id"])
            if action == "resolve":
                sql("UPDATE rb_feedback SET resolved=1-resolved WHERE id=?",body["id"])
            users = [dict(row) for row in sql("SELECT uid,name,locked,seen,stats FROM rb_users ORDER BY seen DESC")]
            for row in users:
                row["self"] = row["uid"]==uid
                row["stats"] = json.loads(row["stats"])
            return {"users":users,"feedback":[dict(x) for x in sql("SELECT * FROM rb_feedback ORDER BY created DESC")]}
