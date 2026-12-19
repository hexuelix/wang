"""后台管理接口（员工/管理员），对应 admin/ 后台管理网页。"""
import base64
import csv
import html
import io
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import (
    Category,
    CustomerPrice,
    MemberLevel,
    Order,
    OrderItem,
    Product,
    ProductLevelPrice,
    Shipment,
    User,
)
from ..security import BACKEND_ROLES, hash_password, staff_user, user_from_query_token
from ..services import qr
from ..services.orders import (
    ORDER_STATUS,
    PAY_METHOD,
    PAY_STATUS,
    SHIP_MODE,
    fmt,
    gen_no,
    gen_token,
    mark_paid,
    order_dict,
    record_refund,
    shipment_brief,
    track,
)
from .auth import user_dict

router = APIRouter(prefix="/api/admin", tags=["后台"], dependencies=[Depends(staff_user)])
public_router = APIRouter(prefix="/api/admin", tags=["后台"])

# 送货单抬头用的公司 logo，内嵌成 data URI，打印页不依赖静态文件路由
LOGO_URI = "data:image/png;base64," + base64.b64encode(
    (Path(__file__).resolve().parent.parent / "static" / "logo.png").read_bytes()
).decode()


def admin_only(user: User = Depends(staff_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "仅管理员可操作")
    return user


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    today = date.today()
    start = datetime.combine(today - timedelta(days=6), datetime.min.time())
    valid = Order.status != "cancelled"
    by_status = dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all())
    # 近 7 天销售额（按下单日期）
    trend = {(today - timedelta(days=i)).isoformat(): {"orders": 0, "sales": 0} for i in range(6, -1, -1)}
    for created, amount in db.execute(select(Order.created_at, Order.total_amount).where(Order.created_at >= start, valid)):
        d = trend.get(created.date().isoformat())
        if d:
            d["orders"] += 1
            d["sales"] += amount
    today_key = today.isoformat()
    return {
        "today_orders": trend[today_key]["orders"],
        "today_sales": trend[today_key]["sales"],
        "by_status": by_status,
        "reviewing_payments": db.scalar(select(func.count()).where(Order.pay_status == "reviewing")),
        "refunding": db.scalar(select(func.count()).where(Order.pay_status == "refunding")),
        "low_stock": db.scalar(select(func.count()).where(Product.on_sale.is_(True), Product.stock_status != "normal")),
        "customers": db.scalar(select(func.count()).where(User.role == "customer")),
        "trend": [{"date": k, **v} for k, v in trend.items()],
    }


# ---------- 订单 ----------


def _order_query(status: str, keyword: str, pay_status: str, date_from: str, date_to: str):
    q = select(Order)
    if status:
        q = q.where(Order.status.in_(status.split(",")))
    if pay_status:
        q = q.where(Order.pay_status.in_(pay_status.split(",")))
    if keyword:
        q = q.join(User, Order.user_id == User.id).where(
            Order.order_no.contains(keyword) | Order.contact_name.contains(keyword)
            | Order.contact_phone.contains(keyword) | User.company.contains(keyword))
    if date_from:
        q = q.where(Order.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        q = q.where(Order.created_at < datetime.fromisoformat(date_to) + timedelta(days=1))
    return q


def admin_order(o: Order) -> dict:
    return {**order_dict(o, detail=True), "customer": o.user.company or o.user.nickname,
            "customer_id": o.user_id, "shipment_id": o.shipment_id}


@router.get("/orders")
def orders(status: str = "", keyword: str = "", pay_status: str = "", date_from: str = "", date_to: str = "",
           page: int = 1, size: int = 20, db: Session = Depends(get_db)):
    q = _order_query(status, keyword, pay_status, date_from, date_to)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Order.id.desc()).offset((max(page, 1) - 1) * size).limit(min(size, 100)))
    return {"items": [admin_order(o) for o in rows], "total": total}


@router.get("/orders/{oid}")
def order_detail(oid: int, db: Session = Depends(get_db)):
    o = db.get(Order, oid)
    if not o:
        raise HTTPException(404, "订单不存在")
    return admin_order(o)


