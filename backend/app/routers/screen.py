"""车间大屏看板。

数据有两套：real 实时查库 / custom 后台手填，管理员在「大屏设置」切换。
大屏接口不返回当前模式，两套数据结构完全一致，大屏上看不出区别。
电视通过带 key 的专用链接访问，key 只能读大屏数据，可随时重置。
"""
import hmac
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Order, OrderItem, Setting, Shipment, ShipmentTrack, StockItem
from ..security import user_from_query_token
from ..services.inventory import warn_level
from .admin import admin_only

router = APIRouter(prefix="/api/admin/screen", tags=["车间大屏"], dependencies=[Depends(admin_only)])
public_router = APIRouter(prefix="/api/screen", tags=["车间大屏"])

SETTING_KEY = "screen"
DONE = ("pending_ship", "shipping", "completed")


class Stats(BaseModel):
    today_orders: int = 0  # 今日订单
    produce_qty: int = 0  # 待生产件数（含生产中）
    producing: int = 0  # 生产中订单
    pending_ship: int = 0  # 待发货订单
    shipped_today: int = 0  # 今日发车


class Task(BaseModel):
    name: str = Field(max_length=64)
    spec: str = ""
    unit: str = ""
    pending_qty: int = 0
    producing_qty: int = 0
    order_count: int = 0


class Slot(BaseModel):
    label: str = Field(max_length=64)
    total: int = 0
    done: int = 0


class Material(BaseModel):
    name: str = Field(max_length=64)
    spec: str = ""
    unit: str = ""
    qty: float = 0
    safety_qty: float = 0


class Event(BaseModel):
    time: str = ""
    text: str = Field(max_length=255)


class Trend(BaseModel):
    date: str = ""
    orders: int = 0
    qty: int = 0


class ScreenData(BaseModel):
    stats: Stats = Stats()
    tasks: list[Task] = Field(default_factory=list, max_length=50)
    slots: list[Slot] = Field(default_factory=list, max_length=20)
    materials: list[Material] = Field(default_factory=list, max_length=30)
    events: list[Event] = Field(default_factory=list, max_length=30)
    trend: list[Trend] = Field(default_factory=list, max_length=14)


def _slot_start(slot: str) -> int:
    m = re.search(r"(\d+):(\d+)", slot)
    return int(m[1]) * 60 + int(m[2]) if m else 24 * 60


def real_data(db: Session) -> dict:
    today = date.today()
    start = datetime.combine(today, datetime.min.time())
    in_produce = Order.status.in_(["pending_produce", "producing"])

    stats = {
        "today_orders": db.scalar(select(func.count()).where(Order.created_at >= start, Order.status != "cancelled")),
        "produce_qty": db.scalar(select(func.coalesce(func.sum(OrderItem.qty), 0))
                                 .join(Order, OrderItem.order_id == Order.id).where(in_produce)),
        "producing": db.scalar(select(func.count()).where(Order.status == "producing")),
        "pending_ship": db.scalar(select(func.count()).where(Order.status == "pending_ship")),
        "shipped_today": db.scalar(select(func.count()).where(Shipment.departed_at >= start)),
    }

    pending = func.sum(case((Order.status == "pending_produce", OrderItem.qty), else_=0))
    producing = func.sum(case((Order.status == "producing", OrderItem.qty), else_=0))
    q = (select(OrderItem.name, OrderItem.spec, OrderItem.unit, pending, producing, func.count(func.distinct(Order.id)))
         .join(Order, OrderItem.order_id == Order.id).where(in_produce)
         .group_by(OrderItem.product_id, OrderItem.name, OrderItem.spec, OrderItem.unit)
         .order_by(func.sum(OrderItem.qty).desc()).limit(30))
    tasks = [{"name": r[0], "spec": r[1], "unit": r[2], "pending_qty": int(r[3] or 0), "producing_qty": int(r[4] or 0),
              "order_count": r[5]} for r in db.execute(q)]

    # 今天、明天各送达时段的出货进度（已生产完成即算完成）
    slots = []
    for d, name in ((today, "今天"), (today + timedelta(days=1), "明天")):
        q = (select(Order.expected_slot, func.count(), func.sum(case((Order.status.in_(DONE), 1), else_=0)))
             .where(Order.expected_date == d.isoformat(), Order.status.notin_(["cancelled", "pending_pay"]))
             .group_by(Order.expected_slot))
        for slot, total, done in sorted(db.execute(q), key=lambda r: _slot_start(r[0])):
            slots.append({"label": f"{name} {slot or '未选时段'}", "total": total, "done": int(done or 0)})

    materials = [i for i in db.scalars(select(StockItem).where(StockItem.kind == "material", StockItem.is_active.is_(True)))
                 if warn_level(i) != "normal"]
    materials.sort(key=lambda i: i.qty / i.safety_qty if i.safety_qty > 0 else -1)
    materials = [{"name": i.name, "spec": i.spec, "unit": i.unit, "qty": i.qty, "safety_qty": i.safety_qty}
                 for i in materials[:10]]

    events = []
    for t, s in db.execute(select(ShipmentTrack, Shipment).join(Shipment, ShipmentTrack.shipment_id == Shipment.id)
                           .where(ShipmentTrack.event != "location").order_by(ShipmentTrack.id.desc()).limit(12)):
        fmt = "%H:%M" if t.created_at.date() == today else "%m-%d %H:%M"
        events.append({"time": t.created_at.strftime(fmt), "text": f"{s.plate_no or s.shipment_no}：{t.text}"})

    # 近 7 天订单数与件数（按下单日期）
    trend = {(today - timedelta(days=i)).isoformat(): {"orders": 0, "qty": 0} for i in range(6, -1, -1)}
    q = (select(Order.created_at, func.sum(OrderItem.qty)).join(OrderItem, OrderItem.order_id == Order.id)
         .where(Order.created_at >= start - timedelta(days=6), Order.status != "cancelled").group_by(Order.id))
    for created, qty in db.execute(q):
        d = trend.get(created.date().isoformat())
        if d:
            d["orders"] += 1
            d["qty"] += int(qty or 0)

    return ScreenData(stats=stats, tasks=tasks, slots=slots, materials=materials, events=events,
                      trend=[{"date": k, **v} for k, v in trend.items()]).model_dump()


