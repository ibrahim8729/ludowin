import os, sqlite3, hashlib, secrets, json, re
from datetime import datetime, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB = os.getenv("DB_PATH", "ludowin.db")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    raise RuntimeError("ADMIN_PASSWORD environment variable is required")

# Explicitly disable all real-money endpoints on isolated test deployments.
PAYMENTS_ENABLED = os.getenv("PAYMENTS_ENABLED", "1").strip().lower() not in {"0", "false", "no", "off"}

app = FastAPI(title="LUDOWIN MVP")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["null", "https://ludowin-fixes-test-production.up.railway.app"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "x-admin-key"],
)
app.mount("/static", StaticFiles(directory="static"), name="static")

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def pw_hash(p):
    salt = secrets.token_bytes(16)
    rounds = 310000
    digest = hashlib.pbkdf2_hmac("sha256", p.encode("utf-8"), salt, rounds)
    return "pbkdf2_sha256$" + str(rounds) + "$" + salt.hex() + "$" + digest.hex()

def pw_verify(p, stored):
    try:
        if stored.startswith("pbkdf2_sha256$"):
            scheme, rounds, salt_hex, digest_hex = stored.split("$", 3)
            calculated = hashlib.pbkdf2_hmac(
                "sha256", p.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
            ).hex()
            return secrets.compare_digest(calculated, digest_hex)
        # Legacy SHA-256 hashes remain verifiable and are upgraded after successful login.
        return secrets.compare_digest(hashlib.sha256(p.encode("utf-8")).hexdigest(), stored)
    except (ValueError, TypeError):
        return False
