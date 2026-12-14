"""Single-admin login with password hashes and revocable database sessions."""

import hashlib
import os
import secrets
from collections import defaultdict, deque
from datetime import timedelta, timezone
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlmodel import Session, select

from .config import BASE_URL
from .database import engine, get_session
from .models import Session as LoginSession
from .models import User, new_session_token, utcnow

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE_NAME = "mailphish_session"
SESSION_SECONDS = 8 * 60 * 60
_login_attempts = defaultdict(deque)
_attempts_lock = Lock()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return f"scrypt${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, salt, _ = encoded.split("$")
        return algorithm == "scrypt" and secrets.compare_digest(password_hash(password, salt), encoded)
    except (ValueError, TypeError):
        return False


_DUMMY_HASH = password_hash("invalid-password")


def initialize_admin() -> None:
    """Provision/update the configured account; invalidate sessions on changes."""
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not password:
        return  # Existing accounts still work; fresh installs remain locked.
    if len(password) < 12 or len(password) > 1024:
        raise ValueError("ADMIN_PASSWORD must contain between 12 and 1024 characters.")
    email = os.environ.get("ADMIN_EMAIL", "admin@example.com").strip().lower()
    if not email or "@" not in email:
        raise ValueError("ADMIN_EMAIL must be an email address.")
    with Session(engine) as session:
        users = session.exec(select(User)).all()
        admin = next((user for user in users if user.email == email), None)
        for user in users:
            if user.email != email:
                user.is_active = False
                session.add(user)
                session.exec(delete(LoginSession).where(LoginSession.user_id == user.id))
        if admin is None:
            admin = User(email=email, hashed_password=password_hash(password))
        elif not admin.is_active or not verify_password(password, admin.hashed_password):
            admin.hashed_password = password_hash(password)
            session.exec(delete(LoginSession).where(LoginSession.user_id == admin.id))
        admin.is_active = True
        session.add(admin)
        session.commit()


def require_same_origin(request: Request) -> None:
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if (origin and origin != BASE_URL) or request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "Požadavek musí pocházet z této aplikace.")


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def require_admin(request: Request, response: Response, session: Session = Depends(get_session)) -> User:
    require_same_origin(request)
    token = request.cookies.get(COOKIE_NAME)
    if token:
        login = session.exec(select(LoginSession).where(LoginSession.token == token_hash(token))).first()
        if login:
            expiry = login.expires_at
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry > utcnow() and login.user and login.user.is_active:
                response.headers["Cache-Control"] = "no-store"
                return login.user
            session.delete(login)
            session.commit()
    raise HTTPException(401, "Přihlaste se do administrace.")


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def check_login_rate(request: Request) -> None:
    """Limit login attempts per direct client IP (single-process prototype)."""
    now = monotonic()
    address = request.client.host if request.client else "unknown"
    with _attempts_lock:
        for key in list(_login_attempts):
            while _login_attempts[key] and _login_attempts[key][0] <= now - 60:
                _login_attempts[key].popleft()
            if not _login_attempts[key]:
                del _login_attempts[key]
        if len(_login_attempts[address]) >= 10:
            raise HTTPException(429, "Příliš mnoho pokusů. Zkuste to za minutu.", headers={"Retry-After": "60"})
        _login_attempts[address].append(now)


@router.post("/login", dependencies=[Depends(require_same_origin)])
def login(payload: LoginRequest, request: Request, response: Response, session: Session = Depends(get_session)):
    check_login_rate(request)
    admin = session.exec(select(User).where(User.email == payload.email.strip().lower(), User.is_active == True)).first()
    # Verify a dummy hash as well so an unknown email still incurs hash work.
    encoded = admin.hashed_password if admin else _DUMMY_HASH
    valid = verify_password(payload.password, encoded)
    if not admin or not valid:
        raise HTTPException(401, "Nesprávný e-mail nebo heslo.")
    previous = request.cookies.get(COOKIE_NAME)
    if previous:
        session.exec(delete(LoginSession).where(LoginSession.token == token_hash(previous)))
    session.exec(delete(LoginSession).where(LoginSession.expires_at <= utcnow()))
    token = new_session_token()
    session.add(LoginSession(user_id=admin.id, token=token_hash(token), expires_at=utcnow() + timedelta(seconds=SESSION_SECONDS)))
    admin.last_login_at = utcnow()
    session.add(admin)
    session.commit()
    response.set_cookie(COOKIE_NAME, token, max_age=SESSION_SECONDS, httponly=True,
                        secure=BASE_URL.startswith("https://"), samesite="strict", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"email": admin.email}


@router.get("/me")
def me(response: Response, admin: User = Depends(require_admin)):
    response.headers["Cache-Control"] = "no-store"
    return {"email": admin.email}


@router.post("/logout", status_code=204, dependencies=[Depends(require_same_origin)])
def logout(request: Request, response: Response, session: Session = Depends(get_session)):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        session.exec(delete(LoginSession).where(LoginSession.token == token_hash(token)))
        session.commit()
    response.delete_cookie(COOKIE_NAME, path="/", secure=BASE_URL.startswith("https://"), httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
