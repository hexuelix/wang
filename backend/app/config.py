from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    APP_NAME: str = "馒小皖"
    COMPANY_NAME: str = "安徽馒小皖食品科技有限公司"
    SERVICE_PHONE: str = "4001687576"
    SERVICE_TEL: str = "(0556) 588 2199"
    # 开发模式：允许模拟登录 / 模拟支付，生产环境务必设为 false
    DEBUG: bool = True

    # 生产：mysql+pymysql://user:pwd@127.0.0.1:3306/xiaowang?charset=utf8mb4
    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'data' / 'xiaowang.db'}"
    REDIS_URL: str = ""

    SECRET_KEY: str = "please-change-this-secret-key-in-production"
    TOKEN_EXPIRE_HOURS: int = 24 * 30

    # 对外访问地址，用于拼接上传文件的 URL（小程序要求 HTTPS 域名）
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"
    UPLOAD_DIR: str = str(BASE_DIR / "data" / "uploads")
    UPLOAD_MAX_MB: int = 10

    # 微信小程序
    WX_APPID: str = ""
    WX_SECRET: str = ""
    # 小程序码打开的版本：release / trial / develop
    WX_ENV_VERSION: str = "release"

    # 微信支付 v3（JSAPI）
    WXPAY_MCHID: str = ""
    WXPAY_API_V3_KEY: str = ""
    WXPAY_CERT_SERIAL_NO: str = ""
    WXPAY_PRIVATE_KEY_PATH: str = ""
    WXPAY_NOTIFY_URL: str = ""

    # 小程序页面路径（生成小程序码用）
    DRIVER_ENTRY_PAGE: str = "pages/driver/entry"
    SIGN_PAGE: str = "pages/sign/index"
    STOCK_PAGE: str = "pages/warehouse/item"

    @property
    def wx_enabled(self) -> bool:
        return bool(self.WX_APPID and self.WX_SECRET)

    @property
    def wxpay_enabled(self) -> bool:
        return bool(self.WXPAY_MCHID and self.WXPAY_API_V3_KEY and self.WXPAY_PRIVATE_KEY_PATH)


settings = Settings()
