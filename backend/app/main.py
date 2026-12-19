from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models  # noqa: F401  注册模型
from .config import settings
from .db import Base, engine, get_db
from .models import Order, Shipment, User
from .routers import admin, auth, catalog, driver, finance, inventory, orders, screen
from .security import current_user
from .services.orders import gen_no, gen_token, track

if not settings.DEBUG and settings.SECRET_KEY.startswith("please-change"):
    raise RuntimeError("生产环境请在 .env 中设置 SECRET_KEY")

app = FastAPI(title=f"{settings.APP_NAME} API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

Base.metadata.create_all(engine)
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

for r in (auth.router, catalog.router, orders.router, orders.notify_router, driver.router,
          admin.router, admin.public_router, finance.router, finance.public_router, inventory.router,
          inventory.public_router, screen.router, screen.public_router):
    app.include_router(r)


@app.get("/api/config")
def client_config():
    return {"debug": settings.DEBUG, "wx_enabled": settings.wx_enabled, "wxpay_enabled": settings.wxpay_enabled}


@app.post("/api/dev/ship-my-orders", tags=["开发调试"])
def dev_ship_my_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """开发模式：把我已付款的订单直接生成一张发货单，返回司机扫码令牌，方便单人联调运输流程。"""
    if not settings.DEBUG:
        raise HTTPException(404)
    rows = list(db.scalars(select(Order).where(
        Order.user_id == user.id, Order.shipment_id.is_(None),
        Order.status.in_(["pending_produce", "producing", "pending_ship"]),
    )))
    if not rows:
        raise HTTPException(400, "没有可发货的订单，请先下单并支付")
    s = Shipment(shipment_no=gen_no("FH"), token=gen_token(), mode="own")
    db.add(s)
    db.flush()
    for o in rows:
        o.shipment_id, o.status = s.id, "pending_ship"
    track(db, s, "created", f"已生成发货单，共 {len(rows)} 个订单，等待司机扫码接单")
    db.commit()
    return {"shipment_id": s.id, "token": s.token, "order_count": len(rows)}
