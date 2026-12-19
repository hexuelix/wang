"""订单 / 发货 / 签收的状态流转与序列化。"""
import random
import secrets
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Order, Payment, Shipment, ShipmentTrack

ORDER_STATUS = {
    "pending_pay": "待支付",
    "pending_produce": "待生产",
    "producing": "生产中",
    "pending_ship": "待发货",
    "shipping": "配送中",
    "completed": "已完成",
    "cancelled": "已取消",
}
PAY_METHOD = {"wechat": "微信支付", "transfer": "对公转账", "monthly": "月结"}
# 收款记录的方式：月结订单结算时按实际到账方式记录
PAYMENT_METHOD = {"wechat": "微信支付", "transfer": "对公转账", "cash": "现金/其他"}
PAY_STATUS = {
    "unpaid": "未支付",
    "reviewing": "凭证审核中",
    "paid": "已支付",
    "monthly": "月结",
    "refunding": "退款中",
    "refunded": "已退款",
}
SHIP_STATUS = {"pending": "待发货", "departed": "已发车", "in_transit": "运输中", "signed": "已签收"}
SHIP_MODE = {"own": "自有车辆", "ymm": "运满满", "pickup": "客户自提"}
# 未进入生产前允许客户修改/取消
EDITABLE = ("pending_pay", "pending_produce")


def gen_no(prefix: str) -> str:
    return f"{prefix}{datetime.now():%y%m%d%H%M%S}{random.randint(100, 999)}"


def gen_token() -> str:
    return secrets.token_urlsafe(12)[:16]


def fmt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def track(db: Session, shipment: Shipment, event: str, text: str, lat=None, lng=None):
    db.add(ShipmentTrack(shipment_id=shipment.id, event=event, text=text, lat=lat, lng=lng))


def shipment_path(s: Shipment) -> list[list[float]]:
    """按时间顺序的轨迹点 [[lat, lng], ...]，末尾接上最新位置，供地图画线。"""
    path = [[t.lat, t.lng] for t in reversed(s.tracks) if t.lat is not None and t.lng is not None]
    if s.last_lat is not None and s.last_lng is not None and (not path or path[-1] != [s.last_lat, s.last_lng]):
        path.append([s.last_lat, s.last_lng])
    return path


def shipment_brief(s: Shipment | None, with_path: bool = False) -> dict | None:
    if not s:
        return None
    d = {
        "id": s.id,
        "shipment_no": s.shipment_no,
        "mode": s.mode,
        "mode_text": SHIP_MODE.get(s.mode, s.mode),
        "status": s.status,
        "status_text": SHIP_STATUS.get(s.status, s.status),
        "driver_name": s.driver_name,
        "driver_phone": s.driver_phone,
        "plate_no": s.plate_no,
        "eta": s.eta,
        "last_lat": s.last_lat,
        "last_lng": s.last_lng,
        "last_located_at": fmt(s.last_located_at),
        "departed_at": fmt(s.departed_at),
        "signed_at": fmt(s.signed_at),
        "tracks": [
            {"event": t.event, "text": t.text, "lat": t.lat, "lng": t.lng, "time": fmt(t.created_at)}
            for t in s.tracks
            if t.event != "location"
        ],
    }
    if with_path:
        d["path"] = shipment_path(s)
    return d


def order_dict(o: Order, detail: bool = False, with_path: bool = False) -> dict:
    d = {
        "id": o.id,
        "order_no": o.order_no,
        "status": o.status,
        "status_text": ORDER_STATUS.get(o.status, o.status),
        "pay_method": o.pay_method,
        "pay_method_text": PAY_METHOD.get(o.pay_method, o.pay_method),
        "pay_status": o.pay_status,
        "pay_status_text": PAY_STATUS.get(o.pay_status, o.pay_status),
        "total_amount": o.total_amount,
        "item_count": o.item_count,
        "created_at": fmt(o.created_at),
        "editable": o.status in EDITABLE,
        "items": [
            {
                "product_id": i.product_id,
                "name": i.name,
                "spec": i.spec,
                "unit": i.unit,
                "image": i.image,
                "price": i.price,
                "qty": i.qty,
                "amount": i.amount,
            }
            for i in o.items
        ],
    }
    if detail:
        d.update(
            contact_name=o.contact_name,
            contact_phone=o.contact_phone,
            address=o.address,
            lat=o.lat,
            lng=o.lng,
            expected_date=o.expected_date,
            expected_slot=o.expected_slot,
            remark=o.remark,
            cancel_reason=o.cancel_reason,
            paid_at=fmt(o.paid_at),
            shipped_at=fmt(o.shipped_at),
            completed_at=fmt(o.completed_at),
            cancelled_at=fmt(o.cancelled_at),
            shipment=shipment_brief(o.shipment, with_path),
            sign={
                "type": o.sign_type,
                "photos": o.sign_photos or [],
                "customer_sign": o.customer_sign,
                "customer_signed_at": fmt(o.customer_signed_at),
                "driver_sign": o.driver_sign,
                "signer_name": o.signer_name,
                "remark": o.sign_remark,
            },
            payments=[
                {
                    "method": p.method,
                    "amount": p.amount,
                    "status": p.status,
                    "voucher": p.voucher,
                    "remark": p.remark,
                    "time": fmt(p.created_at),
                }
                for p in o.payments
            ],
        )
    return d