@public_router.get("/orders-export")
def orders_export(token: str, status: str = "", keyword: str = "", pay_status: str = "", date_from: str = "",
                  date_to: str = "", db: Session = Depends(get_db)):
    """导出订单明细 CSV（Excel 可直接打开）。"""
    user_from_query_token(token, db)
    q = _order_query(status, keyword, pay_status, date_from, date_to).order_by(Order.id.desc()).limit(5000)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["订单号", "下单时间", "客户", "联系人", "电话", "地址", "商品", "规格", "单价", "数量", "小计",
                "订单金额", "状态", "支付方式", "支付状态", "期望送达"])
    for o in db.scalars(q):
        for i in o.items:
            w.writerow([o.order_no, fmt(o.created_at), o.user.company or o.user.nickname, o.contact_name,
                        o.contact_phone, o.address, i.name, i.spec, i.price / 100, i.qty, i.amount / 100,
                        o.total_amount / 100, ORDER_STATUS.get(o.status), PAY_METHOD.get(o.pay_method),
                        PAY_STATUS.get(o.pay_status), f"{o.expected_date} {o.expected_slot}"])
    name = quote(f"订单导出_{datetime.now():%Y%m%d%H%M}.csv")
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


@router.get("/production/summary")
def production_summary(expected_date: str = "", db: Session = Depends(get_db)):
    """按产品汇总待生产数量，方便车间排产。"""
    q = (select(OrderItem.product_id, OrderItem.name, OrderItem.spec, OrderItem.unit,
                func.sum(OrderItem.qty), func.count(func.distinct(Order.id)))
         .join(Order, OrderItem.order_id == Order.id)
         .where(Order.status.in_(["pending_produce", "producing"])))
    if expected_date:
        q = q.where(Order.expected_date == expected_date)
    q = q.group_by(OrderItem.product_id, OrderItem.name, OrderItem.spec, OrderItem.unit).order_by(func.sum(OrderItem.qty).desc())
    return [{"product_id": r[0], "name": r[1], "spec": r[2], "unit": r[3], "qty": r[4], "order_count": r[5]}
            for r in db.execute(q)]


class OrderActionIn(BaseModel):
    # confirm_payment 核销对公转账 / reject_payment 驳回凭证 / start_produce / finish_produce / refunded
    action: str
    remark: str = ""


@router.post("/orders/{oid}/action")
def order_action(oid: int, body: OrderActionIn, staff: User = Depends(staff_user), db: Session = Depends(get_db)):
    o = db.get(Order, oid)
    if not o:
        raise HTTPException(404, "订单不存在")
    now = datetime.now()
    pending = next((p for p in o.payments if p.status == "pending" and p.method == "transfer"), None)
    if body.action == "confirm_payment" and o.pay_status == "reviewing":
        if pending:
            pending.operator_id = staff.id
        mark_paid(db, o, method="transfer")
    elif body.action == "reject_payment" and o.pay_status == "reviewing":
        o.pay_status = "unpaid"
        if pending:
            pending.status, pending.remark, pending.operator_id = "rejected", body.remark, staff.id
    elif body.action == "start_produce" and o.status == "pending_produce":
        o.status = "producing"
    elif body.action == "finish_produce" and o.status in ("pending_produce", "producing"):
        o.status, o.produced_at = "pending_ship", now
    elif body.action == "refunded" and o.pay_status == "refunding":
        o.pay_status = "refunded"
        record_refund(db, o, staff.id, body.remark)
    else:
        raise HTTPException(400, "当前状态不支持该操作")
    db.commit()
    return admin_order(o)


class BatchActionIn(BaseModel):
    order_ids: list[int]
    action: str


@router.post("/orders/batch-action")
def batch_action(body: BatchActionIn, db: Session = Depends(get_db)):
    """批量开始生产 / 完成生产，跳过状态不符的订单。"""
    allowed = {"start_produce": ("pending_produce",), "finish_produce": ("pending_produce", "producing")}
    if body.action not in allowed:
        raise HTTPException(400, "不支持的批量操作")
    done = 0
    for o in db.scalars(select(Order).where(Order.id.in_(body.order_ids))):
        if o.status not in allowed[body.action]:
            continue
        if body.action == "start_produce":
            o.status = "producing"
        else:
            o.status, o.produced_at = "pending_ship", datetime.now()
        done += 1
    db.commit()
    return {"done": done, "skipped": len(body.order_ids) - done}