def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT, phone TEXT UNIQUE, password TEXT, token TEXT, balance INTEGER DEFAULT 0, created TEXT, status TEXT DEFAULT 'active');

        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, user_id INTEGER, kind TEXT, amount INTEGER, method TEXT, wallet TEXT, trx TEXT UNIQUE, status TEXT DEFAULT 'pending', reason TEXT DEFAULT '', created TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, body TEXT, created TEXT, seen INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, user_id INTEGER, amount INTEGER, kind TEXT, ref TEXT UNIQUE, created TEXT);
        CREATE TABLE IF NOT EXISTS offers(
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            image TEXT DEFAULT '',
            link TEXT DEFAULT '',
            expires_at TEXT DEFAULT '',
            active INTEGER DEFAULT 1,
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS referrals(
            id INTEGER PRIMARY KEY,
            referrer_id INTEGER,
            referred_user_id INTEGER UNIQUE,
            bonus INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created TEXT,
            paid_at TEXT
        );

        CREATE TABLE IF NOT EXISTS admin_sessions(token TEXT PRIMARY KEY, expires_at TEXT NOT NULL, created TEXT NOT NULL);        """)
        offer_cols = [r["name"] for r in c.execute("PRAGMA table_info(offers)").fetchall()]
        if "expires_at" not in offer_cols:
            c.execute("ALTER TABLE offers ADD COLUMN expires_at TEXT DEFAULT ''")
        cols = [r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()]
        if "status" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'active'")
        if "withdrawable" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN withdrawable INTEGER DEFAULT 0")
        if "deposit_balance" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN deposit_balance INTEGER DEFAULT 0")
            c.execute("""
                UPDATE users SET deposit_balance = COALESCE(
                    (SELECT SUM(amount) FROM ledger
                     WHERE ledger.user_id=users.id AND ledger.kind='deposit'), 0
                )
            """)
init()

def ensure_match_schema():
    with db() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS games(
            id INTEGER PRIMARY KEY,
            name TEXT,
            image TEXT DEFAULT '',
            join_fee INTEGER DEFAULT 0,
            winning_price INTEGER DEFAULT 0,
            app_fee INTEGER DEFAULT 0,
            active INTEGER DEFAULT 1,
            created TEXT
        )""")
        c.execute("""
        CREATE TABLE IF NOT EXISTS matches(
            id INTEGER PRIMARY KEY,
            game_id INTEGER NOT NULL,
            player1_id INTEGER,
            player2_id INTEGER,
            entry_fee INTEGER NOT NULL,
            winning_price INTEGER NOT NULL,
            status TEXT DEFAULT 'waiting',
            winner_id INTEGER,
            created TEXT
        )""")
        cols = [r["name"] for r in c.execute("PRAGMA table_info(matches)").fetchall()]
        additions = {
            "app_fee": "INTEGER DEFAULT 0",
            "turn_user_id": "INTEGER",
            "state_json": "TEXT DEFAULT ''",
            "dice_value": "INTEGER",
            "last_action": "TEXT DEFAULT ''",
            "updated": "TEXT",
            "payout_done": "INTEGER DEFAULT 0"
        }
        for name, definition in additions.items():
            if name not in cols:
                c.execute(f"ALTER TABLE matches ADD COLUMN {name} {definition}")
        c.execute("""CREATE TABLE IF NOT EXISTS platform_ledger(
            id INTEGER PRIMARY KEY,
            match_id INTEGER NOT NULL UNIQUE,
            amount INTEGER NOT NULL,
            kind TEXT DEFAULT 'platform_fee',
            created TEXT NOT NULL
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_matches_waiting ON matches(status, game_id, entry_fee, winning_price)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_matches_players ON matches(player1_id, player2_id)")

ensure_match_schema()

def notice(c, uid, title, body):
    c.execute("INSERT INTO notices(user_id,title,body,created) VALUES(?,?,?,?)",(uid,title,body,datetime.utcnow().isoformat()))

def get_user(token):
    if not token: raise HTTPException(401,"Login required")
    with db() as c:
        u=c.execute("SELECT * FROM users WHERE token=?",(token,)).fetchone()
    if not u: raise HTTPException(401,"Invalid session")
    if u["status"] == "blocked": raise HTTPException(403,"Account blocked. Contact support.")
    return u

def admin_auth(x_admin_key):
    if not x_admin_key:
        raise HTTPException(401, "Admin login required")
    with db() as c:
        session = c.execute(
            "SELECT expires_at FROM admin_sessions WHERE token=?",
            (x_admin_key,)
        ).fetchone()
        if not session:
            raise HTTPException(401, "Admin session expired. Please login again.")
        if session["expires_at"] <= datetime.utcnow().isoformat():
            c.execute("DELETE FROM admin_sessions WHERE token=?", (x_admin_key,))
            raise HTTPException(401, "Admin session expired. Please login again.")

class Signup(BaseModel):
    username: str = Field(min_length=2, max_length=30)
    phone: str = Field(min_length=8, max_length=16)
    password: str = Field(min_length=6, max_length=100)
class Login(BaseModel):
    phone: str
    password: str
class MoneyRequest(BaseModel):
    amount: int = Field(gt=0, le=1000000)
    method: str
    wallet: str = Field(min_length=8, max_length=16)
    trx: str = Field(min_length=8, max_length=80)

@app.get("/", response_class=HTMLResponse)
def home(): return FileResponse("static/index.html")
@app.get("/admin", response_class=HTMLResponse)
def admin_page(): return FileResponse("static/admin.html")

@app.post("/api/signup")
def signup(x: Signup):
    token=secrets.token_urlsafe(32)
    with db() as c:
        try:
            cur=c.execute("INSERT INTO users(username,phone,password,token,created) VALUES(?,?,?,?,?)",
                          (x.username,x.phone,pw_hash(x.password),token,datetime.utcnow().isoformat()))
            uid=cur.lastrowid
            c.execute("UPDATE users SET balance=balance+10 WHERE id=?",(uid,))
            c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                      (uid,10,"welcome_bonus","WELCOME-"+str(uid),datetime.utcnow().isoformat()))
            notice(c,uid,"স্বাগতম বোনাস!","আপনার অ্যাকাউন্টে ৳১০ Welcome Bonus যোগ হয়েছে।")
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Phone number already registered")
    return {"token":token,"message":"Account created with ৳10 Welcome Bonus"}
@app.post("/api/login")
def login(x: Login):
    with db() as c:
        u=c.execute("SELECT * FROM users WHERE phone=?",(x.phone,)).fetchone()
        if not u or not pw_verify(x.password, u["password"]):
            raise HTTPException(401,"Wrong phone or password")
        if not u["password"].startswith("pbkdf2_sha256$"):
            c.execute("UPDATE users SET password=? WHERE id=?",(pw_hash(x.password),u["id"]))
        if not u: raise HTTPException(401,"Wrong phone or password")
        if u["status"] == "blocked": raise HTTPException(403,"Account blocked. Contact support.")
        token=secrets.token_urlsafe(32)
        c.execute("UPDATE users SET token=? WHERE id=?",(token,u["id"]))
    return {"token":token}
@app.get("/api/me")
def me(authorization: str = Header(default="")):
    u=get_user(authorization.replace("Bearer ",""))
    return {"id":u["id"],"username":u["username"],"phone":u["phone"],"balance":u["balance"]}
@app.post("/api/deposit")
def deposit(x: MoneyRequest, authorization: str = Header(default="")):
    if not PAYMENTS_ENABLED:
        raise HTTPException(403, "Test mode: real-money deposits are disabled")
    u=get_user(authorization.replace("Bearer ",""))
    if x.amount < 50: raise HTTPException(400,"Minimum deposit is ৳50")
    method = x.method.strip().lower()
    if method not in ("bkash", "nagad"):
        raise HTTPException(400, "Choose bKash or Nagad")
    trx = x.trx.strip().upper()
    if len(trx) < 8 or not re.fullmatch(r"[A-Za-z0-9]+", trx):
        raise HTTPException(400, "Enter the complete Transaction ID from your bKash/Nagad SMS or app history")
    wallet_digits = re.sub(r"\D", "", x.wallet)
    if wallet_digits.startswith("880"):
        wallet_digits = "0" + wallet_digits[3:]
    if not re.fullmatch(r"01[3-9]\d{8}", wallet_digits):
        raise HTTPException(400, "Enter a valid Bangladesh mobile number")
    with db() as c:
        try:
            c.execute("INSERT INTO requests(user_id,kind,amount,method,wallet,trx,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                      (u["id"],"deposit",x.amount,method,wallet_digits,trx,datetime.utcnow().isoformat(),datetime.utcnow().isoformat()))
        except sqlite3.IntegrityError: raise HTTPException(409,"This Transaction ID was already submitted")
        notice(c,u["id"],"Deposit pending",f"৳{x.amount} deposit request received. Admin verification is pending.")
    return {"message":"Deposit request submitted"}
@app.post("/api/withdraw")
def withdraw(x: MoneyRequest, authorization: str = Header(default="")):
    if not PAYMENTS_ENABLED:
        raise HTTPException(403, "Test mode: real-money withdrawals are disabled")
    u=get_user(authorization.replace("Bearer ",""))
    if x.amount < 200: raise HTTPException(400,"Minimum withdrawal is ৳200")
    method = x.method.strip().lower()
    if method not in ("bkash", "nagad"):
        raise HTTPException(400, "Choose bKash or Nagad")
    wallet_digits = re.sub(r"\D", "", x.wallet)
    if wallet_digits.startswith("880"):
        wallet_digits = "0" + wallet_digits[3:]
    if not re.fullmatch(r"01[3-9]\d{8}", wallet_digits):
        raise HTTPException(400, "Enter a valid Bangladesh mobile number")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        fresh=c.execute("SELECT balance,withdrawable FROM users WHERE id=?",(u["id"],)).fetchone()
        if fresh["withdrawable"] < x.amount:
            raise HTTPException(400,"Insufficient withdrawable balance")
        # Reserve only eligible winnings.
        c.execute("UPDATE users SET balance=balance-?, withdrawable=withdrawable-? WHERE id=?",(x.amount,x.amount,u["id"]))
        c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                  (u["id"],-x.amount,"withdraw_reserve","WRES-"+secrets.token_hex(10),datetime.utcnow().isoformat()))
        c.execute("INSERT INTO requests(user_id,kind,amount,method,wallet,trx,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                  (u["id"],"withdraw",x.amount,method,wallet_digits,"W-"+secrets.token_hex(12),datetime.utcnow().isoformat(),datetime.utcnow().isoformat()))
        notice(c,u["id"],"Withdrawal pending",f"৳{x.amount} withdrawal request received. Admin will review it.")
    return {"message":"Withdrawal request submitted"}
@app.get("/api/notices")
def notices(authorization: str = Header(default="")):
    u=get_user(authorization.replace("Bearer ",""))
    with db() as c:
        rows=c.execute("SELECT id,title,body,created,seen FROM notices WHERE user_id=? ORDER BY id DESC LIMIT 50",(u["id"],)).fetchall()
        c.execute("UPDATE notices SET seen=1 WHERE user_id=?",(u["id"],))
    return [dict(r) for r in rows]
@app.get("/api/history")
def history(authorization: str = Header(default="")):
    u=get_user(authorization.replace("Bearer ",""))
    with db() as c:
        return [dict(r) for r in c.execute("SELECT kind,amount,method,wallet,trx,status,reason,created FROM requests WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()]

@app.post("/api/admin/login")
def admin_login(x: Login):
    if x.phone != ADMIN_USER or x.password != ADMIN_PASSWORD:
        raise HTTPException(401, "Invalid admin credentials")
    token = secrets.token_urlsafe(40)
    now = datetime.utcnow()
    expires = (now + timedelta(hours=12)).isoformat()
    with db() as c:
        c.execute("DELETE FROM admin_sessions WHERE expires_at<=?", (now.isoformat(),))
        c.execute(
            "INSERT INTO admin_sessions(token,expires_at,created) VALUES(?,?,?)",
            (token, expires, now.isoformat())
        )
    return {"admin_key": token, "expires_at": expires}

@app.post("/api/admin/logout")
def admin_logout(x_admin_key: str = Header(default="")):
    if x_admin_key:
        with db() as c:
            c.execute("DELETE FROM admin_sessions WHERE token=?", (x_admin_key,))
    return {"ok": True}

@app.get("/api/admin/requests")
def admin_requests(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT requests.*,users.username,users.phone AS user_phone
        FROM requests JOIN users ON users.id=requests.user_id ORDER BY requests.id DESC""").fetchall()]

