"""车间大屏接口测试"""
from tests.test_admin import admin_headers
from tests.test_flow import client, login, ok


def test_screen():
    admin = admin_headers()
    cust = login("screen-test-customer")
    addr = ok(client.post("/api/addresses", headers=cust, json={"name": "王", "phone": "13900000021", "detail": "x"}))
    o = ok(client.post("/api/orders", headers=cust, json={
        "items": [{"product_id": 1, "qty": 6}], "address_id": addr["id"], "pay_method": "transfer"}))
    ok(client.post(f"/api/orders/{o['id']}/transfer-voucher", headers=cust, json={"voucher": "http://x/v.png"}))
    ok(client.post(f"/api/admin/orders/{o['id']}/action", headers=admin, json={"action": "confirm_payment"}))

    cfg = ok(client.get("/api/admin/screen", headers=admin))
    assert cfg["mode"] == "real" and cfg["key"] and len(cfg["custom"]["trend"]) == 7

    # 没有 key / key 错误不能看
    assert client.get("/api/screen/data").status_code == 401
    assert client.get("/api/screen/data", params={"key": "wrong"}).status_code == 401

    real = ok(client.get("/api/screen/data", params={"key": cfg["key"]}))
    assert "mode" not in real and real["stats"]["produce_qty"] >= 6 and real["stats"]["today_orders"] >= 1
    assert any(t["pending_qty"] >= 6 for t in real["tasks"])

    # 切换到自定义数据
    custom = {"stats": {"today_orders": 128, "produce_qty": 5000},
              "tasks": [{"name": "老面馒头", "unit": "袋", "pending_qty": 300, "producing_qty": 200, "order_count": 12}],
              "trend": [{"date": "2000-01-01", "orders": 10, "qty": 100}, {"date": "2000-01-02", "orders": 12, "qty": 120}]}
    ok(client.put("/api/admin/screen", headers=admin,
                  json={"mode": "custom", "title": "一号车间", "refresh": 20, "custom": custom}))
    d = ok(client.get("/api/screen/data", params={"key": cfg["key"]}))
    assert d["title"] == "一号车间" and d["refresh"] == 20 and d["stats"]["today_orders"] == 128
    assert d["tasks"][0]["name"] == "老面馒头" and d["trend"][0]["date"] != "2000-01-01"

    # 管理员预览可以指定看哪套数据，普通员工不能预览
    token = admin["Authorization"][7:]
    pv = ok(client.get("/api/screen/data", params={"token": token, "preview": "real"}))
    assert pv["stats"]["today_orders"] != 128
    assert ok(client.get("/api/admin/screen/real", headers=admin))["stats"] == pv["stats"]

    # 重置密钥后旧链接失效
    new_key = ok(client.post("/api/admin/screen/reset-key", headers=admin))["key"]
    assert client.get("/api/screen/data", params={"key": cfg["key"]}).status_code == 401
    assert ok(client.get("/api/screen/data", params={"key": new_key}))["stats"]["today_orders"] == 128

    # 员工无权修改大屏设置
    ok(client.post("/api/admin/staff", headers=admin, json={"phone": "13800000031", "nickname": "员工", "password": "123456"}))
    staff = admin_headers("13800000031", "123456")
    assert client.get("/api/admin/screen", headers=staff).status_code == 403
    staff_token = staff["Authorization"][7:]
    assert client.get("/api/screen/data", params={"token": staff_token}).status_code == 401

    # 数据格式不对会被拒绝
    bad = client.put("/api/admin/screen", headers=admin,
                     json={"mode": "fake", "title": "x", "refresh": 30, "custom": {}})
    assert bad.status_code == 422
