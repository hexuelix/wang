from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Address, CartItem, Order, OrderItem, Payment, Product, User
from ..security import current_user
from ..services import wxpay
from ..services.orders import EDITABLE, customer_sign, gen_no, gen_token, mark_paid, order_dict
from ..services.pricing import price_map

router = APIRouter(prefix="/api/orders", tags=["订单与支付"])


class LineIn(BaseModel):
    product_id: int
    qty: int = Field(gt=0, le=9999)


class PreviewIn(BaseModel):
    items: list[LineIn]


def _price_lines(db: Session, user: User, lines: list[LineIn]):
    if not lines:
        raise HTTPException(400, "请选择商品")
    merged: dict[int, int] = {}
    for line in lines:
        merged[line.product_id] = merged.get(line.product_id, 0) + line.qty
    products = list(db.scalars(select(Product).where(Product.id.in_(merged))))
    if len(products) != len(merged):
        raise HTTPException(400, "部分商品不存在")
    prices = price_map(db, user, products)
    result, total = [], 0
    for p in products:
        qty = merged[p.id]
        if not p.on_sale or p.stock_status == "out":
            raise HTTPException(400, f"「{p.name}」暂不可购买")
        if qty < p.min_qty:
            raise HTTPException(400, f"「{p.name}」{p.min_qty}{p.unit}起订")
        amount = prices[p.id] * qty
        total += amount
        result.append((p, prices[p.id], qty, amount))
    min_amount = user.level.min_order_amount if user.level else 0
    return result, total, min_amount


@router.post("/preview")
def preview(body: PreviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    lines, total, min_amount = _price_lines(db, user, body.items)
    return {
        "items": [
            {"product_id": p.id, "name": p.name, "spec": p.spec, "unit": p.unit, "image": p.image,
             "price": price, "qty": qty, "amount": amount}
            for p, price, qty, amount in lines
        ],
        "total": total,
        "min_order_amount": min_amount,
        "monthly_credit": user.monthly_credit,
    }


class CreateIn(BaseModel):
    items: list[LineIn]
    address_id: int
    expected_date: str = ""
    expected_slot: str = ""
    remark: str = Field("", max_length=200)
    pay_method: str = "wechat"


@router.post("")
def create(body: CreateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.pay_method not in ("wechat", "transfer", "monthly"):
        raise HTTPException(400, "支付方式不正确")
    if not user.phone:
        raise HTTPException(400, "请先绑定手机号")
    if body.pay_method == "monthly" and not user.monthly_credit:
        raise HTTPException(400, "您还不是月结客户，请联系业务员开通")
    addr = db.get(Address, body.address_id)
    if not addr or addr.user_id != user.id:
        raise HTTPException(400, "请选择收货地址")
    lines, total, min_amount = _price_lines(db, user, body.items)
    if total < min_amount:
        raise HTTPException(400, f"起订金额为 ¥{min_amount / 100:.2f}")

    monthly = body.pay_method == "monthly"
    order = Order(
        order_no=gen_no("MX"),
        user_id=user.id,
        status="pending_produce" if monthly else "pending_pay",
        pay_method=body.pay_method,
        pay_status="monthly" if monthly else "unpaid",
        total_amount=total,
        item_count=sum(q for _, _, q, _ in lines),
        contact_name=addr.name,
        contact_phone=addr.phone,
        address=f"{addr.region}{addr.detail}",
        lat=addr.lat,
        lng=addr.lng,
        expected_date=body.expected_date,
        expected_slot=body.expected_slot,
        remark=body.remark.strip(),
        sign_token=gen_token(),
        items=[
            OrderItem(product_id=p.id, name=p.name, spec=p.spec, unit=p.unit, image=p.image,
                      price=price, qty=qty, amount=amount)
            for p, price, qty, amount in lines
        ],
    )
    db.add(order)
    # 下单后从购物车移除对应商品
    ids = [p.id for p, *_ in lines]
    for c in db.scalars(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id.in_(ids))):
        db.delete(c)
    db.commit()
    return order_dict(order, detail=True)


def _own(db: Session, user: User, oid: int) -> Order:
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "订单不存在")
    return o


