"""仓储：原料 / 成品库存、扫码出入库、发货自动扣减、低库存预警。"""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Product, Shipment, StockItem, StockLog, User
from .orders import fmt, gen_token

KIND = {"material": "原料", "product": "成品"}
LOG_TYPE = {"in": "入库", "out": "出库", "check": "盘点", "ship": "发货出库"}
# negative 负库存（发货扣减时入库漏登）/ empty 已用完 / low 低于预警线 / normal 正常
WARN_TEXT = {"negative": "负库存", "empty": "已用完", "low": "库存不足", "normal": "正常"}


def q3(x: float) -> float:
    """数量保留 3 位小数，避免浮点累加误差（+ 0.0 把 -0.0 变成 0.0）。"""
    return round(x, 3) + 0.0


def warn_level(item: StockItem) -> str:
    if item.qty < 0:
        return "negative"
    if item.safety_qty > 0 and item.qty <= 0:
        return "empty"
    if item.safety_qty > 0 and item.qty <= item.safety_qty:
        return "low"
    return "normal"


def item_dict(item: StockItem) -> dict:
    level = warn_level(item)
    return {
        "id": item.id,
        "kind": item.kind,
        "kind_text": KIND.get(item.kind, item.kind),
        "product_id": item.product_id,
        "name": item.name,
        "spec": item.spec,
        "unit": item.unit,
        "qty": item.qty,
        "safety_qty": item.safety_qty,
        "warn": level,
        "warn_text": WARN_TEXT[level],
        "token": item.token,
        "remark": item.remark,
        "is_active": item.is_active,
        "sort": item.sort,
    }


def log_dict(log: StockLog) -> dict:
    return {
        "id": log.id,
        "item_id": log.item_id,
        "name": log.item.name,
        "spec": log.item.spec,
        "unit": log.item.unit,
        "kind": log.item.kind,
        "type": log.type,
        "type_text": LOG_TYPE.get(log.type, log.type),
        "qty": log.qty,
        "balance": log.balance,
        "remark": log.remark,
        "operator": log.operator.nickname if log.operator else "",
        "shipment_id": log.shipment_id,
        "created_at": fmt(log.created_at),
    }


def sync_products(db: Session):
    """每个商品对应一个成品库存，名称规格跟随商品。"""
    items = {i.product_id: i for i in db.scalars(select(StockItem).where(StockItem.kind == "product"))}
    for p in db.scalars(select(Product)):
        item = items.get(p.id)
        if not item:
            db.add(StockItem(kind="product", product_id=p.id, name=p.name, spec=p.spec, unit=p.unit,
                             token=gen_token(), sort=p.sort))
        elif (item.name, item.spec, item.unit) != (p.name, p.spec, p.unit):
            item.name, item.spec, item.unit = p.name, p.spec, p.unit
    db.flush()


def change(db: Session, item: StockItem, type_: str, delta: float, operator: User | None = None,
           remark: str = "", shipment_id: int | None = None) -> StockLog:
    item.qty = q3(item.qty + delta)
    log = StockLog(item_id=item.id, type=type_, qty=q3(delta), balance=item.qty, remark=remark,
                   operator_id=operator.id if operator else None, shipment_id=shipment_id)
    db.add(log)
    return log


def move(db: Session, item: StockItem, type_: str, qty: float, operator: User, remark: str = "") -> StockLog:
    """仓管员手动出入库。盘点时 qty 为实际清点数量，按差额记账。"""
    if not item.is_active:
        raise HTTPException(400, "该物品已停用")
    qty = q3(qty)
    if type_ == "in":
        if qty <= 0:
            raise HTTPException(400, "入库数量必须大于 0")
        return change(db, item, "in", qty, operator, remark)
    if type_ == "out":
        if qty <= 0:
            raise HTTPException(400, "出库数量必须大于 0")
        if qty > item.qty:
            raise HTTPException(400, f"库存不足，当前结存 {item.qty:g}{item.unit}，如账实不符请先盘点")
        return change(db, item, "out", -qty, operator, remark)
    if type_ == "check":
        if qty < 0:
            raise HTTPException(400, "盘点数量不能小于 0")
        return change(db, item, "check", qty - item.qty, operator, remark or f"盘点前结存 {item.qty:g}")
    raise HTTPException(400, "操作类型不正确")


def deduct_for_shipment(db: Session, s: Shipment):
    """发车时按发货单扣减成品库存。库存不足也照常扣成负数，提示入库漏登，不阻塞发货。"""
    if db.scalar(select(StockLog.id).where(StockLog.shipment_id == s.id, StockLog.type == "ship").limit(1)):
        return
    need: dict[int, int] = {}
    for o in s.orders:
        if o.status == "cancelled":
            continue
        for i in o.items:
            need[i.product_id] = need.get(i.product_id, 0) + i.qty
    if not need:
        return
    sync_products(db)
    items = db.scalars(select(StockItem).where(StockItem.product_id.in_(need)))
    for item in items:
        change(db, item, "ship", -need[item.product_id], remark=f"发货单 {s.shipment_no}", shipment_id=s.id)