# ---------- 发货单 ----------


class ShipmentIn(BaseModel):
    order_ids: list[int]
    mode: str = "own"
    driver_name: str = ""
    driver_phone: str = ""
    plate_no: str = ""
    eta: str = ""
    freight: int = 0
    remark: str = ""


@router.post("/shipments")
def create_shipment(body: ShipmentIn, staff: User = Depends(staff_user), db: Session = Depends(get_db)):
    if body.mode not in SHIP_MODE:
        raise HTTPException(400, "配送方式不正确")
    orders = list(db.scalars(select(Order).where(Order.id.in_(body.order_ids))))
    if not orders or len(orders) != len(set(body.order_ids)):
        raise HTTPException(400, "请选择订单")
    for o in orders:
        if o.status not in ("pending_produce", "producing", "pending_ship") or o.shipment_id:
            raise HTTPException(400, f"订单 {o.order_no} 当前不能发货")
    s = Shipment(
        shipment_no=gen_no("FH"), token=gen_token(), mode=body.mode, created_by=staff.id,
        driver_name=body.driver_name, driver_phone=body.driver_phone, plate_no=body.plate_no,
        eta=body.eta, freight=body.freight, remark=body.remark,
    )
    db.add(s)
    db.flush()
    for o in orders:
        o.shipment_id = s.id
    track(db, s, "created", f"已生成发货单，共 {len(orders)} 个订单，等待司机扫码接单")
    db.commit()
    return admin_shipment(s)


def admin_shipment(s: Shipment, with_path: bool = False) -> dict:
    return {
        **shipment_brief(s, with_path),
        "token": s.token,
        "freight": s.freight,
        "remark": s.remark,
        "created_at": fmt(s.created_at),
        "claimed": s.driver_id is not None,
        "orders": [admin_order(o) for o in s.orders],
        "stop_count": sum(1 for o in s.orders if o.status != "cancelled"),
        "signed_count": sum(1 for o in s.orders if o.status == "completed"),
    }


@router.get("/shipments")
def shipments(status: str = "", keyword: str = "", page: int = 1, size: int = 20, db: Session = Depends(get_db)):
    q = select(Shipment)
    if status:
        q = q.where(Shipment.status.in_(status.split(",")))
    if keyword:
        q = q.where(Shipment.shipment_no.contains(keyword) | Shipment.driver_name.contains(keyword)
                    | Shipment.plate_no.contains(keyword))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Shipment.id.desc()).offset((max(page, 1) - 1) * size).limit(min(size, 100)))
    return {"items": [admin_shipment(s) for s in rows], "total": total}


@router.get("/shipments/{sid}")
def shipment(sid: int, db: Session = Depends(get_db)):
    s = db.get(Shipment, sid)
    if not s:
        raise HTTPException(404, "发货单不存在")
    return admin_shipment(s, with_path=True)


@router.post("/shipments/{sid}/reset-driver")
def reset_driver(sid: int, db: Session = Depends(get_db)):
    """司机接错单时，发货员可清空司机，让正确的司机重新扫码。"""
    s = db.get(Shipment, sid)
    if not s or s.status != "pending":
        raise HTTPException(400, "仅待发货的发货单可以更换司机")
    s.driver_id, s.claimed_at = None, None
    track(db, s, "note", "发货员已重置司机，等待重新扫码接单")
    db.commit()
    return admin_shipment(s)


@router.get("/shipments/{sid}/qrcode")
def shipment_qrcode(sid: int, db: Session = Depends(get_db)):
    s = db.get(Shipment, sid)
    if not s:
        raise HTTPException(404, "发货单不存在")
    return Response(qr.make_png("ship", s.token), media_type="image/png")


