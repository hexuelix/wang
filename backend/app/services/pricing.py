"""价格优先级：客户专属价 > 会员等级价 > 商品标准价"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CustomerPrice, Product, ProductLevelPrice, User


def price_map(db: Session, user: User | None, products: list[Product]) -> dict[int, int]:
    prices = {p.id: p.price for p in products}
    if not user or not products:
        return prices
    ids = list(prices)
    if user.level_id:
        rows = db.scalars(
            select(ProductLevelPrice).where(
                ProductLevelPrice.level_id == user.level_id, ProductLevelPrice.product_id.in_(ids)
            )
        )
        for r in rows:
            prices[r.product_id] = r.price
    rows = db.scalars(
        select(CustomerPrice).where(CustomerPrice.user_id == user.id, CustomerPrice.product_id.in_(ids))
    )
    for r in rows:
        prices[r.product_id] = r.price
    return prices
