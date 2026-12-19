"""财务对账：收款流水、应收账款、客户对账单、销售报表、微信支付账单核对、月结收款。"""
import csv
import html
import io
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Order, Payment, User
from ..security import staff_user, user_from_query_token
from ..services import finance, wxpay
from ..services.finance import AGING, EXCLUDED_STATUS
from ..services.orders import ORDER_STATUS, PAY_METHOD, PAY_STATUS, PAYMENT_METHOD, fmt, net_paid
from .admin import LOGO_URI

router = APIRouter(prefix="/api/admin/finance", tags=["财务"], dependencies=[Depends(staff_user)])
public_router = APIRouter(prefix="/api/admin/finance", tags=["财务"])


def _range(date_from: str, date_to: str) -> tuple[datetime | None, datetime | None]:
    try:
        start = datetime.fromisoformat(date_from) if date_from else None
        end = datetime.fromisoformat(date_to) + timedelta(days=1) if date_to else None
    except ValueError:
        raise HTTPException(400, "日期格式不正确")
    return start, end


def _csv(filename: str, header: list[str], rows) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    name = quote(f"{filename}_{datetime.now():%Y%m%d%H%M}.csv")
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


def _yuan(cent: int | None) -> str:
    return f"{(cent or 0) / 100:.2f}"


def _customer(u: User) -> str:
    return u.company or u.nickname or u.phone


# ---------- 概览 ----------


@router.get("/overview")
def overview(date_from: str = "", date_to: str = "", db: Session = Depends(get_db)):
    start, end = _range(date_from, date_to)
    q = select(Payment.method, Payment.status, func.sum(Payment.amount)).where(
        Payment.status.in_(("success", "refunded")))
    if start:
        q = q.where(Payment.confirmed_at >= start)
    if end:
        q = q.where(Payment.confirmed_at < end)
    by_method = {k: 0 for k in PAYMENT_METHOD}
    income = refund = 0
    for method, status, amount in db.execute(q.group_by(Payment.method, Payment.status)):
        if status == "success":
            income += amount
            by_method[method] = by_method.get(method, 0) + amount
        else:
            refund += amount
    sales = select(func.count(), func.coalesce(func.sum(Order.total_amount), 0)).where(Order.status.notin_(EXCLUDED_STATUS))
    if start:
        sales = sales.where(Order.created_at >= start)
    if end:
        sales = sales.where(Order.created_at < end)
    sales_count, sales_amount = db.execute(sales).one()
    receivable = db.execute(select(func.count(), func.coalesce(func.sum(Order.total_amount), 0))
                            .where(Order.pay_status == "monthly", Order.status != "cancelled")).one()
    return {
        "income": income, "refund": refund, "net": income + refund, "by_method": by_method,
        "sales_count": sales_count, "sales_amount": sales_amount,
        "receivable_count": receivable[0], "receivable_amount": receivable[1],
        "reviewing": db.scalar(select(func.count()).where(Order.pay_status == "reviewing")),
        "refunding": db.scalar(select(func.count()).where(Order.pay_status == "refunding")),
    }


# ---------- 收款流水 ----------


def _payment_query(method: str, kind: str, keyword: str, date_from: str, date_to: str):
    start, end = _range(date_from, date_to)
    status = {"income": ("success",), "refund": ("refunded",)}.get(kind, ("success", "refunded"))
    q = (select(Payment).join(Order, Payment.order_id == Order.id).join(User, Order.user_id == User.id)
         .where(Payment.status.in_(status)))
    if method:
        q = q.where(Payment.method == method)
    if keyword:
        q = q.where(Order.order_no.contains(keyword) | Payment.trade_no.contains(keyword)
                    | User.company.contains(keyword) | User.nickname.contains(keyword) | User.phone.contains(keyword))
    if start:
        q = q.where(Payment.confirmed_at >= start)
    if end:
        q = q.where(Payment.confirmed_at < end)
    return q


def payment_dict(p: Payment) -> dict:
    return {
        "id": p.id, "time": fmt(p.confirmed_at), "order_id": p.order_id, "order_no": p.order.order_no,
        "customer": _customer(p.order.user), "customer_id": p.order.user_id,
        "order_pay_method_text": PAY_METHOD.get(p.order.pay_method, p.order.pay_method),
        "method": p.method, "method_text": PAYMENT_METHOD.get(p.method, p.method),
        "kind": "refund" if p.status == "refunded" else "income", "amount": p.amount,
        "trade_no": p.trade_no, "remark": p.remark, "operator": p.operator.nickname if p.operator else "",
    }