@public_router.get("/shipments/{sid}/print", response_class=HTMLResponse)
def shipment_print(sid: int, token: str, db: Session = Depends(get_db)):
    """打印送货单：带司机扫码的小程序码，客户在纸上签字后由司机拍照上传。浏览器打开 ?token=后台登录令牌。"""
    user_from_query_token(token, db)
    s = db.get(Shipment, sid)
    if not s:
        raise HTTPException(404, "发货单不存在")
    e = html.escape
    code = qr.make_data_uri("ship", s.token)
    pages = []
    for o in s.orders:
        if o.status == "cancelled":
            continue
        rows = "".join(
            f"<tr><td>{e(i.name)}</td><td>{e(i.spec)}</td><td>{i.qty}{e(i.unit)}</td></tr>" for i in o.items
        )
        pages.append(f"""
        <section class="sheet">
          <header><div class="brand"><img src="{LOGO_URI}"><div><h1>{e(settings.COMPANY_NAME)} · 送货单</h1>
            <p>服务热线 {e(settings.SERVICE_PHONE)}　{e(settings.SERVICE_TEL)}</p>
            <p>发货单号 {e(s.shipment_no)}　订单号 {e(o.order_no)}</p></div></div>
            <figure><img src="{code}"><figcaption>司机微信扫码<br>进入运输</figcaption></figure></header>
          <table class="info"><tr><th>收货人</th><td>{e(o.contact_name)}　{e(o.contact_phone)}</td></tr>
            <tr><th>地址</th><td>{e(o.address)}</td></tr>
            <tr><th>送达时间</th><td>{e(o.expected_date)} {e(o.expected_slot)}</td></tr>
            <tr><th>备注</th><td>{e(o.remark)}</td></tr></table>
          <table class="items"><thead><tr><th>商品</th><th>规格</th><th>数量</th></tr></thead>
            <tbody>{rows}</tbody><tfoot><tr><td colspan="2">合计</td><td>{o.item_count}</td></tr></tfoot></table>
          <div class="sign"><div>收货人签字：</div><div>日期：</div><div>司机签字：</div></div>
        </section>""")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>送货单 {e(s.shipment_no)}</title>
    <style>
      body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;color:#111}}
      .sheet{{padding:24px 32px;page-break-after:always}}
      header{{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #111}}
      .brand{{display:flex;align-items:center;gap:14px}} .brand img{{width:72px}}
      h1{{margin:0 0 6px;font-size:22px}} p{{margin:0 0 6px;color:#555;font-size:13px}}
      figure{{margin:0;text-align:center;font-size:11px}} figure img{{width:110px;height:110px}}
      table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:14px}}
      .info th{{width:80px;text-align:left;color:#666;font-weight:normal;padding:4px 0}}
      .items th,.items td{{border:1px solid #999;padding:6px 8px;text-align:left}}
      .items tfoot td{{font-weight:600}}
      .sign{{display:flex;justify-content:space-between;margin-top:40px;font-size:14px}}
      .sign div{{flex:1;border-bottom:1px solid #111;padding-bottom:28px;margin-right:24px}}
    </style></head><body onload="window.print()">{''.join(pages)}</body></html>"""


# ---------- 商品、等级、客户 ----------


class CategoryIn(BaseModel):
    name: str
    sort: int = 0


@router.get("/categories")
def admin_categories(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Product.category_id, func.count()).group_by(Product.category_id)).all())
    rows = db.scalars(select(Category).order_by(Category.sort, Category.id))
    return [{"id": c.id, "name": c.name, "sort": c.sort, "product_count": counts.get(c.id, 0)} for c in rows]


@router.post("/categories")
def create_category(body: CategoryIn, db: Session = Depends(get_db)):
    c = Category(**body.model_dump())
    db.add(c)
    db.commit()
    return {"id": c.id, "name": c.name, "sort": c.sort}


@router.put("/categories/{cid}")
def update_category(cid: int, body: CategoryIn, db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if not c:
        raise HTTPException(404, "分类不存在")
    c.name, c.sort = body.name, body.sort
    db.commit()
    return {"id": c.id, "name": c.name, "sort": c.sort}


@router.delete("/categories/{cid}")
def delete_category(cid: int, db: Session = Depends(get_db)):
    if db.scalar(select(Product.id).where(Product.category_id == cid).limit(1)):
        raise HTTPException(400, "分类下还有商品，不能删除")
    c = db.get(Category, cid)
    if c:
        db.delete(c)
        db.commit()
    return {"ok": True}


class ProductIn(BaseModel):
    category_id: int
    name: str
    spec: str = ""
    unit: str = "袋"
    image: str = ""
    description: str = ""
    price: int
    stock_status: str = "normal"
    on_sale: bool = True
    min_qty: int = 1
    sort: int = 0
    # {等级ID: 价格(分)}
    level_prices: dict[int, int] = {}


def _admin_product(db: Session, p: Product) -> dict:
    lp = db.scalars(select(ProductLevelPrice).where(ProductLevelPrice.product_id == p.id))
    return {
        "id": p.id, "category_id": p.category_id, "name": p.name, "spec": p.spec, "unit": p.unit,
        "image": p.image, "description": p.description, "price": p.price, "stock_status": p.stock_status,
        "on_sale": p.on_sale, "min_qty": p.min_qty, "sort": p.sort,
        "level_prices": {r.level_id: r.price for r in lp},
    }


def _save_level_prices(db: Session, p: Product, prices: dict[int, int]):
    existing = {r.level_id: r for r in db.scalars(select(ProductLevelPrice).where(ProductLevelPrice.product_id == p.id))}
    for level_id, row in existing.items():
        if level_id not in prices:
            db.delete(row)
    for level_id, price in prices.items():
        if level_id in existing:
            existing[level_id].price = price
        else:
            db.add(ProductLevelPrice(product_id=p.id, level_id=level_id, price=price))


@router.get("/products")
def admin_products(db: Session = Depends(get_db)):
    return [_admin_product(db, p) for p in db.scalars(select(Product).order_by(Product.sort, Product.id))]


@router.post("/products")
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"level_prices"})
    p = Product(**data)
    db.add(p)
    db.flush()
    _save_level_prices(db, p, body.level_prices)
    db.commit()
    return _admin_product(db, p)


@router.put("/products/{pid}")
def update_product(pid: int, body: ProductIn, db: Session = Depends(get_db)):
    p = db.get(Product, pid)
    if not p:
        raise HTTPException(404, "商品不存在")
    for k, v in body.model_dump(exclude={"level_prices"}).items():
        setattr(p, k, v)
    _save_level_prices(db, p, body.level_prices)
    db.commit()
    return _admin_product(db, p)


@router.get("/levels")
def levels(db: Session = Depends(get_db)):
    rows = db.scalars(select(MemberLevel).order_by(MemberLevel.sort))
    return [{"id": r.id, "name": r.name, "sort": r.sort, "min_order_amount": r.min_order_amount} for r in rows]


class LevelIn(BaseModel):
    name: str
    sort: int = 0
    min_order_amount: int = 0


@router.post("/levels")
def create_level(body: LevelIn, db: Session = Depends(get_db)):
    lv = MemberLevel(**body.model_dump())
    db.add(lv)
    db.commit()
    return {"id": lv.id, **body.model_dump()}


@router.put("/levels/{lid}")
def update_level(lid: int, body: LevelIn, db: Session = Depends(get_db)):
    lv = db.get(MemberLevel, lid)
    if not lv:
        raise HTTPException(404, "等级不存在")
    for k, v in body.model_dump().items():
        setattr(lv, k, v)
    db.commit()
    return {"id": lv.id, **body.model_dump()}


@router.delete("/levels/{lid}")
def delete_level(lid: int, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.level_id == lid).limit(1)):
        raise HTTPException(400, "还有客户属于该等级，请先调整客户等级")
    for row in db.scalars(select(ProductLevelPrice).where(ProductLevelPrice.level_id == lid)):
        db.delete(row)
    lv = db.get(MemberLevel, lid)
    if lv:
        db.delete(lv)
    db.commit()
    return {"ok": True}


def admin_customer(db: Session, u: User) -> dict:
    stats = db.execute(select(func.count(), func.coalesce(func.sum(Order.total_amount), 0), func.max(Order.created_at))
                       .where(Order.user_id == u.id, Order.status != "cancelled")).one()
    return user_dict(u) | {"level_id": u.level_id, "is_active": u.is_active, "created_at": fmt(u.created_at),
                           "order_count": stats[0], "order_amount": stats[1], "last_order_at": fmt(stats[2])}


@router.get("/customers")
def customers(keyword: str = "", level_id: int | None = None, page: int = 1, size: int = 20,
              db: Session = Depends(get_db)):
    q = select(User).where(User.role == "customer")
    if keyword:
        q = q.where(User.phone.contains(keyword) | User.company.contains(keyword) | User.nickname.contains(keyword)
                    | User.contact_name.contains(keyword))
    if level_id is not None:
        q = q.where(User.level_id == level_id) if level_id else q.where(User.level_id.is_(None))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(User.id.desc()).offset((max(page, 1) - 1) * size).limit(min(size, 100)))
    return {"items": [admin_customer(db, u) for u in rows], "total": total}


@router.get("/customers/{uid}")
def customer_detail(uid: int, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.role != "customer":
        raise HTTPException(404, "客户不存在")
    prices = db.scalars(select(CustomerPrice).where(CustomerPrice.user_id == uid))
    return admin_customer(db, u) | {"special_prices": {r.product_id: r.price for r in prices}}


class CustomerIn(BaseModel):
    level_id: int | None = None
    monthly_credit: bool | None = None
    company: str | None = None
    is_active: bool | None = None
    # {商品ID: 专属价(分)}，传入即整体覆盖
    special_prices: dict[int, int] | None = None


@router.put("/customers/{uid}")
def update_customer(uid: int, body: CustomerIn, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "客户不存在")
    if body.level_id is not None:
        u.level_id = body.level_id or None
    if body.monthly_credit is not None:
        u.monthly_credit = body.monthly_credit
    if body.company is not None:
        u.company = body.company
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.special_prices is not None:
        for row in db.scalars(select(CustomerPrice).where(CustomerPrice.user_id == u.id)):
            db.delete(row)
        db.flush()
        for pid, price in body.special_prices.items():
            db.add(CustomerPrice(user_id=u.id, product_id=pid, price=price))
    db.commit()
    return admin_customer(db, u)


# ---------- 员工账号（仅管理员） ----------


def staff_dict(u: User) -> dict:
    return {"id": u.id, "phone": u.phone, "nickname": u.nickname, "role": u.role, "is_active": u.is_active,
            "created_at": fmt(u.created_at)}


@router.get("/staff", dependencies=[Depends(admin_only)])
def staff_list(db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.role.in_(BACKEND_ROLES)).order_by(User.id))
    return [staff_dict(u) for u in rows]


class StaffIn(BaseModel):
    phone: str
    nickname: str
    # staff 员工 / admin 管理员 / warehouse 仓管员
    role: str = "staff"
    password: str = ""
    is_active: bool = True


def _check_staff(db: Session, body: StaffIn, uid: int | None = None):
    if body.role not in BACKEND_ROLES:
        raise HTTPException(400, "角色不正确")
    if not (body.phone.isdigit() and len(body.phone) == 11):
        raise HTTPException(400, "手机号格式不正确")
    dup = db.scalar(select(User.id).where(User.phone == body.phone, User.role.in_(BACKEND_ROLES), User.id != (uid or 0)))
    if dup:
        raise HTTPException(400, "该手机号已是员工账号")


@router.post("/staff")
def create_staff(body: StaffIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    _check_staff(db, body)
    if len(body.password) < 6:
        raise HTTPException(400, "密码至少 6 位")
    u = User(phone=body.phone, nickname=body.nickname, role=body.role, is_active=body.is_active,
             password_hash=hash_password(body.password))
    db.add(u)
    db.commit()
    return staff_dict(u)


@router.put("/staff/{uid}")
def update_staff(uid: int, body: StaffIn, me: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.role not in BACKEND_ROLES:
        raise HTTPException(404, "员工不存在")
    _check_staff(db, body, uid)
    if u.id == me.id and (body.role != "admin" or not body.is_active):
        raise HTTPException(400, "不能停用自己或取消自己的管理员权限")
    u.phone, u.nickname, u.role, u.is_active = body.phone, body.nickname, body.role, body.is_active
    if body.password:
        if len(body.password) < 6:
            raise HTTPException(400, "密码至少 6 位")
        u.password_hash = hash_password(body.password)
    db.commit()
    return staff_dict(u)
