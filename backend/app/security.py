import re
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)


def normalize_phone(raw: str) -> str:
    """Accept 07XX, 01XX, +254..., 254... and return 2547XXXXXXXX / 2541XXXXXXXX."""
    p = re.sub(r"[\s\-()]", "", raw or "")
    if p.startswith("+"):
        p = p[1:]
    if p.startswith("0") and len(p) == 10:
        p = "254" + p[1:]
    elif len(p) == 9 and p[0] in "71":
        p = "254" + p
    if not re.fullmatch(r"254[17]\d{8}", p):
        raise HTTPException(422, "Enter a valid Kenyan phone number, like 0712 345 678")
    return p


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def make_token(user: User) -> str:
    s = get_settings()
    payload = {"sub": str(user.id), "role": user.role,
               "exp": datetime.now(timezone.utc) + timedelta(days=s.token_days)}
    return jwt.encode(payload, s.secret_key, algorithm="HS256")


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in")
    try:
        data = jwt.decode(cred.credentials, get_settings().secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again")
    user = db.get(User, int(data["sub"]))
    if not user or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not active")
    return user


def require(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this")
        return user
    return dep


# Simple login throttle: 5 failures locks the phone number for 15 minutes (per process).
_fails: dict[str, list[float]] = {}


def check_login_allowed(phone: str) -> None:
    recent = [t for t in _fails.get(phone, []) if t > time.time() - 900]
    _fails[phone] = recent
    if len(recent) >= 5:
        raise HTTPException(429, "Too many wrong attempts. Try again in 15 minutes")


def record_login_failure(phone: str) -> None:
    _fails.setdefault(phone, []).append(time.time())


def clear_login_failures(phone: str) -> None:
    _fails.pop(phone, None)
