import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User

# 能登录后台的角色；仓管员只能使用库存相关功能
BACKEND_ROLES = ("staff", "admin", "warehouse")


def create_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=settings.TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, hashed: str) -> bool:
    if "$" not in hashed:
        return False
    salt, digest = hashed.split("$", 1)
    calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return hmac.compare_digest(calc, digest)


def _decode(token: str, db: Session) -> User | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        return None
    return user


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:]
    return None


def current_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User:
    token = _bearer(authorization)
    user = _decode(token, db) if token else None
    if not user:
        raise HTTPException(401, "请先登录")
    return user


def optional_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User | None:
    token = _bearer(authorization)
    return _decode(token, db) if token else None


def staff_user(user: User = Depends(current_user)) -> User:
    if user.role not in ("staff", "admin"):
        raise HTTPException(403, "无权限")
    return user


def warehouse_user(user: User = Depends(current_user)) -> User:
    """库存相关接口：仓管员、员工、管理员都可以操作。"""
    if user.role not in BACKEND_ROLES:
        raise HTTPException(403, "无权限")
    return user


def user_from_query_token(token: str, db: Session, roles: tuple[str, ...] = ("staff", "admin")) -> User:
    """打印页等浏览器直接打开的链接，通过 ?token= 鉴权。"""
    user = _decode(token, db)
    if not user or user.role not in roles:
        raise HTTPException(401, "请先登录后台")
    return user