@router.get("/payments")
def payments(method: str = "", kind: str = "", keyword: str = "", date_from: str = "", date_to: str = "",
             page: int = 1, size: int = 20, db: Session = Depends(get_db)):
    q = _payment_query(method, kind, keyword, date_from, date_to)
    sub = q.subquery()
    stat = {s: (c, a) for s, c, a in db.execute(
        select(sub.c.status, func.count(), func.coalesce(func.sum(sub.c.amount), 0)).group_by(sub.c.status))}
    total = sum(c for c, _ in stat.values())
    income = stat.get("success", (0, 0))[1]
    refund = stat.get("refunded", (0, 0))[1]
    items = db.scalars(q.order_by(Payment.confirmed_at.desc(), Payment.id.desc())
                       .offset((max(page, 1) - 1) * size).limit(min(size, 100)))
    return {"items": [payment_dict(p) for p in items], "total": total,
            "income": income, "refund": refund, "net": income + refund}


@public_router.get("/payments-export")
def payments_export(token: str, method: str = "", kind: str = "", keyword: str = "", date_from: str = "",
                    date_to: str = "", db: Session = Depends(get_db)):
    user_from_query_token(token, db)
    q = _payment_query(method, kind, keyword, date_from, date_to).order_by(Payment.confirmed_at, Payment.id).limit(20000)
    rows = []
    for p in db.scalars(q):
        d = payment_dict(p)
        rows.append([d["time"], "退款" if d["kind"] == "refund" else "收款", d["method_text"], _yuan(d["amount"]),
                     d["order_no"], d["customer"], d["order_pay_method_text"], d["trade_no"], d["operator"], d["remark"]])
    return _csv("收款报表", ["时间", "类型", "收款方式", "金额", "订单号", "客户", "订单支付方式", "交易单号/流水号",
                         "经手人", "备注"], rows)


# ---------- 应收账款 ----------


def _receivable_orders(db: Session, customer_id: int | None = None):
    q = select(Order).where(Order.pay_status == "monthly", Order.status != "cancelled")
    if customer_id:
        q = q.where(Order.user_id == customer_id)
    return list(db.scalars(q.order_by(Order.created_at)))


@router.get("/receivables")
def receivables(keyword: str = "", db: Session = Depends(get_db)):
    """月结客户未结算订单，按客户汇总并按下单日期计算账龄。"""
    today = date.today()
    by_user: dict[int, dict] = {}
    for o in _receivable_orders(db):
        u = o.user
        if keyword and not any(keyword in (s or "") for s in (u.company, u.nickname, u.phone, u.contact_name)):
            continue
        r = by_user.setdefault(u.id, {"customer_id": u.id, "customer": _customer(u), "phone": u.phone,
                                      "contact_name": u.contact_name, "monthly_credit": u.monthly_credit,
                                      "order_count": 0, "amount": 0, "oldest": fmt(o.created_at)[:10],
                                      **{k: 0 for k, *_ in AGING}})
        r["order_count"] += 1
        r["amount"] += o.total_amount
        r[finance.aging_bucket(o.created_at, today)] += o.total_amount
    items = sorted(by_user.values(), key=lambda r: -r["amount"])
    totals = {k: sum(r[k] for r in items) for k in ["amount", "order_count", *(k for k, *_ in AGING)]}
    return {"items": items, "totals": totals, "buckets": [{"key": k, "label": label} for k, label, _ in AGING]}


@router.get("/receivables/{uid}/orders")
def receivable_orders(uid: int, db: Session = Depends(get_db)):
    today = date.today()
    return [{"id": o.id, "order_no": o.order_no, "created_at": fmt(o.created_at), "status_text": ORDER_STATUS.get(o.status),
             "expected_date": o.expected_date, "amount": o.total_amount, "days": (today - o.created_at.date()).days}
            for o in _receivable_orders(db, uid)]


class SettleIn(BaseModel):
    order_ids: list[int] = Field(min_length=1)
    method: str = "transfer"
    trade_no: str = Field("", max_length=64)
    remark: str = Field("", max_length=200)


