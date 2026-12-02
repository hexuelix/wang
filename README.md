# 馒小皖 · 订货小程序

订单 → 生产 → 物流 → 签收 一体化系统（一期）。需求文档见 `馒小皖.pdf`。

```
xiaowang/
├── miniapp/    微信小程序（uni-app · Vue3 · Vite · Pinia），iOS 风格界面
├── admin/      后台管理网页（Vue3 · Element Plus · Vite）
├── backend/    后端 API（Python · FastAPI · SQLAlchemy），默认 SQLite，生产用 MySQL
```

## 快速开始

### 1. 启动后端

```bash
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt   # 首次
cp .env.example .env                                                     # 按需修改
.venv/bin/python seed.py                                                 # 初始化等级、商品、管理员
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- 接口文档：http://127.0.0.1:8000/docs
- 后台管理员：`13800000000 / admin123`（登录后台后在右上角「修改密码」）
- 测试：`.venv/bin/python -m pytest -q`

### 2. 运行小程序

```bash
cd miniapp
npm install                # Node 18+
npm run dev:mp-weixin      # 监听编译
```

用 **微信开发者工具** 导入 `miniapp/dist/dev/mp-weixin`（正式包：`npm run build:mp-weixin` → `dist/build/mp-weixin`）。
开发阶段在开发者工具里勾选「不校验合法域名」。真机预览时，把 `miniapp/src/config.js` 里的 `BASE_URL` 改成电脑的局域网 IP。

### 3. 运行后台管理网页

```bash
cd admin
npm install        # Node 18+
npm run dev        # http://localhost:5180 ，/api 自动代理到 127.0.0.1:8000
npm run build      # 产物在 admin/dist
```

生产部署：把 `admin/dist` 放到 Nginx，并把 `/api`、`/uploads` 反向代理到后端。

发货单地图：复制 `admin/.env.example` 为 `admin/.env.local`，填入腾讯位置服务 key（`VITE_TMAP_KEY`）后重新构建；不填则只显示「在地图中查看」外链。

| 页面 | 功能 |
| --- | --- |
| 首页看板 | 今日订单 / 销售额、订单流转、近 7 天销售额、待办事项、最新订单 |
| 订单管理 | 按状态 / 支付状态 / 日期 / 关键词筛选，详情抽屉（核销或驳回转账凭证、开始 / 完成生产、标记已退款、查看物流和签收凭证），批量生产，导出 Excel |
| 生产汇总 | 按产品汇总待生产数量（可按送达日期），批量更新生产状态，打印车间生产单（不含价格） |
| 发货管理 | 选订单生成发货单、打印带小程序码的送货单、下载小程序码、查看司机 / 位置 / 轨迹 / 各点签收情况、重置司机 |
| 商品管理 | 分类管理、商品图片、标准价和各等级价、起订量、库存状态、上下架 |
| 客户管理 | 会员等级、月结、专属价、停用账号、订单统计 |
| 会员等级 | 等级增删改、起订金额 |
| 员工账号 | 仅管理员可见：新增员工、重置密码、停用、设置管理员 |

## 开发模式

后端 `.env` 里 `DEBUG=true` 且未配置 `WX_APPID` 时：

- **登录**：用本机随机 ID 模拟 openid，无需 AppID
- **支付**：弹窗「模拟支付成功」
- **二维码**：生成普通二维码（内容 `MXW:SHIP:<令牌>`），在小程序「我的 → 扫一扫」中识别
- **单人联调运输流程**：「我的 → 开发调试 → 把我已付款的订单生成发货单」，然后以司机身份接单、发车、签收

## 物流运输与签收流程

1. **发货**：后台「发货管理 → 新建发货单」，选择订单（可多个，按区域合并）
2. **打印送货单**：生成后直接打印，每个订单一页，带**小程序码**和签字栏
3. **司机扫码接单**：司机用微信扫送货单上的小程序码 → 进入「发货单」页 → 填写姓名、手机、车牌 → 接单（同一发货单只能被一个司机接单，接错可由后台重置）
4. **装车出发**：运输任务页点击「装车完成，出发」，订单变为「配送中」；此后持续上报位置（每 15 秒，轨迹每 30 秒落一个点）：
   - 司机授权「使用小程序期间和离开后」时，切到导航、锁屏也会继续上报；只授权前台时，需保持小程序在前台
   - 运输任务页地图显示配送点、已走轨迹和自己的位置；客户在订单详情里看到地图上的司机实时位置、轨迹和收货地址；后台发货单详情同样有地图，30 秒自动刷新
   - 全部签收后自动停止上报
   - 上线前需在小程序后台「开发管理 → 接口设置」申请开通 `wx.getLocation`、`wx.startLocationUpdate`、`wx.startLocationUpdateBackground`、`wx.onLocationChange`
5. **签收**，每个配送点二选一：
   - **纸质签收单（前期）**：客户在纸质送货单上签字 → 司机拍照上传（最多 9 张）
   - **电子签名（后期）**：
     - 收货人**在司机手机上**手写签名，或
     - 司机出示签收码，收货人**用自己的微信扫码**，在自己手机上签字（订单本人也可在订单详情里直接签）
     - 最后由**司机签字确认** → 订单完成
6. 全部配送点签收后，发货单自动变为「已签收」。签收照片 / 签名、签收人、时间和位置都会留存，在订单详情中可查看

## 已实现（一期）

| 模块 | 内容 |
| --- | --- |
| 客户端 | 微信登录、手机号绑定、分类浏览 / 搜索、购物车、会员价、起订量、确认订单（送达日期和时段、备注）、微信支付 / 对公转账上传凭证 / 月结、订单列表与详情、修改地址或备注、取消订单、再来一单、收货地址（地图选点） |
| 价格体系 | 客户专属价 > 会员等级价 > 标准价；下单时锁定价格，之后调价不影响已下订单 |
| 物流 | 发货单、小程序码、打印送货单、司机接单、发车、位置上报、轨迹、纸质 / 电子签收 |
| 后台管理 | 见上方「运行后台管理网页」的页面列表 |
| 微信支付 | v3 JSAPI 下单 + 回调解密（需商户号联调） |

## 上线前需要准备

1. 企业主体的小程序 AppID / AppSecret → `backend/.env` 的 `WX_APPID`、`WX_SECRET`，以及 `miniapp/src/manifest.json` 里的 `mp-weixin.appid`
2. 微信支付商户号、APIv3 密钥、商户证书 → `WXPAY_*`
3. 已备案的 HTTPS 域名 → `PUBLIC_BASE_URL`、小程序 `BASE_URL`，并在小程序后台配置 request / uploadFile / downloadFile 合法域名
4. MySQL → `DATABASE_URL=mysql+pymysql://...`；设置 `DEBUG=false` 和随机的 `SECRET_KEY`
5. 在小程序后台申请「位置信息」接口权限（`getLocation` / `chooseLocation`），并完善用户隐私保护指引
6. 收款账户信息 → `miniapp/src/config.js`；公司名称、服务热线在 `miniapp/src/config.js` 和 `backend/app/config.py` 各有一份，改动时两处同步

## 后续计划

- 后台代客下单
- 车间大屏看板、仓储扫码出入库、原料预警（二期）
- 运满满接口对接、财务对账报表（三期）
- 云打印机对接、微信订阅消息通知
- 司机后台持续定位（需申请 `startLocationUpdateBackground` 权限）
