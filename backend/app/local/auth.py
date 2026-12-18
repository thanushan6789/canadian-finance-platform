"""Single-user local auth: Argon2id, hashed session tokens, expiry, lockout, CSRF header."""
import hashlib, hmac, secrets
from datetime import datetime, timedelta, timezone
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import Cookie, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from app.local.config import SESSION_HOURS
from app.local.models import AuthSession, User, AuditLog

ph = PasswordHasher()   # argon2-cffi defaults to Argon2id
COOKIE = "finance_session"
MAX_FAILS, LOCK_MINUTES, MIN_PASSWORD = 5, 15, 12


def _now(): return datetime.now(timezone.utc)
def _h(token: str) -> str: return hashlib.sha256(token.encode()).hexdigest()
def _aware(dt):  # SQLite returns naive datetimes
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_db(request: Request):
    db: Session = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def create_user(db: Session, username: str, password: str) -> User:
    if db.query(User).count() > 0:
        raise HTTPException(409, "already set up")
    if len(password) < MIN_PASSWORD:
        raise HTTPException(422, f"password must be at least {MIN_PASSWORD} characters")
    u = User(username=username.strip(), password_hash=ph.hash(password))
    db.add(u); db.add(AuditLog(actor=u.username, action="user.setup")); db.commit()
    return u


def login(db: Session, username: str, password: str) -> tuple[str, str]:
    u = db.query(User).filter(User.username == username.strip()).one_or_none()
    if u is None:
        ph.hash(password)  # constant-ish time
        raise HTTPException(401, "invalid credentials")
    if _aware(u.locked_until) and _aware(u.locked_until) > _now():
        raise HTTPException(429, "temporarily locked")
    try:
        ph.verify(u.password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        u.failed_logins += 1
        if u.failed_logins >= MAX_FAILS:
            u.locked_until = _now() + timedelta(minutes=LOCK_MINUTES); u.failed_logins = 0
        db.add(AuditLog(actor=u.username, action="login.failed")); db.commit()
        raise HTTPException(401, "invalid credentials")
    u.failed_logins = 0
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=_h(token), user_id=u.id, csrf_token=csrf, expires_at=_now() + timedelta(hours=SESSION_HOURS)))
    db.add(AuditLog(actor=u.username, action="login.ok")); db.commit()
    return token, csrf


def current_user(request: Request, db: Session = Depends(get_db),
                 finance_session: str | None = Cookie(default=None),
                 x_csrf_token: str | None = Header(default=None)) -> User:
    if not finance_session:
        raise HTTPException(401, "not authenticated")
    s = db.get(AuthSession, _h(finance_session))
    if s is None or _aware(s.expires_at) <= _now():
        raise HTTPException(401, "session expired")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if not x_csrf_token or not hmac.compare_digest(x_csrf_token, s.csrf_token):
            raise HTTPException(403, "bad CSRF token")
    return db.get(User, s.user_id)


def logout(db: Session, token: str | None):
    if token:
        s = db.get(AuthSession, _h(token))
        if s: db.delete(s); db.commit()