@router.post("/settle")
def settle(body: SettleIn, staff: User = Depends(staff_user), db: Session = Depends(get_db)):
    """月结收款：客户按期打款后，财务勾选对应订单核销，每个订单记一笔收款。"""
    if body.method not in PAYMENT_METHOD:
        raise HTTPException(400, "收款方式不正确")
    orders = list(db.scalars(select(Order).where(Order.id.in_(body.order_ids))))
    if len(orders) != len(set(body.order_ids)):
        raise HTTPException(400, "部分订单不存在")
    for o in orders:
        if o.pay_status != "monthly" or o.status == "cancelled":
            raise HTTPException(400, f"订单 {o.order_no} 不是待结算的月结订单")
    now = datetime.now()
    for o in orders:
        db.add(Payment(order_id=o.id, method=body.method, amount=o.total_amount, status="success",
                       trade_no=body.trade_no.strip(), remark=body.remark.strip() or "月结收款",
                       operator_id=staff.id, confirmed_at=now))
        o.pay_status, o.paid_at = "paid", now
    db.commit()
    return {"count": len(orders), "amount": sum(o.total_amount for o in orders)}


# ---------- 客户对账单 ----------


def _statement(db: Session, customer_id: int, date_from: str, date_to: str) -> dict:
    u = db.get(User, customer_id)
    if not u or u.role != "customer":
        raise HTTPException(404, "客户不存在")
    if not date_from or not date_to:
        raise HTTPException(400, "请选择对账期间")
    start, end = _range(date_from, date_to)
    base = select(Order).where(Order.user_id == u.id, Order.status.notin_(EXCLUDED_STATUS))
    earlier = db.scalars(base.where(Order.created_at < start, Order.pay_status == "monthly"))
    opening = sum(o.total_amount for o in earlier)
    rows = []
    for o in db.scalars(base.where(Order.created_at >= start, Order.created_at < end).order_by(Order.created_at)):
        paid = net_paid(o)
        rows.append({
            "id": o.id, "order_no": o.order_no, "created_at": fmt(o.created_at), "expected_date": o.expected_date,
            "status_text": ORDER_STATUS.get(o.status), "pay_method_text": PAY_METHOD.get(o.pay_method),
            "pay_status_text": PAY_STATUS.get(o.pay_status), "paid_at": fmt(o.paid_at),
            "items": [{"name": i.name, "spec": i.spec, "unit": i.unit, "price": i.price, "qty": i.qty,
                       "amount": i.amount} for i in o.items],
            "amount": o.total_amount, "paid": paid, "unpaid": o.total_amount - paid,
        })
    amount = sum(r["amount"] for r in rows)
    paid = sum(r["paid"] for r in rows)
    return {
        "customer": {"id": u.id, "name": _customer(u), "contact_name": u.contact_name, "phone": u.phone,
                     "monthly_credit": u.monthly_credit},
        "date_from": date_from, "date_to": date_to, "orders": rows,
        "order_count": len(rows), "item_count": sum(i["qty"] for r in rows for i in r["items"]),
        "amount": amount, "paid": paid, "unpaid": amount - paid,
        "opening": opening, "closing": opening + amount - paid,
    }


@router.get("/statement")
def statement(customer_id: int, date_from: str = "", date_to: str = "", db: Session = Depends(get_db)):
    return _statement(db, customer_id, date_from, date_to)


@public_router.get("/statement-export")
def statement_export(token: str, customer_id: int, date_from: str = "", date_to: str = "",
                     db: Session = Depends(get_db)):
    user_from_query_token(token, db)
    s = _statement(db, customer_id, date_from, date_to)
    rows = []
    for o in s["orders"]:
        for idx, i in enumerate(o["items"]):
            first = idx == 0
            rows.append([o["order_no"], o["created_at"], o["expected_date"], i["name"], i["spec"], _yuan(i["price"]),
                         i["qty"], _yuan(i["amount"]), _yuan(o["amount"]) if first else "",
                         _yuan(o["paid"]) if first else "", _yuan(o["unpaid"]) if first else "",
                         o["pay_method_text"], o["pay_status_text"]])
    rows += [[], ["本期合计", "", "", "", "", "", s["item_count"], "", _yuan(s["amount"]), _yuan(s["paid"]),
                  _yuan(s["unpaid"])],
             ["此前未结", _yuan(s["opening"])], ["累计未结", _yuan(s["closing"])]]
    header = ["订单号", "下单时间", "送达日期", "商品", "规格", "单价", "数量", "小计", "订单金额", "已付", "未付",
              "支付方式", "支付状态"]
    return _csv(f"对账单_{s['customer']['name']}_{date_from}_{date_to}",
                [f"客户：{s['customer']['name']}", f"对账期间：{date_from} 至 {date_to}"], [header, *rows])


