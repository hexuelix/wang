"""初始化基础数据：会员等级、商品分类、示例商品、后台管理员账号。

用法：.venv/bin/python seed.py
"""
from sqlalchemy import select

from app.db import SessionLocal
from app.main import app  # noqa: F401  确保建表
from app.models import Category, MemberLevel, Product, ProductLevelPrice, User
from app.security import hash_password

LEVELS = [("普通", 0, 0), ("银牌", 1, 0), ("金牌", 2, 0), ("钻石", 3, 0)]
# 分类 -> [(名称, 规格, 单位, 标准价(分), [银牌, 金牌, 钻石]价格, 起订量, 描述)]
CATALOG = {
    "招牌馒头": [
        ("老面大馒头", "10个/袋", "袋", 1200, [1150, 1100, 1000], 1, "传统老面发酵，麦香浓郁，松软有嚼劲"),
        ("奶香小馒头", "20个/袋", "袋", 1500, [1450, 1380, 1280], 1, "鲜牛奶和面，奶香细腻，老人孩子都爱吃"),
        ("手工刀切馒头", "12个/袋", "袋", 1300, [1250, 1180, 1100], 1, "手工揉制，方正刀切，口感紧实"),
    ],
    "包子": [
        ("鲜肉大包", "6个/袋", "袋", 1800, [1720, 1650, 1550], 1, "精选前腿肉，皮薄馅大汁多"),
        ("香菇青菜包", "6个/袋", "袋", 1500, [1450, 1380, 1300], 1, "香菇青菜清爽不腻"),
        ("豆沙包", "8个/袋", "袋", 1400, [1350, 1280, 1200], 1, "自制红豆沙，甜而不腻"),
    ],
    "花卷": [
        ("葱油花卷", "10个/袋", "袋", 1300, [1250, 1180, 1100], 1, "葱香四溢，层次分明"),
        ("椒盐花卷", "10个/袋", "袋", 1300, [1250, 1180, 1100], 1, "咸香可口，早餐首选"),
    ],
    "杂粮系列": [
        ("玉米面馒头", "10个/袋", "袋", 1400, [1350, 1280, 1200], 1, "粗粮细做，健康饱腹"),
        ("紫薯馒头", "10个/袋", "袋", 1500, [1450, 1380, 1300], 1, "天然紫薯，颜色好看营养高"),
        ("全麦馒头", "10个/袋", "袋", 1600, [1550, 1480, 1400], 1, "全麦粉制作，富含膳食纤维"),
    ],
    "食堂批量": [
        ("食堂大馒头（整箱）", "100个/箱", "箱", 9800, [9500, 9200, 8800], 2, "食堂、工地专供，2 箱起订"),
        ("食堂肉包（整箱）", "60个/箱", "箱", 13800, [13300, 12800, 12000], 2, "食堂专供，2 箱起订"),
    ],
}


def main():
    db = SessionLocal()
    if db.scalar(select(MemberLevel.id).limit(1)):
        print("已存在数据，跳过初始化")
        return
    levels = [MemberLevel(name=n, sort=s, min_order_amount=m) for n, s, m in LEVELS]
    db.add_all(levels)
    db.flush()
    for ci, (cname, items) in enumerate(CATALOG.items()):
        c = Category(name=cname, sort=ci)
        db.add(c)
        db.flush()
        for pi, (name, spec, unit, price, lv_prices, min_qty, desc) in enumerate(items):
            p = Product(category_id=c.id, name=name, spec=spec, unit=unit, price=price, min_qty=min_qty,
                        description=desc, sort=pi, stock_status="low" if pi == 2 else "normal")
            db.add(p)
            db.flush()
            for lv, lp in zip(levels[1:], lv_prices):
                db.add(ProductLevelPrice(product_id=p.id, level_id=lv.id, price=lp))
    db.add(User(phone="13800000000", nickname="管理员", role="admin", password_hash=hash_password("admin123")))
    db.commit()
    print("初始化完成。后台管理员：13800000000 / admin123（请及时修改密码）")


if __name__ == "__main__":
    main()
