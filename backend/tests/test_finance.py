"""财务对账接口测试"""
from datetime import date, datetime

from tests.test_admin import admin_headers
from tests.test_flow import client, login, ok

TODAY = date.today().isoformat()


def _order(headers, pay_method, qty=2):
    addr = ok(client.post("/api/addresses", headers=headers, json={"name": "赵", "phone": "13900000021", "detail": "x"}))
    return ok(client.post("/api/orders", headers=headers, json={
        "items": [{"product_id": 1, "qty": qty}], "address_id": addr["id"], "pay_method": pay_method}))


def _bill(rows):
    """按商户平台交易账单格式拼 CSV：明细值带 ` 前缀，末尾有汇总行。"""
    head = ("交易时间,公众账号ID,商户号,特约商户号,设备号,微信订单号,商户订单号,用户标识,交易类型,交易状态,付款银行,货币种类,"
            "应结订单金额,代金券金额,微信退款单号,商户退款单号,退款金额,充值券退款金额,退款类型,退款状态,商品名称,商户数据包,"
            "手续费,费率,订单金额,申请退款金额,费率备注")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [head]
    for order_no, trade_no, status, yuan in rows:
        refund = status == "REFUND"
        vals = [now, "wx1", "mch", "0", "", trade_no, order_no, "openid", "JSAPI", status, "CMB", "CNY",
                "0.00" if refund else yuan, "0.00", "R1" if refund else "", "", yuan if refund else "0.00", "0.00",
                "ORIGINAL" if refund else "", "SUCCESS" if refund else "", "订单", "", "0.01", "0.60%",
                "0.00" if refund else yuan, yuan if refund else "0.00", ""]
        lines.append(",".join("`" + v for v in vals))
    lines += ["总交易单数,应结订单总金额,退款总金额,充值券退款总金额,手续费总金额,订单总金额,申请退款总金额", "`1,`0,`0,`0,`0,`0,`0"]
    return "\n".join(lines).encode()


