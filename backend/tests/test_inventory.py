"""仓储：仓管员权限、扫码出入库、盘点、预警、发车自动扣成品库存"""
from tests.test_admin import admin_headers
from tests.test_flow import client, login, ok


def test_inventory_flow():
    admin = admin_headers()
    ok(client.post("/api/admin/staff", headers=admin, json={
        "phone": "13800000009", "nickname": "仓管老周", "role": "warehouse", "password": "123456"}))
    wh = admin_headers("13800000009", "123456")
    assert ok(client.get("/api/me", headers=wh))["role"] == "warehouse"

    # 仓管员只能用库存功能，客户不能用库存功能
    assert client.get("/api/admin/orders", headers=wh).status_code == 403
    assert client.get("/api/admin/staff", headers=wh).status_code == 403
    assert client.get("/api/stock/items", headers=login("stock-customer")).status_code == 403

    # 新增原料，扫码入库 / 出库 / 盘点
    flour = ok(client.post("/api/stock/items", headers=wh, json={"name": "高筋面粉", "spec": "25kg/袋", "unit": "公斤",
                                                                   "safety_qty": 100}))
    assert flour["kind"] == "material" and flour["warn"] == "empty"
    scan = ok(client.get(f"/api/stock/scan/{flour['token']}", headers=wh))
    assert scan["id"] == flour["id"] and scan["logs"] == []
    assert client.get("/api/stock/scan/bad-token", headers=wh).status_code == 404

    r = ok(client.post(f"/api/stock/items/{flour['id']}/move", headers=wh, json={"type": "in", "qty": 250.5}))
    assert r["qty"] == 250.5 and r["warn"] == "normal" and r["log"]["operator"] == "仓管老周"
    over = client.post(f"/api/stock/items/{flour['id']}/move", headers=wh, json={"type": "out", "qty": 300})
    assert over.status_code == 400 and "库存不足" in over.json()["detail"]
    assert client.post(f"/api/stock/items/{flour['id']}/move", headers=wh, json={"type": "in", "qty": 0}).status_code == 400
    r = ok(client.post(f"/api/stock/items/{flour['id']}/move", headers=wh,
                       json={"type": "out", "qty": 160.2, "remark": "早班领料"}))
    assert r["qty"] == 90.3 and r["warn"] == "low"
    r = ok(client.post(f"/api/stock/items/{flour['id']}/move", headers=wh, json={"type": "check", "qty": 88}))
    assert r["qty"] == 88 and r["log"]["qty"] == -2.3 and r["log"]["type_text"] == "盘点"

    warn = ok(client.get("/api/stock/items", headers=wh, params={"warn": True}))
    assert any(i["id"] == flour["id"] for i in warn)
    assert ok(client.get("/api/stock/summary", headers=wh))["warn_material"] >= 1

    # 成品库存随商品自动生成，名称不能在这里改
    products = {i["product_id"]: i for i in ok(client.get("/api/stock/items", headers=wh, params={"kind": "product"}))}
    bun = products[5]
    ok(client.put(f"/api/stock/items/{bun['id']}", headers=wh, json={"name": "改名", "unit": "个", "safety_qty": 5}))
    bun = ok(client.post(f"/api/stock/items/{bun['id']}/move", headers=wh, json={"type": "in", "qty": 10}))
    assert bun["name"] == "香菇青菜包" and bun["safety_qty"] == 5 and bun["qty"] == 10

    # 下单 → 发货单 → 司机发车，自动扣成品库存；库存不够照样发车，记成负数
    cust, driver = login("stock-cust"), login("stock-driver")
    addr = ok(client.post("/api/addresses", headers=cust, json={"name": "赵", "phone": "13900000021", "detail": "x"}))
    oids = []
    for qty in (4, 9):
        o = ok(client.post("/api/orders", headers=cust, json={"items": [{"product_id": 5, "qty": qty}],
                                                              "address_id": addr["id"], "pay_method": "wechat"}))
        ok(client.post(f"/api/orders/{o['id']}/mock-paid", headers=cust))
        oids.append(o["id"])
    s1 = ok(client.post("/api/admin/shipments", headers=admin, json={"order_ids": [oids[0]]}))
    s2 = ok(client.post("/api/admin/shipments", headers=admin, json={"order_ids": [oids[1]]}))
    for s in (s1, s2):
        ok(client.post(f"/api/driver/scan/{s['token']}/claim", headers=driver,
                       json={"driver_name": "孙师傅", "driver_phone": "13700000021"}))
        ok(client.post(f"/api/driver/shipments/{s['id']}/depart", headers=driver, json={}))
    bun = ok(client.get(f"/api/stock/items/{bun['id']}", headers=wh))
    assert bun["qty"] == -3 and bun["warn"] == "negative"
    assert [lg["type"] for lg in bun["logs"][:2]] == ["ship", "ship"] and s2["shipment_no"] in bun["logs"][0]["remark"]

    page = ok(client.get("/api/stock/logs", headers=wh, params={"type": "ship", "kind": "product"}))
    assert page["total"] >= 2
    assert ok(client.get("/api/stock/logs", headers=wh, params={"item_id": flour["id"]}))["total"] == 3

    # 标签打印
    assert client.get(f"/api/stock/items/{flour['id']}/qrcode", headers=wh).headers["content-type"] == "image/png"
    labels = client.get("/api/stock/labels", params={"ids": f"{flour['id']},{bun['id']}", "token": wh["Authorization"][7:]})
    assert labels.status_code == 200 and "高筋面粉" in labels.text and "香菇青菜包" in labels.text