@public_router.get("/statement-print", response_class=HTMLResponse)
def statement_print(token: str, customer_id: int, date_from: str = "", date_to: str = "",
                    db: Session = Depends(get_db)):
    """打印对账单，发给客户核对盖章。"""
    user_from_query_token(token, db)
    s = _statement(db, customer_id, date_from, date_to)
    e = html.escape
    c = s["customer"]
    goods = lambda o: "，".join(f"{i['name']}×{i['qty']}{i['unit']}" for i in o["items"])  # noqa: E731
    body = "".join(
        f"<tr><td>{e(o['created_at'][:10])}</td><td class='mono'>{e(o['order_no'])}</td><td>{e(goods(o))}</td>"
        f"<td class='r'>{_yuan(o['amount'])}</td><td class='r'>{_yuan(o['paid'])}</td>"
        f"<td class='r'>{_yuan(o['unpaid'])}</td><td>{e(o['pay_method_text'])}</td></tr>"
        for o in s["orders"]
    ) or "<tr><td colspan='7' class='empty'>本期无订单</td></tr>"
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>对账单 {e(c['name'])}</title>
    <style>
      body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;color:#111}}
      .sheet{{padding:24px 32px}}
      header{{display:flex;align-items:center;gap:14px;border-bottom:2px solid #111;padding-bottom:10px}}
      header img{{width:64px}} h1{{margin:0 0 6px;font-size:22px}} p{{margin:0 0 4px;color:#555;font-size:13px}}
      .info{{display:flex;flex-wrap:wrap;gap:6px 32px;margin:14px 0;font-size:14px}}
      table{{width:100%;border-collapse:collapse;font-size:13px}}
      th,td{{border:1px solid #999;padding:6px 8px;text-align:left}} th{{background:#f3f3f3}}
      .r{{text-align:right;font-variant-numeric:tabular-nums}} .mono{{font-family:Menlo,Consolas,monospace}}
      .empty{{text-align:center;color:#888}} tfoot td{{font-weight:600}}
      .sum{{margin-top:14px;font-size:14px;line-height:1.9}} .sum b{{font-size:16px}}
      .note{{margin-top:16px;font-size:12px;color:#555}}
      .sign{{display:flex;gap:48px;margin-top:36px;font-size:14px}}
      .sign div{{flex:1;border-bottom:1px solid #111;padding-bottom:40px}}
    </style></head><body onload="window.print()"><section class="sheet">
      <header><img src="{LOGO_URI}"><div><h1>{e(settings.COMPANY_NAME)} · 客户对账单</h1>
        <p>服务热线 {e(settings.SERVICE_PHONE)}　{e(settings.SERVICE_TEL)}</p></div></header>
      <div class="info"><span>客户：{e(c['name'])}</span><span>联系人：{e(c['contact_name'])} {e(c['phone'])}</span>
        <span>对账期间：{e(s['date_from'])} 至 {e(s['date_to'])}</span>
        <span>结算方式：{'月结' if c['monthly_credit'] else '现结'}</span></div>
      <table><thead><tr><th>日期</th><th>订单号</th><th>商品</th><th class="r">金额</th><th class="r">已付</th>
        <th class="r">未付</th><th>支付方式</th></tr></thead><tbody>{body}</tbody>
        <tfoot><tr><td colspan="3">本期合计（{s['order_count']} 单，{s['item_count']} 件）</td>
        <td class="r">{_yuan(s['amount'])}</td><td class="r">{_yuan(s['paid'])}</td>
        <td class="r">{_yuan(s['unpaid'])}</td><td></td></tr></tfoot></table>
      <div class="sum">此前未结：¥{_yuan(s['opening'])}　　本期未付：¥{_yuan(s['unpaid'])}
        　　累计应付：<b>¥{_yuan(s['closing'])}</b></div>
      <div class="note">金额单位：元。不含待支付和已取消的订单。请核对，如有异议请于收到后 7 日内联系我们，逾期视为确认无误。</div>
      <div class="sign"><div>供方（盖章）：</div><div>客户确认（签字 / 盖章）：</div><div>日期：</div></div>
    </section></body></html>"""


# ---------- 销售报表 ----------

SALES_GROUPS = ("day", "product", "customer")


def _sales(db: Session, group: str, date_from: str, date_to: str) -> tuple[list[dict], dict]:
    """返回 (分组行, 合计)。按商品分组时一个订单会计入多行、收款也无法拆到商品，所以合计按订单单独算。"""
    if group not in SALES_GROUPS:
        raise HTTPException(400, "不支持的统计方式")
    start, end = _range(date_from, date_to)
    q = select(Order).where(Order.status.notin_(EXCLUDED_STATUS))
    if start:
        q = q.where(Order.created_at >= start)
    if end:
        q = q.where(Order.created_at < end)
    rows: dict = defaultdict(lambda: {"order_count": 0, "qty": 0, "amount": 0, "paid": 0})
    totals = {"order_count": 0, "qty": 0, "amount": 0, "paid": 0}
    for o in db.scalars(q.order_by(Order.created_at)):
        paid = net_paid(o)
        for t, v in (("order_count", 1), ("qty", o.item_count), ("amount", o.total_amount), ("paid", paid)):
            totals[t] += v
        if group == "product":
            for i in o.items:
                r = rows[(i.product_id, i.name, i.spec, i.unit)]
                r["order_count"] += 1
                r["qty"] += i.qty
                r["amount"] += i.amount
            continue
        key = o.created_at.date().isoformat() if group == "day" else (o.user_id, _customer(o.user))
        r = rows[key]
        r["order_count"] += 1
        r["qty"] += o.item_count
        r["amount"] += o.total_amount
        r["paid"] += paid
    result = []
    for key, r in rows.items():
        if group == "day":
            label = {"date": key}
        elif group == "product":
            label = {"product_id": key[0], "name": key[1], "spec": key[2], "unit": key[3]}
            del r["paid"]
        else:
            label = {"customer_id": key[0], "customer": key[1]}
        if "paid" in r:
            r["unpaid"] = r["amount"] - r["paid"]
        result.append({**label, **r})
    if group != "day":
        result.sort(key=lambda r: -r["amount"])
    totals["unpaid"] = totals["amount"] - totals["paid"]
    return result, totals


@router.get("/sales")
def sales(group: str = "day", date_from: str = "", date_to: str = "", db: Session = Depends(get_db)):
    rows, totals = _sales(db, group, date_from, date_to)
    return {"items": rows, "totals": totals}


@public_router.get("/sales-export")
def sales_export(token: str, group: str = "day", date_from: str = "", date_to: str = "",
                 db: Session = Depends(get_db)):
    user_from_query_token(token, db)
    rows, _ = _sales(db, group, date_from, date_to)
    if group == "product":
        header = ["商品", "规格", "单位", "订单数", "数量", "销售额"]
        data = [[r["name"], r["spec"], r["unit"], r["order_count"], r["qty"], _yuan(r["amount"])] for r in rows]
    else:
        header = ["日期" if group == "day" else "客户", "订单数", "件数", "销售额", "已收", "未收"]
        data = [[r.get("date") or r.get("customer"), r["order_count"], r["qty"], _yuan(r["amount"]), _yuan(r["paid"]),
                 _yuan(r["unpaid"])] for r in rows]
    title = {"day": "按日", "product": "按商品", "customer": "按客户"}[group]
    return _csv(f"销售报表_{title}", header, data)


# ---------- 微信支付对账 ----------


@router.post("/wechat-bill")
async def wechat_bill_upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """上传商户平台下载的交易账单（交易中心 → 账单下载 → 交易账单，CSV），与系统收款逐笔核对。"""
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(400, "账单文件过大，请按天或按月分开上传")
    for enc in ("utf-8-sig", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(400, "无法识别文件编码，请上传 CSV 格式的账单")
    return finance.reconcile(db, finance.parse_trade_bill(text))


class BillDateIn(BaseModel):
    bill_date: str


@router.post("/wechat-bill/fetch")
def wechat_bill_fetch(body: BillDateIn, db: Session = Depends(get_db)):
    """已配置商户号时，直接从微信支付下载某天账单核对。"""
    if not settings.wxpay_enabled:
        raise HTTPException(400, "未配置微信支付商户号，请上传账单文件")
    return finance.reconcile(db, finance.parse_trade_bill(wxpay.download_trade_bill(body.bill_date)))


@router.get("/config")
def finance_config():
    return {"wxpay_enabled": settings.wxpay_enabled, "methods": PAYMENT_METHOD}
