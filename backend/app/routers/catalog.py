from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Address, CartItem, Category, Product, User
from ..security import current_user, optional_user
from ..services.pricing import price_map

router = APIRouter(prefix="/api", tags=["商品、购物车、地址"])

STOCK_TEXT = {"normal": "现货", "low": "库存紧张", "out": "暂时缺货"}


def product_dict(p: Product, price: int) -> dict:
    return {
        "id": p.id,
        "category_id": p.category_id,
        "name": p.name,
        "spec": p.spec,
        "unit": p.unit,
        "image": p.image,
        "description": p.description,
        "price": price,
        "std_price": p.price,
        "stock_status": p.stock_status,
        "stock_text": STOCK_TEXT.get(p.stock_status, ""),
        "min_qty": p.min_qty,
    }


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    rows = db.scalars(select(Category).order_by(Category.sort, Category.id))
    return [{"id": c.id, "name": c.name} for c in rows]


@router.get("/products")
def products(
    category_id: int | None = None,
    keyword: str = "",
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
):
    q = select(Product).where(Product.on_sale.is_(True)).order_by(Product.sort, Product.id)
    if category_id:
        q = q.where(Product.category_id == category_id)
    if keyword:
        q = q.where(Product.name.contains(keyword))
    rows = list(db.scalars(q))
    prices = price_map(db, user, rows)
    return [product_dict(p, prices[p.id]) for p in rows]


@router.get("/products/{pid}")
def product_detail(pid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    p = db.get(Product, pid)
    if not p or not p.on_sale:
        raise HTTPException(404, "商品不存在或已下架")
    return product_dict(p, price_map(db, user, [p])[p.id])


# ---------- 购物车 ----------


def cart_payload(db: Session, user: User) -> dict:
    rows = list(db.scalars(select(CartItem).where(CartItem.user_id == user.id).order_by(CartItem.id)))
    prices = price_map(db, user, [r.product for r in rows])
    items = []
    for r in rows:
        p = r.product
        items.append(
            {
                "id": r.id,
                "qty": r.qty,
                "available": p.on_sale and p.stock_status != "out",
                "product": product_dict(p, prices[p.id]),
            }
        )
    total = sum(i["qty"] * i["product"]["price"] for i in items if i["available"])
    count = sum(i["qty"] for i in items if i["available"])
    return {"items": items, "total": total, "count": count}


@router.get("/cart")
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_payload(db, user)


class CartSetIn(BaseModel):
    product_id: int
    qty: int


@router.post("/cart/set")
def cart_set(body: CartSetIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """设置某商品在购物车中的数量，qty<=0 表示移除。"""
    item = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == body.product_id))
    if body.qty <= 0:
        if item:
            db.delete(item)
    else:
        p = db.get(Product, body.product_id)
        if not p or not p.on_sale:
            raise HTTPException(400, "商品已下架")
        if item:
            item.qty = min(body.qty, 9999)
        else:
            db.add(CartItem(user_id=user.id, product_id=p.id, qty=min(body.qty, 9999)))
    db.commit()
    return cart_payload(db, user)


@router.delete("/cart")
def cart_clear(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for item in db.scalars(select(CartItem).where(CartItem.user_id == user.id)):
        db.delete(item)
    db.commit()
    return cart_payload(db, user)


# ---------- 收货地址 ----------


class AddressIn(BaseModel):
    name: str
    phone: str
    region: str = ""
    detail: str
    lat: float | None = None
    lng: float | None = None
    is_default: bool = False


def address_dict(a: Address) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "phone": a.phone,
        "region": a.region,
        "detail": a.detail,
        "lat": a.lat,
        "lng": a.lng,
        "is_default": a.is_default,
        "full": f"{a.region}{a.detail}",
    }


def _own_address(db: Session, user: User, aid: int) -> Address:
    a = db.get(Address, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "地址不存在")
    return a


def _clear_default(db: Session, user: User):
    for a in db.scalars(select(Address).where(Address.user_id == user.id, Address.is_default.is_(True))):
        a.is_default = False


@router.get("/addresses")
def addresses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Address).where(Address.user_id == user.id).order_by(Address.is_default.desc(), Address.id.desc())
    )
    return [address_dict(a) for a in rows]


@router.post("/addresses")
def create_address(body: AddressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    has_any = db.scalar(select(Address.id).where(Address.user_id == user.id).limit(1))
    if body.is_default or not has_any:
        _clear_default(db, user)
        body.is_default = True
    a = Address(user_id=user.id, **body.model_dump())
    db.add(a)
    db.commit()
    return address_dict(a)


@router.put("/addresses/{aid}")
def update_address(aid: int, body: AddressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _own_address(db, user, aid)
    if body.is_default:
        _clear_default(db, user)
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    db.commit()
    return address_dict(a)


@router.delete("/addresses/{aid}")
def delete_address(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own_address(db, user, aid))
    db.commit()
    return {"ok": True}
