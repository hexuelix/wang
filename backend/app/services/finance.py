"""财务：应收账龄、微信支付账单解析与自动对账。"""
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Order, Payment

# 计入对账 / 报表的订单：不含待支付和已取消
EXCLUDED_STATUS = ("pending_pay", "cancelled")
AGING = [("d30", "30 天内", 30), ("d60", "31-60 天", 60), ("d90", "61-90 天", 90), ("over", "90 天以上", None)]


def aging_bucket(created: datetime, today: date | None = None) -> str:
    days = ((today or date.today()) - created.date()).days
    return next(key for key, _, limit in AGING if limit is None or days <= limit)


def _cent(yuan: str) -> int:
    try:
        return int((Decimal(yuan or "0") * 100).quantize(Decimal(1)))
    except InvalidOperation:
        return 0


def parse_trade_bill(text: str) -> list[dict]:
    """解析商户平台「交易账单」CSV：首行表头，明细值带 ` 前缀，末尾两行是汇总。"""
    header, rows = None, []
    for rec in csv.reader(text.splitlines()):
        if not rec or not rec[0].strip():
            continue
        if header is None:
            if rec[0].strip().lstrip("﻿") == "交易时间":
                header = [h.strip() for h in rec]
            continue
        if rec[0].strip().startswith("总"):
            break
        r = dict(zip(header, (v.strip().lstrip("`") for v in rec)))
        status = r.get("交易状态", "")
        if status == "SUCCESS":
            amount = _cent(r.get("订单金额") or r.get("应结订单金额"))
        elif status == "REFUND":
            amount = -_cent(r.get("申请退款金额") or r.get("退款金额"))
        else:  # REVOKED 已撤销等不涉及资金
            continue
        try:
            time = datetime.strptime(r.get("交易时间", ""), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        rows.append({"time": time, "kind": "pay" if status == "SUCCESS" else "refund", "amount": amount,
                     "order_no": r.get("商户订单号", ""), "trade_no": r.get("微信订单号", ""),
                     "fee": _cent(r.get("手续费"))})
    return rows


DIFF_TEXT = {"match": "一致", "amount": "金额不一致", "bill_only": "系统未入账", "sys_only": "微信账单无此笔"}


def reconcile(db: Session, bill: list[dict]) -> dict:
    """按「商户订单号 + 收款/退款」把账单和系统的微信收款记录逐笔核对。"""
    if not bill:
        raise HTTPException(400, "没有识别到账单明细，请上传商户平台下载的「交易账单」CSV 文件")
    start = min(r["time"] for r in bill).date()
    end = max(r["time"] for r in bill).date()
    window = (datetime.combine(start, datetime.min.time()), datetime.combine(end + timedelta(days=1), datetime.min.time()))

    bill_sum: dict[tuple, dict] = {}
    for r in bill:
        b = bill_sum.setdefault((r["order_no"], r["kind"]), {"amount": 0, "time": r["time"], "trade_no": r["trade_no"]})
        b["amount"] += r["amount"]

    orders = {o.order_no: o for o in db.scalars(select(Order).where(Order.order_no.in_({k[0] for k in bill_sum})))}
    # 账单里出现的订单不限日期，其余只看账单日期范围内确认的微信收款，找出「系统有、微信无」
    pays = list(db.scalars(select(Payment).where(
        Payment.method == "wechat", Payment.status.in_(("success", "refunded")),
        (Payment.order_id.in_([o.id for o in orders.values()]))
        | ((Payment.confirmed_at >= window[0]) & (Payment.confirmed_at < window[1])),
    )))
    sys_sum: dict[tuple, dict] = defaultdict(lambda: {"amount": 0, "time": None, "order": None})
    for p in pays:
        s = sys_sum[(p.order.order_no, "pay" if p.status == "success" else "refund")]
        s["amount"] += p.amount
        s["time"], s["order"] = p.confirmed_at, p.order

    items = []
    for key in sorted(set(bill_sum) | set(sys_sum), key=lambda k: (bill_sum.get(k) or sys_sum[k])["time"] or datetime.min):
        order_no, kind = key
        b, s = bill_sum.get(key), sys_sum.get(key)
        o = orders.get(order_no) or (s and s["order"])
        if b and s:
            result = "match" if b["amount"] == s["amount"] else "amount"
        else:
            result = "bill_only" if b else "sys_only"
        items.append({
            "order_no": order_no, "order_id": o.id if o else None,
            "customer": (o.user.company or o.user.nickname) if o else "",
            "kind": kind, "kind_text": "收款" if kind == "pay" else "退款",
            "bill_amount": b["amount"] if b else None, "sys_amount": s["amount"] if s else None,
            "time": (b or s)["time"].strftime("%Y-%m-%d %H:%M") if (b or s)["time"] else "",
            "trade_no": b["trade_no"] if b else "",
            "result": result, "result_text": DIFF_TEXT[result], "note": _diff_note(result, kind, o),
        })

    def total(kind, side):
        src = bill_sum if side == "bill" else sys_sum
        return sum(v["amount"] for k, v in src.items() if k[1] == kind)

    return {
        "date_from": start.isoformat(), "date_to": end.isoformat(),
        "bill": {"count": len(bill), "pay": total("pay", "bill"), "refund": total("refund", "bill"),
                 "fee": sum(r["fee"] for r in bill)},
        "system": {"count": len(sys_sum), "pay": total("pay", "sys"), "refund": total("refund", "sys")},
        "matched": sum(1 for i in items if i["result"] == "match"),
        "diff": sum(1 for i in items if i["result"] != "match"),
        "items": items,
    }


def _diff_note(result: str, kind: str, o: Order | None) -> str:
    if result == "amount":
        return "两边金额不同，请到商户平台核实"
    if result == "sys_only":
        return "系统已记账，但微信账单里没有（开发模式的模拟支付也会出现在这里）"
    if result == "bill_only":
        if not o:
            return "系统里没有这个订单号"
        if kind == "refund":
            return "微信已退款，后台订单还未点「已退款」"
        if o.pay_status in ("paid", "refunding", "refunded") or o.pay_method != "wechat":
            return "订单已用其他方式付款，客户可能重复付款，需核实退款"
        return "微信已收款但系统未入账（支付回调可能失败），请核实后处理"
    return ""
