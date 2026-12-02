"""仓储接口：后台库存管理 + 仓管员小程序扫码出入库。仓管员、员工、管理员均可使用。"""
import html
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import StockItem, StockLog, User
from ..security import BACKEND_ROLES, user_from_query_token, warehouse_user
from ..services import inventory, qr
from ..services.orders import gen_token

router = APIRouter(prefix="/api/stock", tags=["仓储"], dependencies=[Depends(warehouse_user)])
public_router = APIRouter(prefix="/api/stock", tags=["仓储"])


def _item(db: Session, iid: int) -> StockItem:
    item = db.get(StockItem, iid)
    if not item:
        raise HTTPException(404, "库存物品不存在")
    return item


def _recent_logs(db: Session, item: StockItem, limit: int = 10) -> list[dict]:
    rows = db.scalars(select(StockLog).where(StockLog.item_id == item.id).order_by(StockLog.id.desc()).limit(limit))
    return [inventory.log_dict(r) for r in rows]


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    """预警数量与今日出入库笔数，用于后台角标、看板和仓管员首页。"""
    inventory.sync_products(db)
    db.commit()
    items = list(db.scalars(select(StockItem).where(StockItem.is_active.is_(True))))
    warn = {"material": 0, "product": 0}
    for i in items:
        if inventory.warn_level(i) != "normal":
            warn[i.kind] += 1
    start = datetime.combine(date.today(), datetime.min.time())
    today = dict(db.execute(select(StockLog.type, func.count()).where(StockLog.created_at >= start)
                            .group_by(StockLog.type)).all())
    return {"warn_material": warn["material"], "warn_product": warn["product"],
            "warn_total": warn["material"] + warn["product"], "today": today}


@router.get("/items")
def items(kind: str = "", keyword: str = "", warn: bool = False, active: bool | None = None,
          db: Session = Depends(get_db)):
    inventory.sync_products(db)
    db.commit()
    q = select(StockItem)
    if kind:
        q = q.where(StockItem.kind == kind)
    if keyword:
        q = q.where(StockItem.name.contains(keyword) | StockItem.spec.contains(keyword))
    if active is not None:
        q = q.where(StockItem.is_active.is_(active))
    rows = [inventory.item_dict(i) for i in db.scalars(q.order_by(StockItem.kind, StockItem.sort, StockItem.id))]
    if warn:
        rows = [r for r in rows if r["warn"] != "normal" and r["is_active"]]
    return rows


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    spec: str = ""
    unit: str = Field("公斤", min_length=1, max_length=16)
    safety_qty: float = Field(0, ge=0)
    remark: str = ""
    is_active: bool = True
    sort: int = 0


@router.post("/items")
def create_item(body: ItemIn, db: Session = Depends(get_db)):
    """新增原料。成品库存随商品自动生成，不能手动新增。"""
    item = StockItem(kind="material", token=gen_token(), **body.model_dump())
    db.add(item)
    db.commit()
    return inventory.item_dict(item)


@router.put("/items/{iid}")
def update_item(iid: int, body: ItemIn, db: Session = Depends(get_db)):
    item = _item(db, iid)
    data = body.model_dump()
    if item.kind == "product":
        # 成品的名称、规格、单位跟随商品，在商品管理里修改
        data = {k: data[k] for k in ("safety_qty", "remark", "is_active")}
    for k, v in data.items():
        setattr(item, k, v)
    db.commit()
    return inventory.item_dict(item)


@router.get("/items/{iid}")
def item_detail(iid: int, db: Session = Depends(get_db)):
    item = _item(db, iid)
    return {**inventory.item_dict(item), "logs": _recent_logs(db, item)}


@router.get("/scan/{token}")
def scan(token: str, db: Session = Depends(get_db)):
    """仓管员扫物品二维码。"""
    item = db.scalar(select(StockItem).where(StockItem.token == token))
    if not item:
        raise HTTPException(404, "二维码无效或物品已删除")
    return {**inventory.item_dict(item), "logs": _recent_logs(db, item)}


class MoveIn(BaseModel):
    # in 入库 / out 出库 / check 盘点（qty 填实际清点数量）
    type: str
    qty: float = Field(le=1_000_000)
    remark: str = Field("", max_length=200)


@router.post("/items/{iid}/move")
def move(iid: int, body: MoveIn, user: User = Depends(warehouse_user), db: Session = Depends(get_db)):
    item = _item(db, iid)
    log = inventory.move(db, item, body.type, body.qty, user, body.remark.strip())
    db.commit()
    return {**inventory.item_dict(item), "log": inventory.log_dict(log), "logs": _recent_logs(db, item)}


@router.get("/logs")
def logs(item_id: int | None = None, kind: str = "", type: str = "", keyword: str = "", date_from: str = "",
         date_to: str = "", page: int = 1, size: int = 20, db: Session = Depends(get_db)):
    q = select(StockLog).join(StockItem, StockLog.item_id == StockItem.id)
    if item_id:
        q = q.where(StockLog.item_id == item_id)
    if kind:
        q = q.where(StockItem.kind == kind)
    if type:
        q = q.where(StockLog.type.in_(type.split(",")))
    if keyword:
        q = q.where(StockItem.name.contains(keyword) | StockLog.remark.contains(keyword))
    if date_from:
        q = q.where(StockLog.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        q = q.where(StockLog.created_at < datetime.fromisoformat(date_to) + timedelta(days=1))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(StockLog.id.desc()).offset((max(page, 1) - 1) * size).limit(min(size, 100)))
    return {"items": [inventory.log_dict(r) for r in rows], "total": total}


@router.get("/items/{iid}/qrcode")
def item_qrcode(iid: int, db: Session = Depends(get_db)):
    return Response(qr.make_png("stock", _item(db, iid).token), media_type="image/png")


@public_router.get("/labels", response_class=HTMLResponse)
def labels(ids: str, token: str, db: Session = Depends(get_db)):
    """打印物品二维码标签，贴在货架或包装上。浏览器打开 ?ids=1,2&token=后台登录令牌。"""
    user_from_query_token(token, db, BACKEND_ROLES)
    id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()]
    rows = list(db.scalars(select(StockItem).where(StockItem.id.in_(id_list)).order_by(StockItem.kind, StockItem.sort, StockItem.id)))
    if not rows:
        raise HTTPException(404, "请选择要打印的物品")
    e = html.escape
    cards = "".join(f"""
      <div class="label"><img src="{qr.make_data_uri("stock", i.token)}">
        <div><div class="kind">{e(inventory.KIND[i.kind])}</div><div class="name">{e(i.name)}</div>
        <div class="spec">{e(i.spec)}　单位：{e(i.unit)}</div><div class="tip">{e(settings.APP_NAME)} · 微信扫码出入库</div></div>
      </div>""" for i in rows)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>库存标签</title>
    <style>
      body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:16px;color:#111}}
      .grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}}
      .label{{display:flex;align-items:center;gap:12px;border:1px dashed #999;border-radius:8px;padding:12px;page-break-inside:avoid}}
      .label img{{width:120px;height:120px}}
      .kind{{display:inline-block;font-size:12px;padding:1px 8px;border:1px solid #111;border-radius:10px}}
      .name{{font-size:22px;font-weight:700;margin:6px 0 4px}} .spec{{font-size:13px;color:#555}}
      .tip{{font-size:11px;color:#888;margin-top:8px}}
    </style></head><body onload="window.print()"><div class="grid">{cards}</div></body></html>"""
