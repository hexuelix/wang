"""微信支付 v3 JSAPI（小程序支付）。需要企业主体商户号，参数见 .env.example。"""
import base64
import json
import secrets
import time
from functools import lru_cache

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException

from ..config import settings

API = "https://api.mch.weixin.qq.com"


@lru_cache
def _private_key():
    with open(settings.WXPAY_PRIVATE_KEY_PATH, "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def _sign(message: str) -> str:
    sig = _private_key().sign(message.encode(), padding.PKCS1v15(), hashes.SHA256())
    return base64.b64encode(sig).decode()


def _auth_header(method: str, path: str, body: str) -> str:
    ts, nonce = str(int(time.time())), secrets.token_hex(16)
    sig = _sign(f"{method}\n{path}\n{ts}\n{nonce}\n{body}\n")
    return (
        f'WECHATPAY2-SHA256-RSA2048 mchid="{settings.WXPAY_MCHID}",nonce_str="{nonce}",'
        f'timestamp="{ts}",serial_no="{settings.WXPAY_CERT_SERIAL_NO}",signature="{sig}"'
    )


def jsapi_prepay(order_no: str, amount: int, openid: str, description: str) -> str:
    path = "/v3/pay/transactions/jsapi"
    body = json.dumps(
        {
            "appid": settings.WX_APPID,
            "mchid": settings.WXPAY_MCHID,
            "description": description[:127],
            "out_trade_no": order_no,
            "notify_url": settings.WXPAY_NOTIFY_URL,
            "amount": {"total": amount, "currency": "CNY"},
            "payer": {"openid": openid},
        },
        ensure_ascii=False,
    )
    r = httpx.post(
        API + path,
        content=body.encode(),
        headers={
            "Authorization": _auth_header("POST", path, body),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        timeout=10,
    )
    data = r.json()
    if r.status_code >= 300:
        raise HTTPException(502, f"微信支付下单失败：{data.get('message')}")
    return data["prepay_id"]


def mini_program_pay_params(prepay_id: str) -> dict:
    """返回给 uni.requestPayment 的参数。"""
    ts, nonce = str(int(time.time())), secrets.token_hex(16)
    package = f"prepay_id={prepay_id}"
    pay_sign = _sign(f"{settings.WX_APPID}\n{ts}\n{nonce}\n{package}\n")
    return {"timeStamp": ts, "nonceStr": nonce, "package": package, "signType": "RSA", "paySign": pay_sign}


def _signed_get(url: str) -> httpx.Response:
    path = url.removeprefix(API)
    return httpx.get(url, headers={"Authorization": _auth_header("GET", path, ""), "Accept": "application/json"},
                     timeout=30)


def download_trade_bill(bill_date: str) -> str:
    """下载某天的交易账单（CSV 文本），微信次日 10 点后生成前一天的账单。"""
    r = _signed_get(f"{API}/v3/bill/tradebill?bill_date={bill_date}&bill_type=ALL")
    data = r.json()
    if r.status_code >= 300:
        raise HTTPException(502, f"获取微信账单失败：{data.get('message')}")
    f = _signed_get(data["download_url"])
    if f.status_code >= 300:
        raise HTTPException(502, "下载微信账单失败")
    return f.content.decode("utf-8-sig")


def decrypt_notify(payload: dict) -> dict:
    """解密支付回调资源。AES-256-GCM 使用 APIv3 密钥，解密成功即说明报文来自微信支付且未被篡改。"""
    res = payload["resource"]
    aes = AESGCM(settings.WXPAY_API_V3_KEY.encode())
    plain = aes.decrypt(
        res["nonce"].encode(), base64.b64decode(res["ciphertext"]), (res.get("associated_data") or "").encode()
    )
    return json.loads(plain)
