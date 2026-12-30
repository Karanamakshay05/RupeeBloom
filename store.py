"""RupeeBloom repository. SQL parameters are always bound separately."""
from contextlib import contextmanager
from datetime import datetime, date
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

    def register(self, name, email, password, code=""):
        email = text(email,254).lower()
        require(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email),"Enter a valid email address.")
        require(12 <= len(password) <= 128, "Use 12–128 characters for your password.")
        admin = bool(code) and hmac.compare_digest(code.encode(),self.code.encode())
        require(not code or admin, "Invalid administrator code.")
        uid = uuid.uuid4().hex
        data = dict(name=text(name),opening=0,tx=[],habits=[],goals=[],assets=[])
        with self.connect() as sql:
            result = sql("""INSERT INTO rb_users(uid,name,email,passhash,admin,vault,seen,stats)
                VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING""",
                uid,data["name"],email,HASHER.hash(password),int(admin),
                self.encrypt(uid,data),str(today()),json.dumps(validate(data)))
            require(result.rowcount == 1, "Could not create this account. Try signing in.")
        return uid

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
                return u["uid"]
            if u:
                sql("""UPDATE rb_users SET fails=fails+1,
                    retry=CASE WHEN fails>=4 THEN ? ELSE 0 END WHERE uid=?""",now+300,u["uid"])
        raise ValueError(message)

    def handle(self, uid, action, body=None):
        body = body or {}
        with self.connect() as sql:
            u = sql("SELECT * FROM rb_users WHERE uid=?",uid).fetchone()
            require(u and not u["locked"],"Account unavailable. Sign out and contact the administrator.")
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
