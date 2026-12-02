from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Order, User
from ..security import BACKEND_ROLES, create_token, current_user, hash_password, verify_password
from ..services import wechat

router = APIRouter(prefix="/api", tags=["登录与用户"])


def user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "nickname": u.nickname,
        "avatar": u.avatar,
        "phone": u.phone,
        "company": u.company,
        "contact_name": u.contact_name,
        "role": u.role,
        "is_driver": u.is_driver,
        "driver_name": u.driver_name,
        "driver_phone": u.driver_phone,
        "plate_no": u.plate_no,
        "level_name": u.level.name if u.level else "普通",
        "monthly_credit": u.monthly_credit,
    }


class WxLoginIn(BaseModel):
    code: str = ""
    # 开发模式下由前端生成并缓存的设备标识，用来模拟 openid
    dev_openid: str = ""


@router.post("/auth/wx-login")
def wx_login(body: WxLoginIn, db: Session = Depends(get_db)):
    if settings.wx_enabled:
        if not body.code:
            raise HTTPException(400, "缺少 code")
        openid = wechat.code2session(body.code)["openid"]
    elif settings.DEBUG:
        if not body.dev_openid:
            raise HTTPException(400, "开发模式需要 dev_openid")
        openid = f"dev_{body.dev_openid[:40]}"
    else:
        raise HTTPException(500, "未配置小程序 AppID")

    user = db.scalar(select(User).where(User.openid == openid))
    if not user:
        user = User(openid=openid, nickname="微信用户")
        db.add(user)
        db.commit()
    if not user.is_active:
        raise HTTPException(403, "账号已停用")
    return {"token": create_token(user), "user": user_dict(user)}


class PhoneIn(BaseModel):
    code: str = ""
    phone: str = ""


@router.post("/auth/phone")
def bind_phone(body: PhoneIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.code and settings.wx_enabled:
        phone = wechat.phone_number(body.code)
    elif body.phone:
        phone = body.phone.strip()
    else:
        raise HTTPException(400, "请提供手机号")
    if not (phone.isdigit() and len(phone) == 11):
        raise HTTPException(400, "手机号格式不正确")
    user.phone = phone
    db.commit()
    return user_dict(user)


class AdminLoginIn(BaseModel):
    phone: str
    password: str


@router.post("/admin/login", tags=["后台"])
def admin_login(body: AdminLoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == body.phone, User.role.in_(BACKEND_ROLES)))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(400, "账号或密码错误")
    if not user.is_active:
        raise HTTPException(403, "账号已停用")
    return {"token": create_token(user), "user": user_dict(user)}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    counts = dict(
        db.execute(
            select(Order.status, func.count()).where(Order.user_id == user.id).group_by(Order.status)
        ).all()
    )
    return {**user_dict(user), "order_counts": counts}


class ProfileIn(BaseModel):
    nickname: str | None = None
    avatar: str | None = None
    company: str | None = None
    contact_name: str | None = None


@router.put("/me")
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v.strip())
    db.commit()
    return user_dict(user)


class PasswordIn(BaseModel):
    password: str


@router.put("/me/password", tags=["后台"])
def set_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role not in BACKEND_ROLES:
        raise HTTPException(403, "无权限")
    if len(body.password) < 6:
        raise HTTPException(400, "密码至少 6 位")
    user.password_hash = hash_password(body.password)
    db.commit()
    return {"ok": True}
