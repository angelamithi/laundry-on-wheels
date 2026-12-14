from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import (check_login_allowed, clear_login_failures, current_user, hash_password, make_token,
                        normalize_phone, record_login_failure, verify_password)
from ..serialize import user_out

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Signup(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    password: str = Field(min_length=8, max_length=72)


class Login(BaseModel):
    phone: str
    password: str = Field(max_length=72)


@router.post("/signup")
def signup(body: Signup, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(409, "This phone number already has an account. Sign in instead")
    u = User(name=body.name.strip(), phone=phone, password_hash=hash_password(body.password), role="customer")
    db.add(u)
    db.commit()
    return {"token": make_token(u), "user": user_out(u)}


@router.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    check_login_allowed(phone)
    u = db.scalar(select(User).where(User.phone == phone))
    if not u or not verify_password(body.password, u.password_hash):
        record_login_failure(phone)
        raise HTTPException(401, "Wrong phone number or password")
    if not u.active:
        raise HTTPException(403, "This account has been switched off. Contact Laundry on Wheels")
    clear_login_failures(phone)
    return {"token": make_token(u), "user": user_out(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
