"""Accounts, sessions and notifications. SQLite + standard library only (no new packages)."""
import contextlib, hashlib, hmac, json, os, pathlib, re, secrets, sqlite3, time
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

DB_PATH = pathlib.Path(__file__).parent / "kisanseva.db"
SESSION_DAYS = 30
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILS, FAIL_WINDOW = 5, 600  # 5 wrong passwords per 10 minutes
_fails = {}
router = APIRouter(prefix="/api")

@contextlib.contextmanager
def conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    with conn() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            pw_salt BLOB NOT NULL, pw_hash BLOB NOT NULL, created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            text TEXT NOT NULL, created REAL NOT NULL, is_read INTEGER NOT NULL DEFAULT 0);
        """)

def _pw(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)

def _sha(token):
    return hashlib.sha256(token.encode()).hexdigest()

def _email(value):
    e = value.strip().lower()
    if len(e) > 254 or not EMAIL_RE.match(e):
        raise HTTPException(400, "Please enter a valid email address.")
    return e

def _start_session(con, user_id, request, response):
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions VALUES(?,?,?)", (_sha(token), user_id, time.time() + SESSION_DAYS * 86400))
    response.set_cookie("session", token, max_age=SESSION_DAYS * 86400, httponly=True,
                        samesite="lax", secure=request.url.scheme == "https")

def current_user(request):
    token = request.cookies.get("session")
    if not token:
        return None
    with conn() as con:
        row = con.execute("SELECT u.id, u.name, u.email FROM sessions s JOIN users u ON u.id = s.user_id "
                          "WHERE s.token_hash = ? AND s.expires > ?", (_sha(token), time.time())).fetchone()
    return dict(row) if row else None

def add_notification(user_id, text):
    with conn() as con:
        con.execute("INSERT INTO notifications(user_id, text, created) VALUES(?,?,?)", (user_id, text, time.time()))
        con.execute("DELETE FROM notifications WHERE user_id = ? AND id NOT IN "
                    "(SELECT id FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 50)", (user_id, user_id))

class Register(BaseModel):
    name: str
    email: str
    password: str

class Login(BaseModel):
    email: str
    password: str

@router.post("/register")
def register(body: Register, request: Request, response: Response):
    name = body.name.strip()
    if not 1 <= len(name) <= 60:
        raise HTTPException(400, "Please enter your name.")
    email = _email(body.email)
    if not 8 <= len(body.password) <= 128:
        raise HTTPException(400, "Password must be 8 to 128 characters.")
    salt = os.urandom(16)
    with conn() as con:
        try:
            cur = con.execute("INSERT INTO users(name, email, pw_salt, pw_hash, created) VALUES(?,?,?,?,?)",
                              (name, email, salt, _pw(body.password, salt), time.time()))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "An account with this email already exists. Please sign in.")
        uid = cur.lastrowid
        con.execute("INSERT INTO notifications(user_id, text, created) VALUES(?,?,?)",
                    (uid, json.dumps({"k": "nWelcome", "name": name}, ensure_ascii=False), time.time()))
        _start_session(con, uid, request, response)
    return {"user": {"id": uid, "name": name, "email": email}}

@router.post("/login")
def login(body: Login, request: Request, response: Response):
    email = body.email.strip().lower()
    key = (request.client.host if request.client else "?", email)
    now = time.time()
    recent = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW]
    if len(recent) >= MAX_FAILS:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes and try again.")
    with conn() as con:
        row = con.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        salt = row["pw_salt"] if row else b"\0" * 16
        ok = hmac.compare_digest(_pw(body.password, salt), row["pw_hash"] if row else b"\0" * 32) and row is not None
        if not ok:
            _fails[key] = recent + [now]
            raise HTTPException(401, "Incorrect email or password.")
        _fails.pop(key, None)
        _start_session(con, row["id"], request, response)
    return {"user": {"id": row["id"], "name": row["name"], "email": row["email"]}}

@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get("session")
    if token:
        with conn() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_sha(token),))
    response.delete_cookie("session")
    return {"ok": True}

@router.get("/me")
def me(request: Request):
    return {"user": current_user(request)}

@router.get("/notifications")
def notifications(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(401, "Please sign in.")
    with conn() as con:
        rows = con.execute("SELECT id, text, created, is_read FROM notifications WHERE user_id = ? "
                           "ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        unread = con.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user["id"],)).fetchone()[0]
    return {"unread": unread, "items": [{"id": r["id"], "text": r["text"], "created": r["created"], "read": bool(r["is_read"])} for r in rows]}

@router.post("/notifications/read")
def mark_read(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(401, "Please sign in.")
    with conn() as con:
        con.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    return {"ok": True}