class Decision(BaseModel):
    action: str
    reason: str = ""
@app.post("/api/admin/requests/{rid}")
def decide(rid: int, x: Decision, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if x.action not in ("approve","reject","paid"): raise HTTPException(400,"Invalid action")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT * FROM requests WHERE id=?",(rid,)).fetchone()
        if not r: raise HTTPException(404,"Request not found")
        if r["status"] != "pending": raise HTTPException(409,"Request already processed")
        u=c.execute("SELECT * FROM users WHERE id=?",(r["user_id"],)).fetchone()
        now=datetime.utcnow().isoformat()
        if r["kind"]=="deposit":
            if x.action=="approve":
                c.execute("UPDATE users SET balance=balance+?, deposit_balance=deposit_balance+? WHERE id=?",(r["amount"],r["amount"],r["user_id"]))
                c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                          (r["user_id"],r["amount"],"deposit","D-"+str(rid),now))
                status="approved"; title="Deposit successful"; body=f"Your deposit of ৳{r['amount']} was approved and added to your wallet."
            else:
                status="rejected"; title="Deposit rejected"; body=f"Your ৳{r['amount']} deposit was rejected. Reason: {x.reason or 'Please contact support.'}"
        else:
            if x.action=="paid":
                status="paid"; title="Withdrawal paid"; body=f"Your withdrawal of ৳{r['amount']} has been marked paid by Admin."
            else:
                status="rejected"; title="Withdrawal rejected"; body=f"Your ৳{r['amount']} withdrawal was rejected. Reserved amount has been returned. Reason: {x.reason or 'Please contact support.'}"
                c.execute("UPDATE users SET balance=balance+?, withdrawable=withdrawable+? WHERE id=?",(r["amount"],r["amount"],r["user_id"]))
                c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                          (r["user_id"],r["amount"],"withdraw_refund","WREF-"+str(rid),now))
        updated = c.execute("UPDATE requests SET status=?,reason=?,updated=? WHERE id=? AND status='pending'",(status,x.reason,now,rid))
        if updated.rowcount != 1:
            raise HTTPException(409, "Request already processed")
        notice(c,r["user_id"],title,body)
    return {"message":"Request updated","status":status}

