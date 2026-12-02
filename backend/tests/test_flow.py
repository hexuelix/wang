"""端到端流程测试：.venv/bin/python -m pytest -q"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["DEBUG"] = "true"
os.environ["WX_APPID"] = ""

from fastapi.testclient import TestClient  # noqa: E402

import seed  # noqa: E402
from app.main import app  # noqa: E402

seed.main()
client = TestClient(app)


def login(dev_id: str, phone: str = "13900000000") -> dict:
    """模拟微信登录；默认顺带绑定手机号（下单需要），phone 传空则不绑定。"""
    r = client.post("/api/auth/wx-login", json={"dev_openid": dev_id})
    assert r.status_code == 200, r.text
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    if phone:
        assert client.post("/api/auth/phone", headers=headers, json={"phone": phone}).status_code == 200
    return headers


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def test_full_flow():
    admin = {"Authorization": "Bearer " + ok(client.post("/api/admin/login",
                                                         json={"phone": "13800000000", "password": "admin123"}))["token"]}
    cust = login("customer-a")
    driver = login("driver-a")
    receiver = login("canteen-receiver")
    me = ok(client.get("/api/me", headers=cust))

    # 会员价：设为金牌，并给第一个商品设置专属价
    levels = {lv["name"]: lv["id"] for lv in ok(client.get("/api/admin/levels", headers=admin))}
    ok(client.put(f"/api/admin/customers/{me['id']}", headers=admin,
                  json={"level_id": levels["金牌"], "special_prices": {"1": 900}}))
    products = ok(client.get("/api/products", headers=cust))
    by_id = {p["id"]: p for p in products}
    p1, p2 = by_id[1], by_id[2]
    assert p1["price"] == 900 and p1["std_price"] == 1200  # 专属价优先
    assert p2["price"] == 1380  # 金牌价

    # 购物车 + 地址 + 下单
    ok(client.post("/api/cart/set", headers=cust, json={"product_id": p1["id"], "qty": 3}))
    cart = ok(client.post("/api/cart/set", headers=cust, json={"product_id": p2["id"], "qty": 2}))
    assert cart["total"] == 900 * 3 + 1380 * 2
    addr = ok(client.post("/api/addresses", headers=cust, json={
        "name": "王经理", "phone": "13900000001", "region": "安徽省合肥市蜀山区", "detail": "某某学校食堂"}))
    assert addr["is_default"]
    order = ok(client.post("/api/orders", headers=cust, json={
        "items": [{"product_id": p1["id"], "qty": 3}, {"product_id": p2["id"], "qty": 2}],
        "address_id": addr["id"], "expected_date": "2026-12-01", "pay_method": "wechat"}))
    assert order["status"] == "pending_pay" and order["total_amount"] == cart["total"]
    assert ok(client.get("/api/cart", headers=cust))["count"] == 0

    # 调价不影响已下订单
    ok(client.put(f"/api/admin/customers/{me['id']}", headers=admin, json={"special_prices": {}}))
    assert ok(client.get(f"/api/orders/{order['id']}", headers=cust))["total_amount"] == cart["total"]

    # 模拟支付
    assert ok(client.post(f"/api/orders/{order['id']}/pay", headers=cust, json={}))["mock"]
    order = ok(client.post(f"/api/orders/{order['id']}/mock-paid", headers=cust))
    assert order["status"] == "pending_produce" and order["pay_status"] == "paid"

    # 第二单：对公转账 → 财务核销
    order2 = ok(client.post("/api/orders", headers=cust, json={
        "items": [{"product_id": p2["id"], "qty": 1}], "address_id": addr["id"], "pay_method": "transfer"}))
    ok(client.post(f"/api/orders/{order2['id']}/transfer-voucher", headers=cust, json={"voucher": "http://x/v.png"}))
    order2 = ok(client.post(f"/api/admin/orders/{order2['id']}/action", headers=admin,
                            json={"action": "confirm_payment"}))
    assert order2["status"] == "pending_produce"

    # 生产完成 → 建发货单
    for oid in (order["id"], order2["id"]):
        ok(client.post(f"/api/admin/orders/{oid}/action", headers=admin, json={"action": "finish_produce"}))
    ship = ok(client.post("/api/admin/shipments", headers=admin,
                          json={"order_ids": [order["id"], order2["id"]], "mode": "own"}))
    assert client.get(f"/api/admin/shipments/{ship['id']}/qrcode", headers=admin).headers["content-type"] == "image/png"
    page = client.get(f"/api/admin/shipments/{ship['id']}/print", params={"token": admin["Authorization"][7:]})
    assert page.status_code == 200 and "送货单" in page.text

    # 司机扫码接单，其他人不能再接
    scan = ok(client.get(f"/api/driver/scan/{ship['token']}", headers=driver))
    assert not scan["claimed"] and scan["stop_count"] == 2
    bad = client.post(f"/api/driver/scan/{ship['token']}/claim", headers=driver,
                      json={"driver_name": "张师傅", "driver_phone": "123", "plate_no": ""})
    assert bad.status_code == 400
    claimed = ok(client.post(f"/api/driver/scan/{ship['token']}/claim", headers=driver,
                             json={"driver_name": "张师傅", "driver_phone": "13700000002", "plate_no": "皖a12345"}))
    assert claimed["is_mine"] and claimed["plate_no"] == "皖A12345"
    other = client.post(f"/api/driver/scan/{ship['token']}/claim", headers=receiver,
                        json={"driver_name": "李四", "driver_phone": "13700000003"})
    assert other.status_code == 409

    # 发车 + 上报位置
    ok(client.post(f"/api/driver/shipments/{ship['id']}/depart", headers=driver, json={"lat": 31.8, "lng": 117.2}))
    ok(client.post(f"/api/driver/shipments/{ship['id']}/location", headers=driver, json={"lat": 31.81, "lng": 117.21}))
    detail = ok(client.get(f"/api/orders/{order['id']}", headers=cust))
    assert detail["status"] == "shipping" and detail["shipment"]["status"] == "in_transit"
    assert detail["shipment"]["driver_name"] == "张师傅"
    # 30 秒内的再次上报只更新实时位置，不落轨迹点；轨迹末尾接上实时位置
    ok(client.post(f"/api/driver/shipments/{ship['id']}/location", headers=driver, json={"lat": 31.82, "lng": 117.22}))
    path = ok(client.get(f"/api/orders/{order['id']}", headers=cust))["shipment"]["path"]
    assert path == [[31.8, 117.2], [31.81, 117.21], [31.82, 117.22]]
    assert ok(client.get(f"/api/driver/shipments/{ship['id']}", headers=driver))["path"] == path
    assert ok(client.get(f"/api/admin/shipments/{ship['id']}", headers=admin))["path"] == path

    # 签收方式一：纸质签收单拍照上传
    up = ok(client.post("/api/upload?folder=receipt", headers=driver,
                        files={"file": ("r.png", b"\x89PNG fake", "image/png")}))
    assert client.get(up["url"].replace("http://127.0.0.1:8000", "")).status_code == 200
    r = client.post(f"/api/driver/orders/{order2['id']}/sign", headers=driver, json={"sign_type": "paper"})
    assert r.status_code == 400  # 没传照片
    ok(client.post(f"/api/driver/orders/{order2['id']}/sign", headers=driver,
                   json={"sign_type": "paper", "photos": [up["url"]], "signer_name": "王经理"}))

    # 签收方式二：司机出示签收码，收货人用自己手机扫码签字，司机再签字确认
    code = ok(client.get(f"/api/driver/orders/{order['id']}/sign-code", headers=driver))
    assert code["qrcode"].startswith("data:image/png")
    info = ok(client.get(f"/api/sign/{code['token']}", headers=receiver))
    assert info["contact_name"] == "王经理" and "price" not in info["items"][0]
    r = client.post(f"/api/driver/orders/{order['id']}/sign", headers=driver,
                    json={"sign_type": "electronic", "driver_sign": "http://x/d.png"})
    assert r.status_code == 400  # 客户还没签
    ok(client.post(f"/api/sign/{code['token']}", headers=receiver,
                   json={"signature": "http://x/c.png", "signer_name": "食堂刘师傅"}))
    stop = ok(client.post(f"/api/driver/orders/{order['id']}/sign", headers=driver,
                          json={"sign_type": "electronic", "driver_sign": "http://x/d.png"}))
    assert stop["status"] == "completed" and stop["shipment_status"] == "signed"

    final = ok(client.get(f"/api/orders/{order['id']}", headers=cust))
    assert final["status"] == "completed"
    assert final["sign"]["signer_name"] == "食堂刘师傅" and final["sign"]["driver_sign"]
    assert ok(client.get("/api/driver/shipments?active=false", headers=driver))[0]["signed_count"] == 2


def test_cancel_and_permissions():
    # 未绑定手机号不能下单，绑定后可以
    cust = login("customer-b", phone="")
    addr = ok(client.post("/api/addresses", headers=cust, json={"name": "a", "phone": "13900000009", "detail": "x"}))
    r = client.post("/api/orders", headers=cust, json={"items": [{"product_id": 1, "qty": 1}], "address_id": addr["id"]})
    assert r.status_code == 400 and "手机号" in r.json()["detail"]
    assert client.post("/api/auth/phone", headers=cust, json={"phone": "123"}).status_code == 400
    ok(client.post("/api/auth/phone", headers=cust, json={"phone": "13900000009"}))
    o = ok(client.post("/api/orders", headers=cust, json={"items": [{"product_id": 1, "qty": 1}],
                                                          "address_id": addr["id"]}))
    assert client.post("/api/orders", headers=cust, json={"items": [{"product_id": 1, "qty": 1}],
                                                          "address_id": addr["id"], "pay_method": "monthly"}).status_code == 400
    # 起订量
    r = client.post("/api/orders", headers=cust, json={"items": [{"product_id": 12, "qty": 1}], "address_id": addr["id"]})
    assert r.status_code == 400 and "起订" in r.json()["detail"]
    assert ok(client.post(f"/api/orders/{o['id']}/cancel", headers=cust, json={}))["status"] == "cancelled"
    assert client.get("/api/admin/orders", headers=cust).status_code == 403
    other = login("customer-c")
    assert client.get(f"/api/orders/{o['id']}", headers=other).status_code == 404
