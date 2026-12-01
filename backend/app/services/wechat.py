"""微信小程序服务端接口：登录、手机号、小程序码。未配置 AppID 时由调用方走开发模式。"""
import time

import httpx
from fastapi import HTTPException

from ..config import settings

_token_cache = {"value": "", "expires": 0.0}


def _check(data: dict) -> dict:
    if data.get("errcode"):
        raise HTTPException(502, f"微信接口错误：{data.get('errcode')} {data.get('errmsg')}")
    return data


def code2session(code: str) -> dict:
    r = httpx.get(
        "https://api.weixin.qq.com/sns/jscode2session",
        params={
            "appid": settings.WX_APPID,
            "secret": settings.WX_SECRET,
            "js_code": code,
            "grant_type": "authorization_code",
        },
        timeout=10,
    )
    return _check(r.json())


def access_token() -> str:
    if _token_cache["value"] and _token_cache["expires"] > time.time() + 60:
        return _token_cache["value"]
    r = httpx.post(
        "https://api.weixin.qq.com/cgi-bin/stable_token",
        json={"grant_type": "client_credential", "appid": settings.WX_APPID, "secret": settings.WX_SECRET},
        timeout=10,
    )
    data = _check(r.json())
    _token_cache.update(value=data["access_token"], expires=time.time() + data["expires_in"])
    return data["access_token"]


def phone_number(code: str) -> str:
    r = httpx.post(
        "https://api.weixin.qq.com/wxa/business/getuserphonenumber",
        params={"access_token": access_token()},
        json={"code": code},
        timeout=10,
    )
    return _check(r.json())["phone_info"]["purePhoneNumber"]


def unlimited_qrcode(scene: str, page: str) -> bytes:
    """生成不限数量的小程序码，scene 最长 32 个字符。"""
    r = httpx.post(
        "https://api.weixin.qq.com/wxa/getwxacodeunlimit",
        params={"access_token": access_token()},
        json={
            "scene": scene,
            "page": page,
            "check_path": settings.WX_ENV_VERSION == "release",
            "env_version": settings.WX_ENV_VERSION,
            "width": 430,
        },
        timeout=15,
    )
    if r.headers.get("content-type", "").startswith("application/json"):
        _check(r.json())
    return r.content