def mark_paid(db: Session, order: Order, trade_no: str = "", method: str = "wechat"):
    """只把该支付方式最新的一笔待支付记为成功，其余待支付的关闭，避免同一订单重复记收款。"""
    if order.status != "pending_pay":
        return
    now = datetime.now()
    order.pay_status = "paid"
    order.paid_at = now
    order.status = "pending_produce"
    hit = next((p for p in order.payments if p.status == "pending" and p.method == method), None)
    for p in order.payments:
        if p is hit:
            p.status, p.confirmed_at = "success", now
            p.trade_no = trade_no or p.trade_no
        elif p.status == "pending":
            p.status = "closed"


def net_paid(order: Order) -> int:
    """订单实收（收款减退款），单位分。"""
    return sum(p.amount for p in order.payments if p.status in ("success", "refunded"))


def record_refund(db: Session, order: Order, operator_id: int | None, remark: str = ""):
    """退款记一笔负数流水，原收款记录保持不变，收款报表按日期即可算出净额。"""
    amount = net_paid(order)
    if amount <= 0:
        return
    paid = next((p for p in order.payments if p.status == "success"), None)
    now = datetime.now()
    db.add(Payment(order_id=order.id, method=paid.method if paid else order.pay_method, amount=-amount,
                   status="refunded", trade_no=paid.trade_no if paid else "", remark=remark[:200],
                   operator_id=operator_id, created_at=now, confirmed_at=now))


def customer_sign(db: Session, order: Order, signature: str, signer_name: str):
    """客户在自己手机上签字（扫司机出示的签收码，或在订单详情里签收）。"""
    if order.status != "shipping":
        raise HTTPException(400, "订单当前不在配送中，无法签收")
    if not signature:
        raise HTTPException(400, "请先签名")
    order.customer_sign = signature
    order.customer_signed_at = datetime.now()
    order.signer_name = signer_name or order.signer_name
    if order.shipment:
        track(db, order.shipment, "note", f"客户 {order.signer_name or ''} 已在手机上签字（{order.order_no}）")


def complete_sign(
    db: Session,
    order: Order,
    sign_type: str,
    photos: list[str],
    customer_signature: str,
    driver_signature: str,
    signer_name: str,
    remark: str,
    lat: float | None,
    lng: float | None,
):
    """司机端完成签收。纸质单需上传照片；电子签收需客户签名 + 司机签名。"""
    if order.status != "shipping":
        raise HTTPException(400, "订单当前不在配送中，无法签收")
    if sign_type == "paper":
        if not photos:
            raise HTTPException(400, "请上传客户签字的纸质签收单照片")
        order.sign_photos = photos
    elif sign_type == "electronic":
        if customer_signature:
            order.customer_sign = customer_signature
            order.customer_signed_at = datetime.now()
        if not order.customer_sign:
            raise HTTPException(400, "客户尚未签字")
        if not driver_signature:
            raise HTTPException(400, "请司机签字确认")
        order.driver_sign = driver_signature
        order.sign_photos = photos or []
    else:
        raise HTTPException(400, "签收方式不正确")

    now = datetime.now()
    order.sign_type = sign_type
    order.signer_name = signer_name or order.signer_name
    order.sign_remark = remark
    order.sign_lat, order.sign_lng = lat, lng
    order.status = "completed"
    order.completed_at = now

    s = order.shipment
    if s:
        kind = "纸质签收单" if sign_type == "paper" else "电子签名"
        track(db, s, "sign", f"{order.contact_name} 已签收（{kind}）", lat, lng)
        if all(o.status in ("completed", "cancelled") for o in s.orders):
            s.status = "signed"
            s.signed_at = now
            track(db, s, "note", "本车全部订单已签收，运输完成")