@app.get("/api/admin/summary")
def admin_summary(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        users=c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        pending=c.execute("SELECT COUNT(*) n FROM requests WHERE status='pending'").fetchone()["n"]
        deposits=c.execute("SELECT COALESCE(SUM(amount),0) n FROM requests WHERE kind='deposit' AND status='approved'").fetchone()["n"]
        withdrawals=c.execute("SELECT COALESCE(SUM(amount),0) n FROM requests WHERE kind='withdraw' AND status='paid'").fetchone()["n"]
    return {"users":users,"pending":pending,"approved_deposits":deposits,"paid_withdrawals":withdrawals}


@app.get("/api/admin/matches")
def admin_match_report(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        matches = [dict(r) for r in c.execute("""
            SELECT m.id,m.game_id,g.name AS game_name,m.player1_id,
                   p1.username AS player1_name,m.player2_id,
                   p2.username AS player2_name,m.entry_fee,m.winning_price,
                   m.app_fee,m.status,m.winner_id,w.username AS winner_name,
                   CASE WHEN m.winner_id=m.player1_id THEN p2.username
                        WHEN m.winner_id=m.player2_id THEN p1.username ELSE NULL END AS loser_name,
                   m.created,m.updated
            FROM matches m
            LEFT JOIN games g ON g.id=m.game_id
            LEFT JOIN users p1 ON p1.id=m.player1_id
            LEFT JOIN users p2 ON p2.id=m.player2_id
            LEFT JOIN users w ON w.id=m.winner_id
            ORDER BY m.id DESC LIMIT 300
        """).fetchall()]
        refunds = [dict(r) for r in c.execute("""
            SELECT l.id,l.user_id,u.username,u.phone,l.amount,l.ref,l.created
            FROM ledger l JOIN users u ON u.id=l.user_id
            WHERE l.kind='match_refund' ORDER BY l.id DESC LIMIT 300
        """).fetchall()]
        platform_fees = c.execute(
            "SELECT COALESCE(SUM(amount),0) FROM platform_ledger"
        ).fetchone()[0]
        platform_entries = [dict(r) for r in c.execute("""
            SELECT match_id,amount,kind,created FROM platform_ledger
            ORDER BY match_id DESC LIMIT 300
        """).fetchall()]
        totals = {
            "matches": len(matches),
            "completed": sum(1 for m in matches if m["status"] == "completed"),
            "cancelled": sum(1 for m in matches if m["status"] == "cancelled"),
            "platform_fees": int(platform_fees or 0),
            "refund_total": sum(int(r["amount"] or 0) for r in refunds)
        }
    return {"totals": totals, "matches": matches,
            "platform_entries": platform_entries, "refunds": refunds}

@app.get("/api/admin/users")
def admin_users(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,username,phone,balance,created,status FROM users ORDER BY id DESC LIMIT 300").fetchall()]

@app.post("/api/admin/users/{uid}/status")
def admin_user_status(uid: int, status: str, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if status not in ("active", "blocked"):
        raise HTTPException(400, "Invalid status")
    with db() as c:
        u = c.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            raise HTTPException(404, "User not found")
        c.execute("UPDATE users SET status=? WHERE id=?", (status, uid))
    return {"ok": True, "status": status}

@app.post("/api/admin/users/{uid}/balance")
def admin_adjust_balance(uid: int, amount: int, reason: str = "", x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if amount == 0:
        raise HTTPException(400, "Amount cannot be zero")
    now = datetime.utcnow().isoformat()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u = c.execute("SELECT id,balance FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            raise HTTPException(404, "User not found")
        if u["balance"] + amount < 0:
            raise HTTPException(400, "Insufficient balance")
        c.execute("UPDATE users SET balance=balance+? WHERE id=?", (amount, uid))
        c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                  (uid, amount, "admin_adjust: " + reason, "ADMIN-" + secrets.token_hex(8), now))
        notice(c, uid, "Wallet updated", f"Admin adjusted your wallet by ৳{amount}. Reason: {reason or 'Admin adjustment'}")
    return {"ok": True, "new_balance": u["balance"] + amount}

# LUDOWIN GAME, OFFER AND REFERRAL API

class MatchJoin(BaseModel):
    game_id: int

class GameData(BaseModel):
    name: str
    image: str = ""
    join_fee: int = 0
    winning_price: int = 0
    app_fee: int = 0

class OfferData(BaseModel):
    title: str
    description: str = ""
    image: str = ""
    link: str = ""
    expires_at: str = ""

@app.post("/api/admin/users/{uid}/winning")
def admin_add_winning(uid: int, amount: int, reason: str = "Match winning", x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if amount <= 0:
        raise HTTPException(400, "Winning amount must be positive")
    now = datetime.utcnow().isoformat()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u = c.execute("SELECT id,balance,withdrawable FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            raise HTTPException(404, "User not found")
        c.execute("UPDATE users SET balance=balance+?, withdrawable=withdrawable+? WHERE id=?", (amount, amount, uid))
        c.execute("INSERT INTO ledger(user_id,amount,kind,ref,created) VALUES(?,?,?,?,?)",
                  (uid, amount, "match_winning", "WIN-" + secrets.token_hex(8), now))
        notice(c, uid, "Winning Money Added", f"৳{amount} winning money added. {reason}")
    return {"ok": True, "new_balance": u["balance"] + amount}

@app.get("/api/admin/games")
def admin_games(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM games ORDER BY id DESC").fetchall()]

@app.post("/api/admin/games")
def create_game(x: GameData, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if min(x.join_fee, x.winning_price, x.app_fee) < 0:
        raise HTTPException(400, "Invalid amount")
    now = datetime.utcnow().isoformat()
    with db() as c:
        cur = c.execute(
            "INSERT INTO games(name,image,join_fee,winning_price,app_fee,created) VALUES(?,?,?,?,?,?)",
            (x.name, x.image, x.join_fee, x.winning_price, x.app_fee, now)
        )
        return {"ok": True, "id": cur.lastrowid}

@app.put("/api/admin/games/{gid}")
def edit_game(gid: int, x: GameData, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if min(x.join_fee, x.winning_price, x.app_fee) < 0:
        raise HTTPException(400, "Invalid amount")
    with db() as c:
        cur = c.execute(
            "UPDATE games SET name=?,image=?,join_fee=?,winning_price=?,app_fee=? WHERE id=?",
            (x.name, x.image, x.join_fee, x.winning_price, x.app_fee, gid)
        )
        if not cur.rowcount:
            raise HTTPException(404, "Game not found")
    return {"ok": True}

@app.post("/api/admin/games/{gid}/status")
def game_status(gid: int, active: int, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if active not in (0, 1):
        raise HTTPException(400, "Invalid status")
    with db() as c:
        cur = c.execute("UPDATE games SET active=? WHERE id=?", (active, gid))
        if not cur.rowcount:
            raise HTTPException(404, "Game not found")
    return {"ok": True}

@app.delete("/api/admin/games/{gid}")
def delete_game(gid: int, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        c.execute("DELETE FROM games WHERE id=?", (gid,))
    return {"ok": True}

@app.get("/api/games")
def public_games():
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT id,name,image,winning_price,join_fee FROM games WHERE active=1 ORDER BY id DESC"
        ).fetchall()]


@app.get("/api/matches/active")
def active_match(authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    with db() as c:
        now = datetime.utcnow()
        cutoff = (now - timedelta(minutes=10)).isoformat()
        c.execute("""
            UPDATE matches SET status='cancelled',last_action='waiting_timeout',updated=?
            WHERE status='waiting' AND COALESCE(updated,created)<?
        """, (now.isoformat(), cutoff))
        m = c.execute("""
            SELECT id,status FROM matches
            WHERE (player1_id=? OR player2_id=?)
              AND status IN ('waiting','matched','playing')
            ORDER BY id DESC LIMIT 1
        """, (u["id"], u["id"])).fetchone()
    return {"match_id": m["id"], "status": m["status"]} if m else {"match_id": None}


@app.post("/api/matches/join")
def join_match(x: MatchJoin, authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    now = datetime.utcnow().isoformat()

    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        cutoff = (datetime.utcnow() - timedelta(minutes=10)).isoformat()
        c.execute("""
            UPDATE matches SET status='cancelled',last_action='waiting_timeout',updated=?
            WHERE status='waiting' AND COALESCE(updated,created)<?
        """, (datetime.utcnow().isoformat(), cutoff))

        game = c.execute(
            "SELECT * FROM games WHERE id=? AND active=1", (x.game_id,)
        ).fetchone()
        if not game:
            raise HTTPException(404, "Game not found or inactive")

        fee = int(game["join_fee"])
        prize = int(game["winning_price"])
        app_fee = int(game["app_fee"])

        if fee <= 0 or prize < 0 or app_fee < 0:
            raise HTTPException(400, "Invalid match fee settings")
        if fee * 2 != prize + app_fee:
            raise HTTPException(400, "Admin settings error: 2 Entry Fees must equal Winning Price plus App Fee")

        existing = c.execute("""
            SELECT id, status, player2_id FROM matches
            WHERE (player1_id=? OR player2_id=?)
            AND status IN ('waiting','matched','playing')
            ORDER BY id DESC LIMIT 1
        """, (u["id"], u["id"])).fetchone()

        if existing:
            # Reconnect to the player's current match instead of returning
            # HTTP 409 when the player taps JOIN again or reloads the app.
            return {
                "match_id": existing["id"],
                "status": existing["status"],
                "message": (
                    "Waiting for another player"
                    if existing["status"] == "waiting" and existing["player2_id"] is None
                    else "Resuming your active match"
                )
            }

        waiting = c.execute("""
            SELECT * FROM matches
            WHERE game_id=? AND entry_fee=? AND winning_price=?
            AND status='waiting' AND player2_id IS NULL
            AND player1_id<>?
            ORDER BY id ASC LIMIT 1
        """, (x.game_id, fee, prize, u["id"])).fetchone()

        if not waiting:
            cur = c.execute("""
                INSERT INTO matches
                (game_id,player1_id,entry_fee,winning_price,app_fee,status,created,updated)
                VALUES(?,?,?,?,?,'waiting',?,?)
            """, (x.game_id, u["id"], fee, prize, app_fee, now, now))
            return {"match_id": cur.lastrowid, "status": "waiting",
                    "message": "Waiting for another player"}

        p1 = c.execute(
            "SELECT id,balance,deposit_balance,withdrawable FROM users WHERE id=?",
            (waiting["player1_id"],)
        ).fetchone()
        p2 = c.execute(
            "SELECT id,balance,deposit_balance,withdrawable FROM users WHERE id=?",
            (u["id"],)
        ).fetchone()

        for player in (p1, p2):
            if not player or player["balance"] < fee:
                raise HTTPException(400, "A player has insufficient wallet balance")
            if player["deposit_balance"] + player["withdrawable"] < fee:
                raise HTTPException(400, "Welcome or bonus money cannot be used for paid matches")

        match_id = waiting["id"]

        for player in (p1, p2):
            uid = player["id"]
            deposit_used = min(player["deposit_balance"], fee)
            winnings_used = fee - deposit_used

            c.execute("""
                UPDATE users
                SET balance=balance-?,
                    deposit_balance=deposit_balance-?,
                    withdrawable=withdrawable-?
                WHERE id=? AND balance>=? AND deposit_balance>=? AND withdrawable>=?
            """, (fee, deposit_used, winnings_used, uid,
                  fee, deposit_used, winnings_used))

            if c.execute("SELECT changes()").fetchone()[0] != 1:
                raise HTTPException(409, "Wallet changed. Please try again.")

            if deposit_used:
                c.execute("""
                    INSERT INTO ledger(user_id,amount,kind,ref,created)
                    VALUES(?,?,?,?,?)
                """, (uid, -deposit_used, "match_entry_deposit",
                      f"MATCH-{match_id}-{uid}-D", now))

            if winnings_used:
                c.execute("""
                    INSERT INTO ledger(user_id,amount,kind,ref,created)
                    VALUES(?,?,?,?,?)
                """, (uid, -winnings_used, "match_entry_winning",
                      f"MATCH-{match_id}-{uid}-W", now))

        c.execute("""
            UPDATE matches
            SET player2_id=?, status='matched', turn_user_id=?,
                state_json=?, updated=?
            WHERE id=? AND status='waiting' AND player2_id IS NULL
        """, (u["id"], waiting["player1_id"], json.dumps(new_ludo_state()), now, match_id))

        if c.execute("SELECT changes()").fetchone()[0] != 1:
            raise HTTPException(409, "Match was taken. Please try again.")

        notice(c, waiting["player1_id"], "Opponent found",
               f"Match #{match_id}: another player joined. Entry fee ৳{fee}.")
        notice(c, u["id"], "Match found",
               f"Match #{match_id} started matching. Entry fee ৳{fee}.")

        return {"match_id": match_id, "status": "matched",
                "message": "Opponent found. Game board is being prepared."}



@app.post("/api/matches/{match_id}/roll")
def roll_ludo_dice(match_id: int, authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    now = datetime.utcnow().isoformat()

    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        m = c.execute("SELECT * FROM matches WHERE id=?", (match_id,)).fetchone()

        if not m:
            raise HTTPException(404, "Match not found")
        if u["id"] not in (m["player1_id"], m["player2_id"]):
            raise HTTPException(403, "Not your match")
        if m["status"] not in ("matched", "playing"):
            raise HTTPException(400, "Match is not active")
        if m["turn_user_id"] != u["id"]:
            raise HTTPException(403, "Not your turn")
        if m["dice_value"] is not None:
            raise HTTPException(400, "Move your token first")

        state = json.loads(m["state_json"] or "{}")
        if "players" not in state:
            state = new_ludo_state()

        slot = "1" if u["id"] == m["player1_id"] else "2"
        dice = secrets.randbelow(6) + 1
        legal = []

        for i, pos in enumerate(state["players"][slot]):
            if pos == -1 and dice == 6:
                legal.append(i)
            elif pos >= 0 and pos + dice <= 56:
                legal.append(i)

        if not legal:
            next_turn = u["id"] if dice == 6 else (
                m["player2_id"] if u["id"] == m["player1_id"]
                else m["player1_id"]
            )
            c.execute("""
                UPDATE matches SET status='playing', state_json=?,
                dice_value=NULL, turn_user_id=?, last_action=?, updated=?
                WHERE id=?
            """, (json.dumps(state), next_turn, "no_move_" + str(dice), now, match_id))
            return {"dice": dice, "legal_moves": [], "turn_user_id": next_turn,
                    "message": "No valid token move"}

        c.execute("""
            UPDATE matches SET status='playing', state_json=?,
            dice_value=?, last_action=?, updated=? WHERE id=?
        """, (json.dumps(state), dice, "dice_" + str(dice), now, match_id))

        return {"dice": dice, "legal_moves": legal, "state": state}


@app.post("/api/matches/{match_id}/move")
def move_ludo_token(match_id: int, token_index: int,
                    authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    now = datetime.utcnow().isoformat()

    if token_index not in range(4):
        raise HTTPException(400, "Invalid token number")

    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        m = c.execute("SELECT * FROM matches WHERE id=?", (match_id,)).fetchone()

        if not m:
            raise HTTPException(404, "Match not found")
        if u["id"] not in (m["player1_id"], m["player2_id"]):
            raise HTTPException(403, "Not your match")
        if m["status"] != "playing":
            raise HTTPException(400, "Match is not playing")
        if m["turn_user_id"] != u["id"]:
            raise HTTPException(403, "Not your turn")
        if m["dice_value"] is None:
            raise HTTPException(400, "Roll the dice first")

        state = json.loads(m["state_json"] or "{}")
        if "players" not in state:
            raise HTTPException(400, "Game state is not ready")

        slot = "1" if u["id"] == m["player1_id"] else "2"
        other = "2" if slot == "1" else "1"
        dice = int(m["dice_value"])
        old_pos = state["players"][slot][token_index]

        if old_pos == -1:
            if dice != 6:
                raise HTTPException(400, "A six is needed to leave home")
            new_pos = 0
        else:
            new_pos = old_pos + dice
            if new_pos > 56:
                raise HTTPException(400, "Exact dice number needed to finish")

        state["players"][slot][token_index] = new_pos
        captured = False

        if 0 <= new_pos <= 51:
            starts = {"1": 0, "2": 26}
            square = (starts[slot] + new_pos) % 52
            safe_squares = {0, 8, 13, 21, 26, 34, 39, 47}

            if square not in safe_squares:
                other_start = starts[other]
                for i, pos in enumerate(state["players"][other]):
                    if 0 <= pos <= 51 and (other_start + pos) % 52 == square:
                        state["players"][other][i] = -1
                        captured = True

        finished = all(pos == 56 for pos in state["players"][slot])
        if finished:
            state["winner"] = u["id"]

            if not m["payout_done"]:
                prize = int(m["winning_price"])
                c.execute("""
                    UPDATE users
                    SET balance=balance+?, withdrawable=withdrawable+?
                    WHERE id=?
                """, (prize, prize, u["id"]))

                if c.execute("SELECT changes()").fetchone()[0] != 1:
                    raise HTTPException(500, "Winner payout failed")

                c.execute("""
                    INSERT INTO ledger(user_id,amount,kind,ref,created)
                    VALUES(?,?,?,?,?)
                """, (u["id"], prize, "match_winning",
                      f"MATCH-{match_id}-PRIZE", now))

                c.execute("""
                    UPDATE matches SET status='completed', winner_id=?,
                    payout_done=1, state_json=?, dice_value=NULL,
                    last_action='winner', updated=? WHERE id=?
                """, (u["id"], json.dumps(state), now, match_id))

                notice(c, u["id"], "You won!",
                       f"Match #{match_id}: Winning Prize ৳{prize} credited.")
                loser_id = m["player2_id"] if u["id"] == m["player1_id"] else m["player1_id"]
                if loser_id:
                    notice(c, loser_id, "Match completed",
                           f"Match #{match_id}: you lost. The winner received ৳{prize}.")
                c.execute("""
                    INSERT OR IGNORE INTO platform_ledger(match_id,amount,kind,created)
                    VALUES(?,?,?,?)
                """, (match_id, int(m["app_fee"]), "platform_fee", now))
            else:
                raise HTTPException(409, "Prize was already paid")

            return {"status": "completed", "winner_id": u["id"],
                    "prize": int(m["winning_price"]), "state": state}

        next_turn = u["id"] if dice == 6 or captured else (
            m["player2_id"] if u["id"] == m["player1_id"]
            else m["player1_id"]
        )

        c.execute("""
            UPDATE matches SET state_json=?, dice_value=NULL,
            turn_user_id=?, last_action=?, updated=? WHERE id=?
        """, (json.dumps(state), next_turn,
              "capture" if captured else "move", now, match_id))

        return {"status": "playing", "state": state,
                "captured": captured, "turn_user_id": next_turn}

@app.get("/api/matches/{match_id}")
def get_match(match_id: int, authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    with db() as c:
        m = c.execute("""
            SELECT m.id,m.game_id,m.player1_id,m.player2_id,m.entry_fee,
                   m.winning_price,m.status,m.winner_id,m.turn_user_id,
                   m.dice_value,m.last_action,m.state_json,m.created,m.updated,
                   p1.username AS player1_name,p2.username AS player2_name
            FROM matches m
            LEFT JOIN users p1 ON p1.id=m.player1_id
            LEFT JOIN users p2 ON p2.id=m.player2_id
            WHERE m.id=?
        """, (match_id,)).fetchone()

        if not m:
            raise HTTPException(404, "Match not found")
        if u["id"] not in (m["player1_id"], m["player2_id"]):
            raise HTTPException(403, "This is not your match")
        return dict(m)


@app.post("/api/matches/{match_id}/leave")
def leave_match(match_id: int, authorization: str = Header(default="")):
    u = get_user(authorization.replace("Bearer ", ""))
    now = datetime.utcnow().isoformat()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        m = c.execute("SELECT * FROM matches WHERE id=?", (match_id,)).fetchone()
        if not m:
            raise HTTPException(404, "Match not found")
        if u["id"] not in (m["player1_id"], m["player2_id"]):
            raise HTTPException(403, "Not your match")
        if m["status"] in ("completed", "cancelled"):
            return {"status": m["status"], "message": "Match already finished"}
        players = [pid for pid in (m["player1_id"], m["player2_id"]) if pid]
        state = json.loads(m["state_json"] or "{}")
        positions = (state.get("players") or {})
        has_moved = any(
            isinstance(positions.get(slot), list) and any(pos >= 0 for pos in positions[slot])
            for slot in ("1", "2")
        )
        if not has_moved:
            refunded = 0
            for uid in players:
                charges = c.execute("""
                    SELECT kind, COALESCE(SUM(-amount),0) AS amount
                    FROM ledger
                    WHERE user_id=? AND ref IN (?,?)
                    AND kind IN ('match_entry_deposit','match_entry_winning')
                    GROUP BY kind
                """, (uid, f"MATCH-{match_id}-{uid}-D", f"MATCH-{match_id}-{uid}-W")).fetchall()
                dep = win = 0
                for row in charges:
                    if row["kind"] == "match_entry_deposit": dep = int(row["amount"])
                    elif row["kind"] == "match_entry_winning": win = int(row["amount"])
                total = dep + win
                if total:
                    c.execute("""
                        UPDATE users SET balance=balance+?,
                            deposit_balance=deposit_balance+?,
                            withdrawable=withdrawable+? WHERE id=?
                    """, (total, dep, win, uid))
                    c.execute("""
                        INSERT INTO ledger(user_id,amount,kind,ref,created)
                        VALUES(?,?,?,?,?)
                    """, (uid, total, "match_refund", f"MATCH-{match_id}-{uid}-REFUND", now))
                    notice(c, uid, "Match cancelled — refund",
                           f"Match #{match_id} cancelled before the first move. ৳{total} has been refunded.")
                    refunded += total
            c.execute("""
                UPDATE matches SET status='cancelled', payout_done=1,
                    dice_value=NULL, last_action='cancelled_refund', updated=?
                WHERE id=?
            """, (now, match_id))
            return {"status": "cancelled", "refunded": refunded,
                    "message": "Match cancelled and entry fees refunded"}
        opponent = m["player2_id"] if u["id"] == m["player1_id"] else m["player1_id"]
        if not opponent:
            raise HTTPException(409, "Opponent is not available")
        if not m["payout_done"]:
            prize = int(m["winning_price"])
            c.execute("""
                UPDATE users SET balance=balance+?, withdrawable=withdrawable+?
                WHERE id=?
            """, (prize, prize, opponent))
            if c.execute("SELECT changes()").fetchone()[0] != 1:
                raise HTTPException(500, "Winner payout failed")
            c.execute("""
                INSERT INTO ledger(user_id,amount,kind,ref,created)
                VALUES(?,?,?,?,?)
            """, (opponent, prize, "match_winning", f"MATCH-{match_id}-PRIZE", now))
            c.execute("""
                UPDATE matches SET status='completed', winner_id=?,
                    payout_done=1, dice_value=NULL, last_action='player_exit',
                    updated=? WHERE id=?
            """, (opponent, now, match_id))
            notice(c, opponent, "You won — opponent left",
                   f"Match #{match_id}: opponent left after play began. ৳{prize} prize credited.")
            c.execute("""
                INSERT OR IGNORE INTO platform_ledger(match_id,amount,kind,created)
                VALUES(?,?,?,?)
            """, (match_id, int(m["app_fee"]), "platform_fee", now))
            notice(c, u["id"], "Match lost",
                   f"Match #{match_id}: you left after the first move. The opponent won.")
        return {"status": "completed", "winner_id": opponent,
                "message": "You left the match; opponent awarded the win"}


@app.get("/api/admin/offers")
def admin_offers(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM offers ORDER BY id DESC").fetchall()]

@app.post("/api/admin/offers")
def create_offer(x: OfferData, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    now = datetime.utcnow().isoformat()
    with db() as c:
        cur = c.execute(
            "INSERT INTO offers(title,description,image,link,expires_at,created) VALUES(?,?,?,?,?,?)",
            (x.title, x.description, x.image, x.link, x.expires_at, now)
        )
        return {"ok": True, "id": cur.lastrowid}

@app.put("/api/admin/offers/{oid}")
def edit_offer(oid: int, x: OfferData, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        cur = c.execute(
            "UPDATE offers SET title=?,description=?,image=?,link=?,expires_at=? WHERE id=?",
            (x.title, x.description, x.image, x.link, x.expires_at, oid)
        )
        if not cur.rowcount:
            raise HTTPException(404, "Offer not found")
    return {"ok": True}

@app.post("/api/admin/offers/{oid}/status")
def offer_status(oid: int, active: int, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    if active not in (0, 1):
        raise HTTPException(400, "Invalid status")
    with db() as c:
        cur = c.execute("UPDATE offers SET active=? WHERE id=?", (active, oid))
        if not cur.rowcount:
            raise HTTPException(404, "Offer not found")
    return {"ok": True}

@app.delete("/api/admin/offers/{oid}")
def delete_offer(oid: int, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        c.execute("DELETE FROM offers WHERE id=?", (oid,))
    return {"ok": True}

@app.get("/api/offers")
def public_offers():
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT id,title,description,image,link,expires_at FROM offers WHERE active=1 AND (expires_at IS NULL OR expires_at='' OR date(expires_at)>=date('now')) ORDER BY id DESC"
        ).fetchall()]

@app.get("/api/admin/referrals")
def admin_referrals(x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    with db() as c:
        total = c.execute("SELECT COUNT(*) FROM referrals").fetchone()[0]
        paid = c.execute("SELECT COUNT(*) FROM referrals WHERE status='paid'").fetchone()[0]
        bonus = c.execute("SELECT COALESCE(SUM(bonus),0) FROM referrals WHERE status='paid'").fetchone()[0]
        return {"total": total, "successful": paid, "bonus_paid": bonus}

# ADMIN NOTICE MANAGEMENT

class NoticeSendData(BaseModel):
    title: str
    body: str
    user_id: int = 0

@app.post("/api/admin/notices")
def admin_send_notice(x: NoticeSendData, x_admin_key: str = Header(default="")):
    admin_auth(x_admin_key)
    title = x.title.strip()
    body = x.body.strip()

    if not title or not body:
        raise HTTPException(400, "Title and message are required")

    with db() as c:
        if x.user_id > 0:
            user = c.execute("SELECT id FROM users WHERE id=?", (x.user_id,)).fetchone()
            if not user:
                raise HTTPException(404, "Customer not found")
            notice(c, x.user_id, title, body)
            return {"ok": True, "sent": 1}

        users = c.execute("SELECT id FROM users").fetchall()
        for user in users:
            notice(c, user["id"], title, body)

    return {"ok": True, "sent": len(users)}

# LUDOWIN GAME ENGINE
def new_ludo_state():
    return {
        "players": {
            "1": [-1, -1, -1, -1],
            "2": [-1, -1, -1, -1]
        },
        "winner": None,
        "consecutive_sixes": 0
    }

