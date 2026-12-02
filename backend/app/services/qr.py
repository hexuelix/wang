"""二维码生成。

配置了小程序 AppID 时生成真正的小程序码（微信扫一扫直接打开对应页面）；
未配置时生成普通二维码，内容形如 MXW:SHIP:<token>（库存物品为 MXW:STOCK:<token>），可在小程序内「扫一扫」识别，方便开发联调。
"""
import base64
import io

import qrcode

from ..config import settings
from . import wechat

PREFIX = {"ship": settings.DRIVER_ENTRY_PAGE, "sign": settings.SIGN_PAGE, "stock": settings.STOCK_PAGE}


def make_png(kind: str, token: str) -> bytes:
    if settings.wx_enabled:
        return wechat.unlimited_qrcode(f"t={token}", PREFIX[kind])
    img = qrcode.make(f"MXW:{kind.upper()}:{token}", box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_data_uri(kind: str, token: str) -> str:
    return "data:image/png;base64," + base64.b64encode(make_png(kind, token)).decode()