def test_finance():
    admin = admin_headers()
    token = admin["Authorization"][7:]

    # 月结客户下两单
    monthly = login("finance-monthly")
    mid = ok(client.get("/api/me", headers=monthly))["id"]
    ok(client.put(f"/api/admin/customers/{mid}", headers=admin, json={"monthly_credit": True, "company": "财务测试食堂"}))
    m1, m2 = _order(monthly, "monthly"), _order(monthly, "monthly", 3)

    # 微信客户：重复点支付只记一笔收款；第二单付款后取消并退款
    wx = login("finance-wechat")
    w1 = _order(wx, "wechat")
    for _ in range(3):
        ok(client.post(f"/api/orders/{w1['id']}/pay", headers=wx, json={}))
    w1 = ok(client.post(f"/api/orders/{w1['id']}/mock-paid", headers=wx))
    assert [p["status"] for p in w1["payments"]] == ["success"]
    w2 = _order(wx, "wechat", 4)
    ok(client.post(f"/api/orders/{w2['id']}/pay", headers=wx, json={}))
    ok(client.post(f"/api/orders/{w2['id']}/mock-paid", headers=wx))
    ok(client.post(f"/api/orders/{w2['id']}/cancel", headers=wx, json={"reason": "不要了"}))
    ok(client.post(f"/api/admin/orders/{w2['id']}/action", headers=admin, json={"action": "refunded"}))

    # 收款流水：退款记负数
    flow = ok(client.get("/api/admin/finance/payments", headers=admin, params={"keyword": w2["order_no"]}))
    assert flow["total"] == 2 and flow["income"] == w2["total_amount"] and flow["net"] == 0
    assert {p["kind"]: p["amount"] for p in flow["items"]} == {"income": w2["total_amount"], "refund": -w2["total_amount"]}
    csv_resp = client.get("/api/admin/finance/payments-export", params={"token": token, "keyword": w1["order_no"]})
    assert csv_resp.status_code == 200 and w1["order_no"] in csv_resp.text

    # 应收账款
    rec = ok(client.get("/api/admin/finance/receivables", headers=admin, params={"keyword": "财务测试食堂"}))
    row = rec["items"][0]
    assert row["order_count"] == 2 and row["amount"] == m1["total_amount"] + m2["total_amount"] == row["d30"]
    assert len(ok(client.get(f"/api/admin/finance/receivables/{mid}/orders", headers=admin))) == 2

    # 对账单
    st = ok(client.get("/api/admin/finance/statement", headers=admin,
                       params={"customer_id": mid, "date_from": TODAY, "date_to": TODAY}))
    assert st["order_count"] == 2 and st["paid"] == 0 and st["unpaid"] == st["amount"] == st["closing"]

    # 月结收款：核销第一单
    r = ok(client.post("/api/admin/finance/settle", headers=admin,
                       json={"order_ids": [m1["id"]], "method": "transfer", "trade_no": "BANK001"}))
    assert r == {"count": 1, "amount": m1["total_amount"]}
    assert client.post("/api/admin/finance/settle", headers=admin, json={"order_ids": [m1["id"]]}).status_code == 400
    assert client.post("/api/admin/finance/settle", headers=admin, json={"order_ids": [w1["id"]]}).status_code == 400
    st = ok(client.get("/api/admin/finance/statement", headers=admin,
                       params={"customer_id": mid, "date_from": TODAY, "date_to": TODAY}))
    assert st["paid"] == m1["total_amount"] and st["unpaid"] == m2["total_amount"]
    rec = ok(client.get("/api/admin/finance/receivables", headers=admin, params={"keyword": "财务测试食堂"}))
    assert rec["items"][0]["amount"] == m2["total_amount"]
    printed = client.get("/api/admin/finance/statement-print",
                         params={"token": token, "customer_id": mid, "date_from": TODAY, "date_to": TODAY})
    assert printed.status_code == 200 and m2["order_no"] in printed.text
    exported = client.get("/api/admin/finance/statement-export",
                          params={"token": token, "customer_id": mid, "date_from": TODAY, "date_to": TODAY})
    assert exported.status_code == 200 and m1["order_no"] in exported.text
    assert client.get("/api/admin/finance/statement-print", params={"token": "x", "customer_id": mid}).status_code == 401

    # 销售报表：取消的订单不计入
    by_customer = ok(client.get("/api/admin/finance/sales", headers=admin,
                                params={"group": "customer", "date_from": TODAY, "date_to": TODAY}))
    cust = {r["customer_id"]: r for r in by_customer["items"]}
    assert cust[mid]["amount"] == m1["total_amount"] + m2["total_amount"] and cust[mid]["unpaid"] == m2["total_amount"]
    wid = ok(client.get("/api/me", headers=wx))["id"]
    assert cust[wid]["order_count"] == 1 and cust[wid]["unpaid"] == 0
    by_product = ok(client.get("/api/admin/finance/sales", headers=admin,
                               params={"group": "product", "date_from": TODAY, "date_to": TODAY}))
    assert "paid" not in by_product["items"][0] and by_product["totals"]["paid"] >= w1["total_amount"]
    by_day = ok(client.get("/api/admin/finance/sales", headers=admin, params={"group": "day"}))
    assert by_day["items"][-1]["date"] == TODAY
    assert client.get("/api/admin/finance/sales-export", params={"token": token, "group": "product"}).status_code == 200

    # 微信账单核对
    yuan = lambda cent: f"{cent / 100:.2f}"  # noqa: E731
    bill = _bill([
        (w1["order_no"], "MOCK" + w1["order_no"], "SUCCESS", yuan(w1["total_amount"])),
        (w2["order_no"], "MOCK" + w2["order_no"], "SUCCESS", yuan(w2["total_amount"] + 1)),
        (w2["order_no"], "MOCK" + w2["order_no"], "REFUND", yuan(w2["total_amount"])),
        ("MX-NOT-EXIST", "4200000000", "SUCCESS", "8.00"),
    ])
    res = ok(client.post("/api/admin/finance/wechat-bill", headers=admin,
                         files={"file": ("bill.csv", bill, "text/csv")}))
    result = {(i["order_no"], i["kind"]): i["result"] for i in res["items"]}
    assert result[(w1["order_no"], "pay")] == "match"
    assert result[(w2["order_no"], "pay")] == "amount"
    assert result[(w2["order_no"], "refund")] == "match"
    assert result[("MX-NOT-EXIST", "pay")] == "bill_only"
    assert res["bill"]["count"] == 4 and res["diff"] >= 2
    bad = client.post("/api/admin/finance/wechat-bill", headers=admin, files={"file": ("x.csv", b"hello", "text/csv")})
    assert bad.status_code == 400

    ov = ok(client.get("/api/admin/finance/overview", headers=admin, params={"date_from": TODAY, "date_to": TODAY}))
    assert ov["refund"] <= -w2["total_amount"] and ov["by_method"]["transfer"] >= m1["total_amount"]
    assert ov["receivable_amount"] >= m2["total_amount"]
