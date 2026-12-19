"""数据模型。金额统一以「分」为单位的整数存储，避免浮点误差。"""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.now()


class MemberLevel(Base):
    __tablename__ = "member_levels"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(32))
    sort: Mapped[int] = mapped_column(Integer, default=0)
    # 起订金额（分），0 表示不限制
    min_order_amount: Mapped[int] = mapped_column(Integer, default=0)
    remark: Mapped[str] = mapped_column(String(255), default="")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    openid: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20), default="", index=True)
    nickname: Mapped[str] = mapped_column(String(64), default="")
    avatar: Mapped[str] = mapped_column(String(255), default="")
    company: Mapped[str] = mapped_column(String(128), default="")
    contact_name: Mapped[str] = mapped_column(String(32), default="")
    # customer / staff / admin / warehouse 仓管员；司机用 is_driver 标记，同一个微信号可以既是客户也是司机
    role: Mapped[str] = mapped_column(String(16), default="customer")
    is_driver: Mapped[bool] = mapped_column(Boolean, default=False)
    driver_name: Mapped[str] = mapped_column(String(32), default="")
    driver_phone: Mapped[str] = mapped_column(String(20), default="")
    plate_no: Mapped[str] = mapped_column(String(16), default="")
    level_id: Mapped[int | None] = mapped_column(ForeignKey("member_levels.id"))
    # 月结客户：下单不付款，按期统一结算
    monthly_credit: Mapped[bool] = mapped_column(Boolean, default=False)
    password_hash: Mapped[str] = mapped_column(String(128), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    level: Mapped[MemberLevel | None] = relationship()


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(32))
    sort: Mapped[int] = mapped_column(Integer, default=0)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    spec: Mapped[str] = mapped_column(String(64), default="")
    unit: Mapped[str] = mapped_column(String(16), default="袋")
    image: Mapped[str] = mapped_column(String(255), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    # 商品标准价（分）
    price: Mapped[int] = mapped_column(Integer, default=0)
    # normal / low / out
    stock_status: Mapped[str] = mapped_column(String(16), default="normal")
    on_sale: Mapped[bool] = mapped_column(Boolean, default=True)
    min_qty: Mapped[int] = mapped_column(Integer, default=1)
    sort: Mapped[int] = mapped_column(Integer, default=0)

    category: Mapped[Category] = relationship()


class ProductLevelPrice(Base):
    __tablename__ = "product_level_prices"
    __table_args__ = (UniqueConstraint("product_id", "level_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("member_levels.id"))
    price: Mapped[int] = mapped_column(Integer)


class CustomerPrice(Base):
    __tablename__ = "customer_prices"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    price: Mapped[int] = mapped_column(Integer)


class Address(Base):
    __tablename__ = "addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(32))
    phone: Mapped[str] = mapped_column(String(20))
    region: Mapped[str] = mapped_column(String(128), default="")
    detail: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column()
    lng: Mapped[float | None] = mapped_column()
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[int] = mapped_column(Integer, default=1)

    product: Mapped[Product] = relationship()


class Shipment(Base):
    """发货单（一车一单，可装多个订单）。司机扫发货单上的小程序码进入运输流程。"""

    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_no: Mapped[str] = mapped_column(String(32), unique=True)
    # 小程序码 scene 里携带的随机令牌
    token: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    # own 自有车辆 / ymm 运满满 / pickup 客户自提
    mode: Mapped[str] = mapped_column(String(16), default="own")
    # pending 待发货 / departed 已发车 / in_transit 运输中 / signed 已签收
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    driver_name: Mapped[str] = mapped_column(String(32), default="")
    driver_phone: Mapped[str] = mapped_column(String(20), default="")
    plate_no: Mapped[str] = mapped_column(String(16), default="")
    eta: Mapped[str] = mapped_column(String(32), default="")
    freight: Mapped[int] = mapped_column(Integer, default=0)
    remark: Mapped[str] = mapped_column(String(255), default="")
    last_lat: Mapped[float | None] = mapped_column()
    last_lng: Mapped[float | None] = mapped_column()
    last_located_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime)

    orders: Mapped[list["Order"]] = relationship(back_populates="shipment")
    tracks: Mapped[list["ShipmentTrack"]] = relationship(
        order_by="ShipmentTrack.id.desc()", cascade="all, delete-orphan"
    )


class ShipmentTrack(Base):
    __tablename__ = "shipment_tracks"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id"), index=True)
    # created / claim / depart / location / sign / note
    event: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(String(255), default="")
    lat: Mapped[float | None] = mapped_column()
    lng: Mapped[float | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # pending_pay 待支付 / pending_produce 待生产 / producing 生产中 / pending_ship 待发货
    # shipping 配送中 / completed 已完成 / cancelled 已取消
    status: Mapped[str] = mapped_column(String(20), index=True)
    # wechat / transfer 对公转账 / monthly 月结
    pay_method: Mapped[str] = mapped_column(String(16))
    # unpaid / reviewing 凭证待审核 / paid / monthly / refunding / refunded
    pay_status: Mapped[str] = mapped_column(String(16), default="unpaid")
    total_amount: Mapped[int] = mapped_column(Integer)
    item_count: Mapped[int] = mapped_column(Integer)
    contact_name: Mapped[str] = mapped_column(String(32))
    contact_phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column()
    lng: Mapped[float | None] = mapped_column()
    expected_date: Mapped[str] = mapped_column(String(16), default="")
    expected_slot: Mapped[str] = mapped_column(String(32), default="")
    remark: Mapped[str] = mapped_column(String(255), default="")
    cancel_reason: Mapped[str] = mapped_column(String(255), default="")
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipments.id"), index=True)

    # 签收：paper 纸质签收单拍照 / electronic 电子签名
    sign_token: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    sign_type: Mapped[str] = mapped_column(String(16), default="")
    sign_photos: Mapped[list] = mapped_column(JSON, default=list)
    customer_sign: Mapped[str] = mapped_column(String(255), default="")
    customer_signed_at: Mapped[datetime | None] = mapped_column(DateTime)
    driver_sign: Mapped[str] = mapped_column(String(255), default="")
    signer_name: Mapped[str] = mapped_column(String(32), default="")
    sign_remark: Mapped[str] = mapped_column(String(255), default="")
    sign_lat: Mapped[float | None] = mapped_column()
    sign_lng: Mapped[float | None] = mapped_column()

    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    produced_at: Mapped[datetime | None] = mapped_column(DateTime)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped[User] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")
    shipment: Mapped[Shipment | None] = relationship(back_populates="orders")
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.id.desc()", back_populates="order")


class OrderItem(Base):
    """下单时锁定价格与商品快照，后续调价不影响已下订单。"""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    name: Mapped[str] = mapped_column(String(64))
    spec: Mapped[str] = mapped_column(String(64), default="")
    unit: Mapped[str] = mapped_column(String(16), default="")
    image: Mapped[str] = mapped_column(String(255), default="")
    price: Mapped[int] = mapped_column(Integer)
    qty: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    # wechat / transfer 对公转账 / cash 现金或其他（月结结算时）
    method: Mapped[str] = mapped_column(String(16))
    # 退款记录为负数
    amount: Mapped[int] = mapped_column(Integer)
    # pending 待支付 / success 已收款 / rejected 凭证驳回 / closed 未支付已关闭 / refunded 退款
    status: Mapped[str] = mapped_column(String(16), default="pending")
    # 微信支付订单号 / 银行流水号
    trade_no: Mapped[str] = mapped_column(String(64), default="")
    voucher: Mapped[str] = mapped_column(String(255), default="")
    remark: Mapped[str] = mapped_column(String(255), default="")
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)

    order: Mapped[Order] = relationship(back_populates="payments")
    operator: Mapped[User | None] = relationship()


class StockItem(Base):
    """库存物品：原料（material）和成品（product）分开管理，成品与商品一一对应。

    每个物品一个二维码（token），贴在货架或包装上，仓管员扫码出入库。
    数量用浮点数：原料常按公斤计，可能有小数；成品按袋 / 箱计。
    """

    __tablename__ = "stock_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    # material 原料 / product 成品
    kind: Mapped[str] = mapped_column(String(16), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    spec: Mapped[str] = mapped_column(String(64), default="")
    unit: Mapped[str] = mapped_column(String(16), default="")
    qty: Mapped[float] = mapped_column(default=0)
    # 预警下限，库存 ≤ 该值时预警；0 表示不预警
    safety_qty: Mapped[float] = mapped_column(default=0)
    token: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    remark: Mapped[str] = mapped_column(String(255), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    product: Mapped[Product | None] = relationship()


class StockLog(Base):
    """出入库流水，qty 为变动量（入库为正、出库为负），balance 为变动后的结存。"""

    __tablename__ = "stock_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("stock_items.id"), index=True)
    # in 入库 / out 出库 / check 盘点 / ship 发货自动扣减
    type: Mapped[str] = mapped_column(String(16))
    qty: Mapped[float] = mapped_column()
    balance: Mapped[float] = mapped_column()
    remark: Mapped[str] = mapped_column(String(255), default="")
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipments.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)

    item: Mapped[StockItem] = relationship()
    operator: Mapped[User | None] = relationship()


class Setting(Base):
    """系统配置（键值），如车间大屏的数据模式、自定义数据、访问密钥。"""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
