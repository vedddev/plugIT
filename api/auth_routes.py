import hashlib
import math
import os
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from api.auth import (SESSION_COOKIE, authenticate_user, create_session, current_user,
                      invite_required, normalize_email, public_user, register_user, revoke_session)
from errors.exceptions import RateLimitError
from rate_limit.limiter import RateLimiter

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Attempts per 15 minutes. The account limit is per address too, so a stranger
# guessing passwords cannot lock the owner out.
account_limiter = RateLimiter(limit=10, window=15 * 60)
address_limiter = RateLimiter(limit=50, window=15 * 60)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=120)
    invite: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: str
    password: str


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=os.getenv("SMARTLLM_ENV", "development").lower() == "production",
                        samesite="lax", max_age=30 * 24 * 60 * 60, path="/")


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, response: Response):
    user = register_user(payload.email, payload.password, payload.name or "", payload.invite)
    set_session_cookie(response, create_session(user["id"]))
    return user


@router.get("/registration")
def registration():
    """Lets the sign-up page say whether an invite is needed."""
    return {"invite_required": invite_required()}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response):
    address = request.client.host if request.client else "unknown"
    account = f"login:{address}:{hashlib.sha256(normalize_email(payload.email).encode()).hexdigest()}"
    try:
        # Counted before the password check, so parallel guesses cannot slip through.
        address_limiter.check(f"login:{address}")
        account_limiter.check(account)
    except RateLimitError as error:
        minutes = math.ceil(error.retry_after / 60)
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Try again in {minutes} minute{'' if minutes == 1 else 's'}.",
            headers={"Retry-After": str(error.retry_after)},
        ) from error
    user = authenticate_user(payload.email, payload.password)
    account_limiter.reset(account)
    set_session_cookie(response, create_session(user["id"]))
    return public_user(user)


@router.get("/me")
def me(user=__import__("fastapi").Depends(current_user)):
    return public_user(user)


@router.post("/logout", status_code=204)
def logout(response: Response, rim_session: str | None = __import__("fastapi").Cookie(default=None)):
    revoke_session(rim_session)
    response.delete_cookie(SESSION_COOKIE, path="/")
