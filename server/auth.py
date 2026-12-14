import hashlib
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import db, demo

COOKIE = "abo_session"
TTL = 8 * 3600
attempts = defaultdict(deque)
guard = Lock()
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())


class Credentials(BaseModel):
    username: str = Field(max_length=80)
    password: str = Field(max_length=256)


def token_id(token):
    return hashlib.sha256(token.encode()).hexdigest()


def authenticated(request: Request):
    if db.DEMO:
        return "demo"
    ticket = request.cookies.get(COOKIE, "")
    if ticket:
        with db.engine.connect() as c:
            name = c.scalar(
                select(db.sessions.c.username).where(
                    db.sessions.c.id == token_id(ticket), db.sessions.c.expires > int(time.time())
                )
            )
            if name:
                return name
    raise HTTPException(401)


def login(data: Credentials, request: Request, response: Response):
    if db.DEMO:
        raise HTTPException(403)
    now = int(time.time())
    key = request.client.host if request.client else "local"
    with guard:
        log = attempts[key]
        while log and log[0] < now - 300:
            log.popleft()
        if len(log) >= 8:
            raise HTTPException(429)
        log.append(now)
    with db.engine.connect() as c:
        if db.SHOWCASE and not demo.has_seed(c):
            raise HTTPException(503)
        pwd = c.scalar(select(db.users.c.password).where(db.users.c.id == data.username))
    try:
        hasher.verify(pwd or dummy, data.password)
    except VerificationError:
        raise HTTPException(401) from None
    if not pwd:
        raise HTTPException(401)
    with guard:
        attempts.pop(key, None)
    ticket = secrets.token_urlsafe(32)
    with db.engine.begin() as c:
        c.execute(db.sessions.delete().where(db.sessions.c.expires <= now))
        c.execute(
            db.sessions.insert().values(
                id=token_id(ticket), username=data.username, expires=now + TTL
            )
        )
    response.set_cookie(
        COOKIE, ticket, max_age=TTL, secure=db.PROD, httponly=True, samesite="strict"
    )
    return {"user": data.username}


def logout(request: Request, response: Response):
    if not db.DEMO:
        with db.engine.begin() as c:
            c.execute(
                db.sessions.delete().where(
                    db.sessions.c.id == token_id(request.cookies.get(COOKIE, ""))
                )
            )
    response.delete_cookie(COOKIE)
    return {"ok": True}