@router.get("")
def list_orders(
    status: str = "",
    page: int = 1,
    size: int = 20,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = select(Order).where(Order.user_id == user.id)
    if status:
        q = q.where(Order.status.in_(status.split(",")))
    q = q.order_by(Order.id.desc()).offset((max(page, 1) - 1) * size).limit(min(size, 50))
    return [order_dict(o) for o in db.scalars(q)]


@router.get("/{oid}")
def detail(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return order_dict(_own(db, user, oid), detail=True, with_path=True)


class EditIn(BaseModel):
    address_id: int | None = None
    expected_date: str | None = None
    expected_slot: str | None = None
    remark: str | None = Field(None, max_length=200)


@router.put("/{oid}")
def edit(oid: int, body: EditIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own(db, user, oid)
    if o.status not in EDITABLE:
        raise HTTPException(400, "订单已进入生产，无法修改，请联系客服")
    if body.address_id:
        addr = db.get(Address, body.address_id)
        if not addr or addr.user_id != user.id:
            raise HTTPException(400, "地址不存在")
        o.contact_name, o.contact_phone = addr.name, addr.phone
        o.address, o.lat, o.lng = f"{addr.region}{addr.detail}", addr.lat, addr.lng
    for k in ("expected_date", "expected_slot", "remark"):
        v = getattr(body, k)
        if v is not None:
            setattr(o, k, v.strip())
    db.commit()
    return order_dict(o, detail=True)


class CancelIn(BaseModel):
    reason: str = ""


@router.post("/{oid}/cancel")
def cancel(oid: int, body: CancelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own(db, user, oid)
    if o.status not in EDITABLE:
        raise HTTPException(400, "订单已进入生产，无法取消，请联系客服")
    o.status = "cancelled"
    o.cancelled_at = datetime.now()
    o.cancel_reason = body.reason[:200]
    # 已付款的订单进入退款流程，由财务在后台原路退回
    if o.pay_status == "paid":
        o.pay_status = "refunding"
    db.commit()
    return order_dict(o, detail=True)


@router.post("/{oid}/reorder")
def reorder(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """再来一单：把订单商品加入购物车。"""
    o = _own(db, user, oid)
    added = 0
    for i in o.items:
        p = db.get(Product, i.product_id)
        if not p or not p.on_sale or p.stock_status == "out":
            continue
        c = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == p.id))
        if c:
            c.qty += i.qty
        else:
            db.add(CartItem(user_id=user.id, product_id=p.id, qty=i.qty))
        added += 1
    db.commit()
    return {"added": added, "skipped": len(o.items) - added}


# ---------- 支付 ----------


class PayIn(BaseModel):
    method: str = "wechat"


@router.post("/{oid}/pay")
def pay(oid: int, body: PayIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own(db, user, oid)
    if o.status != "pending_pay":
        raise HTTPException(400, "订单无需支付")
    if body.method != "wechat":
        raise HTTPException(400, "仅支持微信支付，对公转账请上传凭证")
    o.pay_method = "wechat"
    # 重复点支付复用同一笔待支付记录，避免回调后记成多笔收款
    if not any(p.status == "pending" and p.method == "wechat" for p in o.payments):
        db.add(Payment(order_id=o.id, method="wechat", amount=o.total_amount))
    db.commit()
    if settings.wxpay_enabled:
        prepay_id = wxpay.jsapi_prepay(o.order_no, o.total_amount, user.openid, f"馒小皖订单 {o.order_no}")
        return {"mock": False, "params": wxpay.mini_program_pay_params(prepay_id)}
    if settings.DEBUG:
        return {"mock": True}
    raise HTTPException(500, "未配置微信支付商户号")


@router.post("/{oid}/mock-paid")
def mock_paid(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """开发模式模拟支付成功。"""
    if not settings.DEBUG or settings.wxpay_enabled:
        raise HTTPException(404)
    o = _own(db, user, oid)
    mark_paid(db, o, "MOCK" + o.order_no)
    db.commit()
    return order_dict(o, detail=True)


class VoucherIn(BaseModel):
    voucher: str
    remark: str = ""


@router.post("/{oid}/transfer-voucher")
def transfer_voucher(oid: int, body: VoucherIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """对公转账：上传转账凭证，等待财务核销。"""
    o = _own(db, user, oid)
    if o.status != "pending_pay":
        raise HTTPException(400, "订单无需支付")
    o.pay_method = "transfer"
    o.pay_status = "reviewing"
    db.add(Payment(order_id=o.id, method="transfer", amount=o.total_amount, voucher=body.voucher,
                   remark=body.remark[:200]))
    db.commit()
    return order_dict(o, detail=True)


class SignIn(BaseModel):
    signature: str
    signer_name: str = ""


@router.post("/{oid}/sign")
def sign(oid: int, body: SignIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """客户在自己的订单详情页手写签名签收，司机端确认后订单完成。"""
    o = _own(db, user, oid)
    customer_sign(db, o, body.signature, body.signer_name or user.contact_name)
    db.commit()
    return order_dict(o, detail=True)


notify_router = APIRouter(tags=["订单与支付"])


@notify_router.post("/api/pay/wechat/notify")
async def wechat_notify(request: Request, db: Session = Depends(get_db)):
    try:
        data = wxpay.decrypt_notify(await request.json())
    except Exception:  # noqa: BLE001 返回非 2xx，微信会稍后重试
        return JSONResponse({"code": "FAIL", "message": "解密失败"}, status_code=400)
    if data.get("trade_state") == "SUCCESS":
        o = db.scalar(select(Order).where(Order.order_no == data["out_trade_no"]))
        if o and data["amount"]["total"] == o.total_amount:
            mark_paid(db, o, data["transaction_id"])
            db.commit()
    return {"code": "SUCCESS", "message": "成功"}
