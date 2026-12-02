"""司机运输流程：扫发货单小程序码 → 接单 → 装车发车 → 运输中上报位置 → 逐单签收。"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Order, Shipment, ShipmentTrack, User
from ..security import current_user
from ..services import qr, storage
from ..services.inventory import deduct_for_shipment
from ..services.orders import (
    ORDER_STATUS,
    SHIP_MODE,
    SHIP_STATUS,
    complete_sign,
    customer_sign,
    fmt,
    shipment_brief,
    track,
)

router = APIRouter(prefix="/api", tags=["司机运输与签收"])

UPLOAD_FOLDERS = {"receipt", "sign", "voucher", "avatar", "product", "misc"}


@router.post("/upload", tags=["上传"])
async def upload(folder: str = "misc", file: UploadFile = File(...), user: User = Depends(current_user)):
    if folder not in UPLOAD_FOLDERS:
        folder = "misc"
    return {"url": await storage.save(file, folder)}


def stop_dict(o: Order) -> dict:
    """司机视角的一个配送点（不展示金额）。"""
    return {
        "id": o.id,
        "order_no": o.order_no,
        "status": o.status,
        "status_text": ORDER_STATUS.get(o.status, o.status),
        "contact_name": o.contact_name,
        "contact_phone": o.contact_phone,
        "address": o.address,
        "lat": o.lat,
        "lng": o.lng,
        "remark": o.remark,
        "expected_date": o.expected_date,
        "expected_slot": o.expected_slot,
        "item_count": o.item_count,
        "items": [{"name": i.name, "spec": i.spec, "unit": i.unit, "qty": i.qty} for i in o.items],
        "sign": {
            "type": o.sign_type,
            "photos": o.sign_photos or [],
            "customer_sign": o.customer_sign,
            "customer_signed_at": fmt(o.customer_signed_at),
            "driver_sign": o.driver_sign,
            "signer_name": o.signer_name,
            "completed_at": fmt(o.completed_at),
        },
    }


def shipment_detail(s: Shipment, user: User) -> dict:
    orders = [o for o in s.orders if o.status != "cancelled"]
    return {
        **shipment_brief(s, with_path=True),
        "remark": s.remark,
        "created_at": fmt(s.created_at),
        "is_mine": s.driver_id == user.id,
        "claimed": s.driver_id is not None,
        "stops": [stop_dict(o) for o in orders],
        "stop_count": len(orders),
        "signed_count": sum(1 for o in orders if o.status == "completed"),
        "item_total": sum(o.item_count for o in orders),
    }


def _by_token(db: Session, token: str) -> Shipment:
    s = db.scalar(select(Shipment).where(Shipment.token == token))
    if not s:
        raise HTTPException(404, "发货单不存在或二维码已失效")
    return s


def _mine(db: Session, user: User, sid: int) -> Shipment:
    s = db.get(Shipment, sid)
    if not s or s.driver_id != user.id:
        raise HTTPException(404, "运输任务不存在")
    return s


def _my_order(db: Session, user: User, oid: int) -> Order:
    o = db.get(Order, oid)
    if not o or not o.shipment or o.shipment.driver_id != user.id:
        raise HTTPException(404, "配送订单不存在")
    return o


@router.get("/driver/scan/{token}")
def scan(token: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _by_token(db, token)
    return {
        **shipment_detail(s, user),
        "claimed_by_other": s.driver_id is not None and s.driver_id != user.id,
        "profile": {"driver_name": user.driver_name or user.contact_name,
                    "driver_phone": user.driver_phone or user.phone, "plate_no": user.plate_no},
    }


class ClaimIn(BaseModel):
    driver_name: str
    driver_phone: str
    plate_no: str = ""


@router.post("/driver/scan/{token}/claim")
def claim(token: str, body: ClaimIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _by_token(db, token)
    if s.driver_id and s.driver_id != user.id:
        raise HTTPException(409, "该发货单已被其他司机接单，如有疑问请联系发货员")
    if s.status == "signed":
        raise HTTPException(400, "该发货单已完成")
    name, phone, plate = body.driver_name.strip(), body.driver_phone.strip(), body.plate_no.strip().upper()
    if not name or not (phone.isdigit() and len(phone) == 11):
        raise HTTPException(400, "请填写姓名和正确的手机号")
    first = s.driver_id is None
    s.driver_id, s.driver_name, s.driver_phone, s.plate_no = user.id, name, phone, plate
    user.is_driver, user.driver_name, user.driver_phone, user.plate_no = True, name, phone, plate
    if first:
        s.claimed_at = datetime.now()
        track(db, s, "claim", f"司机 {name}（{plate or '未填车牌'}）已接单")
    db.commit()
    return shipment_detail(s, user)


@router.get("/driver/shipments")
def my_shipments(active: bool = True, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Shipment).where(Shipment.driver_id == user.id)
    q = q.where(Shipment.status != "signed") if active else q.where(Shipment.status == "signed")
    rows = db.scalars(q.order_by(Shipment.id.desc()).limit(50))
    result = []
    for s in rows:
        orders = [o for o in s.orders if o.status != "cancelled"]
        result.append({
            "id": s.id,
            "shipment_no": s.shipment_no,
            "status": s.status,
            "status_text": SHIP_STATUS.get(s.status, s.status),
            "mode_text": SHIP_MODE.get(s.mode, s.mode),
            "plate_no": s.plate_no,
            "stop_count": len(orders),
            "signed_count": sum(1 for o in orders if o.status == "completed"),
            "first_address": orders[0].address if orders else "",
            "created_at": fmt(s.created_at),
            "signed_at": fmt(s.signed_at),
        })
    return result


@router.get("/driver/shipments/{sid}")
def shipment(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return shipment_detail(_mine(db, user, sid), user)


class LocIn(BaseModel):
    lat: float | None = None
    lng: float | None = None


@router.post("/driver/shipments/{sid}/depart")
def depart(sid: int, body: LocIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _mine(db, user, sid)
    if s.status != "pending":
        raise HTTPException(400, "已发车")
    orders = [o for o in s.orders if o.status != "cancelled"]
    not_ready = [o.order_no for o in orders if o.status not in ("pending_ship", "producing", "pending_produce")]
    if not_ready:
        raise HTTPException(400, f"订单状态异常，无法发车：{', '.join(not_ready)}")
    now = datetime.now()
    s.status, s.departed_at = "departed", now
    if body.lat is not None:
        s.last_lat, s.last_lng, s.last_located_at = body.lat, body.lng, now
    for o in orders:
        o.status, o.shipped_at = "shipping", now
    track(db, s, "depart", "货物已装车，车辆已出发", body.lat, body.lng)
    deduct_for_shipment(db, s)
    db.commit()
    return shipment_detail(s, user)


@router.post("/driver/shipments/{sid}/location")
def location(sid: int, body: LocIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _mine(db, user, sid)
    if s.status not in ("departed", "in_transit") or body.lat is None:
        return {"ok": False}
    now = datetime.now()
    if s.status == "departed":
        s.status = "in_transit"
        track(db, s, "note", "运输中", body.lat, body.lng)
    # 实时位置每次都更新；轨迹点最多 30 秒记录一次（按上一个轨迹点算，不能按 last_located_at，否则上报频繁时永远不落点）
    last_point = db.scalar(
        select(func.max(ShipmentTrack.created_at)).where(
            ShipmentTrack.shipment_id == s.id, ShipmentTrack.lat.is_not(None)
        )
    )
    if not last_point or now - last_point >= timedelta(seconds=30):
        track(db, s, "location", "", body.lat, body.lng)
    s.last_lat, s.last_lng, s.last_located_at = body.lat, body.lng, now
    db.commit()
    return {"ok": True}


@router.get("/driver/orders/{oid}")
def stop(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _my_order(db, user, oid)
    return {**stop_dict(o), "shipment_id": o.shipment_id, "shipment_status": o.shipment.status}


@router.get("/driver/orders/{oid}/sign-code")
def sign_code(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """司机出示签收码，客户用自己的微信扫码后在手机上签字。"""
    o = _my_order(db, user, oid)
    if o.status != "shipping":
        raise HTTPException(400, "订单不在配送中")
    return {"qrcode": qr.make_data_uri("sign", o.sign_token), "token": o.sign_token}


class DriverSignIn(BaseModel):
    sign_type: str
    photos: list[str] = []
    customer_sign: str = ""
    driver_sign: str = ""
    signer_name: str = ""
    remark: str = ""
    lat: float | None = None
    lng: float | None = None


@router.post("/driver/orders/{oid}/sign")
def driver_sign(oid: int, body: DriverSignIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _my_order(db, user, oid)
    complete_sign(db, o, body.sign_type, body.photos[:9], body.customer_sign, body.driver_sign,
                  body.signer_name.strip(), body.remark.strip()[:200], body.lat, body.lng)
    db.commit()
    return {**stop_dict(o), "shipment_id": o.shipment_id, "shipment_status": o.shipment.status}


# ---------- 收货人扫司机出示的签收码签字 ----------


def _by_sign_token(db: Session, token: str) -> Order:
    o = db.scalar(select(Order).where(Order.sign_token == token))
    if not o:
        raise HTTPException(404, "签收码无效")
    return o


@router.get("/sign/{token}")
def sign_info(token: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _by_sign_token(db, token)
    s = o.shipment
    return {
        **stop_dict(o),
        "driver_name": s.driver_name if s else "",
        "plate_no": s.plate_no if s else "",
        "default_signer": user.contact_name or "",
    }


class CustomerSignIn(BaseModel):
    signature: str
    signer_name: str = ""


@router.post("/sign/{token}")
def sign_submit(token: str, body: CustomerSignIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _by_sign_token(db, token)
    if not body.signer_name.strip():
        raise HTTPException(400, "请填写签收人姓名")
    customer_sign(db, o, body.signature, body.signer_name.strip())
    db.commit()
    return stop_dict(o)
