"""后台管理接口测试"""
from tests.test_flow import client, login, ok


def admin_headers(phone="13800000000", pwd="admin123"):
    token = ok(client.post("/api/admin/login", json={"phone": phone, "password": pwd}))["token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_console():
    admin = admin_headers()
    cust = login("admin-test-customer")
    addr = ok(client.post("/api/addresses", headers=cust, json={"name": "李", "phone": "13900000011", "detail": "x"}))
    o = ok(client.post("/api/orders", headers=cust, json={
        "items": [{"product_id": 1, "qty": 4}, {"product_id": 3, "qty": 2}], "address_id": addr["id"],
        "expected_date": "2026-12-05", "pay_method": "transfer"}))
    ok(client.post(f"/api/orders/{o['id']}/transfer-voucher", headers=cust, json={"voucher": "http://x/v.png"}))

    dash = ok(client.get("/api/admin/dashboard", headers=admin))
    assert dash["reviewing_payments"] >= 1 and len(dash["trend"]) == 7 and dash["today_orders"] >= 1

    page = ok(client.get("/api/admin/orders", headers=admin, params={"pay_status": "reviewing", "size": 5}))
    assert page["total"] >= 1 and any(i["id"] == o["id"] for i in page["items"])
    ok(client.post(f"/api/admin/orders/{o['id']}/action", headers=admin, json={"action": "confirm_payment"}))

    summary = ok(client.get("/api/admin/production/summary", headers=admin, params={"expected_date": "2026-12-05"}))
    assert {r["product_id"]: r["qty"] for r in summary}[1] >= 4

    r = ok(client.post("/api/admin/orders/batch-action", headers=admin,
                       json={"order_ids": [o["id"]], "action": "finish_produce"}))
    assert r["done"] == 1
    assert ok(client.get(f"/api/admin/orders/{o['id']}", headers=admin))["status"] == "pending_ship"

    csv_resp = client.get("/api/admin/orders-export", params={"token": admin["Authorization"][7:]})
    assert csv_resp.status_code == 200 and o["order_no"] in csv_resp.text

    ship = ok(client.post("/api/admin/shipments", headers=admin, json={"order_ids": [o["id"]]}))
    lst = ok(client.get("/api/admin/shipments", headers=admin, params={"keyword": ship["shipment_no"]}))
    assert lst["total"] == 1 and lst["items"][0]["stop_count"] == 1

    # 分类、等级
    c = ok(client.post("/api/admin/categories", headers=admin, json={"name": "临时分类"}))
    ok(client.put(f"/api/admin/categories/{c['id']}", headers=admin, json={"name": "节日礼盒", "sort": 9}))
    assert client.delete("/api/admin/categories/1", headers=admin).status_code == 400
    ok(client.delete(f"/api/admin/categories/{c['id']}", headers=admin))
    lv = ok(client.post("/api/admin/levels", headers=admin, json={"name": "VIP", "sort": 9}))
    ok(client.put(f"/api/admin/levels/{lv['id']}", headers=admin, json={"name": "VIP", "sort": 9, "min_order_amount": 5000}))

    # 客户
    me = ok(client.get("/api/me", headers=cust))
    ok(client.put(f"/api/admin/customers/{me['id']}", headers=admin, json={"level_id": lv["id"], "special_prices": {"2": 999}}))
    detail = ok(client.get(f"/api/admin/customers/{me['id']}", headers=admin))
    assert detail["special_prices"] == {"2": 999} and detail["order_count"] == 1
    assert client.delete(f"/api/admin/levels/{lv['id']}", headers=admin).status_code == 400

    # 员工：普通员工不能管理员工，停用后不能登录
    s = ok(client.post("/api/admin/staff", headers=admin, json={"phone": "13800000001", "nickname": "仓管小张", "password": "123456"}))
    staff = admin_headers("13800000001", "123456")
    assert client.get("/api/admin/staff", headers=staff).status_code == 403
    assert client.get("/api/admin/orders", headers=staff).status_code == 200
    ok(client.put(f"/api/admin/staff/{s['id']}", headers=admin,
                  json={"phone": "13800000001", "nickname": "仓管小张", "role": "staff", "is_active": False}))
    assert client.post("/api/admin/login", json={"phone": "13800000001", "password": "123456"}).status_code == 403