def custom_data(custom: dict) -> dict:
    """自定义数据原样返回，只把趋势日期滚动到最近几天，免得画面里出现旧日期。"""
    data = ScreenData(**custom).model_dump()
    n = len(data["trend"])
    for i, t in enumerate(data["trend"]):
        t["date"] = (date.today() - timedelta(days=n - 1 - i)).isoformat()
    return data


def _setting(db: Session) -> Setting:
    s = db.get(Setting, SETTING_KEY)
    if not s:
        # 首次使用：自定义数据先用当前真实数据填好，方便在此基础上修改
        s = Setting(key=SETTING_KEY, value={"mode": "real", "title": "馒小皖 · 车间生产看板", "refresh": 30,
                                            "key": secrets.token_urlsafe(16), "custom": real_data(db)})
        db.add(s)
        db.commit()
    return s


@public_router.get("/data")
def screen_data(key: str = "", token: str = "", preview: str = "", db: Session = Depends(get_db)):
    """大屏数据。电视用 key 访问；管理员在后台预览时用 token，可通过 preview 指定看哪套数据。"""
    cfg = _setting(db).value
    mode = cfg["mode"]
    if token:
        user_from_query_token(token, db, roles=("admin",))
        if preview in ("real", "custom"):
            mode = preview
    elif not key or not hmac.compare_digest(key, cfg["key"]):
        raise HTTPException(401, "大屏链接无效或已重置")
    data = real_data(db) if mode == "real" else custom_data(cfg["custom"])
    return {"title": cfg["title"], "refresh": cfg["refresh"], **data}


@router.get("")
def get_config(db: Session = Depends(get_db)):
    return _setting(db).value


class ConfigIn(BaseModel):
    mode: Literal["real", "custom"]
    title: str = Field(min_length=1, max_length=40)
    refresh: int = Field(30, ge=10, le=600)
    custom: ScreenData


@router.put("")
def save_config(body: ConfigIn, db: Session = Depends(get_db)):
    s = _setting(db)
    # JSON 列需要整体赋值才会被识别为修改
    s.value = {**s.value, **body.model_dump()}
    db.commit()
    return s.value


@router.post("/reset-key")
def reset_key(db: Session = Depends(get_db)):
    """重置大屏访问密钥，旧链接立即失效。"""
    s = _setting(db)
    s.value = {**s.value, "key": secrets.token_urlsafe(16)}
    db.commit()
    return {"key": s.value["key"]}


@router.get("/real")
def get_real(db: Session = Depends(get_db)):
    """当前真实数据，用于「用真实数据填充」自定义数据。"""
    return real_data(db)
