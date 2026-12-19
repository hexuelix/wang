#!/usr/bin/env bash
# 馒小皖 一键部署脚本（Ubuntu / Debian / CentOS 等 systemd + Nginx 的 Linux 服务器）
#
# 在服务器上克隆仓库后，于仓库根目录执行：
#   ./deploy.sh --domain api.example.com --https --email you@example.com   # 首次部署
#   ./deploy.sh                                                             # 之后更新代码再部署
#
# 完成的事情：
#   1. git pull 拉取最新代码
#   2. 后端：创建 venv、安装依赖、首次生成生产 .env、备份 SQLite、初始化数据、注册 systemd 服务并重启
#   3. 后台网页：npm ci && npm run build，发布到 Nginx 静态目录
#   4. Nginx：托管后台网页，并把 /api、/uploads 反向代理到后端；可选 Let's Encrypt 证书
#   5. 健康检查
#
# 小程序需要用微信开发者工具上传，脚本不处理，见结尾提示。

set -euo pipefail

# ---------- 默认参数（可用环境变量或命令行覆盖） ----------
APP=xiaowang
DOMAIN="${DOMAIN:-}"                 # 域名；不填则 Nginx 监听所有主机名，只能用 HTTP
EMAIL="${EMAIL:-}"                   # Let's Encrypt 通知邮箱
ENABLE_HTTPS="${ENABLE_HTTPS:-0}"
PORT="${PORT:-8000}"                 # 后端只监听 127.0.0.1
WORKERS="${WORKERS:-}"               # 不填：SQLite 用 1，MySQL 用 2
WEB_ROOT="${WEB_ROOT:-/var/www/$APP-admin}"
DO_PULL=1
DO_NGINX=1

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  cat <<EOF
参数：
  --domain <域名>     对外域名（小程序上线必须是已备案的 HTTPS 域名）
  --https             申请 / 续用 Let's Encrypt 证书（需要 --domain，且域名已解析到本机）
  --email <邮箱>      证书通知邮箱
  --port <端口>       后端监听端口，默认 8000
  --workers <数量>    uvicorn 进程数
  --no-pull           不执行 git pull
  --no-nginx          不配置 Nginx（自己有网关时使用）
  -h, --help          显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain) DOMAIN="$2"; shift 2 ;;
    --email) EMAIL="$2"; shift 2 ;;
    --https) ENABLE_HTTPS=1; shift ;;
    --port) PORT="$2"; shift 2 ;;
    --workers) WORKERS="$2"; shift 2 ;;
    --no-pull) DO_PULL=0; shift ;;
    --no-nginx) DO_NGINX=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数：$1"; usage; exit 1 ;;
  esac
done

# ---------- 工具函数 ----------
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
ADMIN="$ROOT/admin"
RUN_USER="${RUN_USER:-${SUDO_USER:-$(id -un)}}"
SUDO=""; [[ $EUID -ne 0 ]] && SUDO="sudo"

step() { echo -e "\n\033[1;34m==> $*\033[0m"; }
ok()   { echo -e "\033[32m✔ $*\033[0m"; }
warn() { echo -e "\033[33m! $*\033[0m"; }
die()  { echo -e "\033[31m✘ $*\033[0m" >&2; exit 1; }

[[ $EUID -eq 0 && -n "${SUDO_USER:-}" ]] && die "请不要用 sudo 运行，直接 ./deploy.sh，需要权限时脚本会自动调用 sudo"
[[ "$ENABLE_HTTPS" == 1 && -z "$DOMAIN" ]] && die "--https 需要同时指定 --domain"
command -v systemctl >/dev/null || die "需要 systemd"

if [[ "$ENABLE_HTTPS" == 1 || -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]] && [[ -n "$DOMAIN" ]]; then
  SCHEME=https
else
  SCHEME=http
fi
HOST_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
PUBLIC_URL="$SCHEME://${DOMAIN:-${HOST_IP:-127.0.0.1}}"

# ---------- 1. 拉取代码 ----------
if [[ "$DO_PULL" == 1 ]] && git -C "$ROOT" rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1; then
  step "拉取最新代码"
  git -C "$ROOT" pull --ff-only
fi

# ---------- 2. 检查环境 ----------
step "检查运行环境"

PY=""
for c in python3.12 python3.13 python3.11 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    PY="$c"; break
  fi
done
[[ -n "$PY" ]] || die "需要 Python 3.10+（推荐 3.12），例如：sudo apt install python3.12 python3.12-venv"
"$PY" -c 'import venv, ensurepip' 2>/dev/null || die "缺少 venv 模块，例如：sudo apt install ${PY}-venv"
ok "Python：$($PY --version)"

# Node 18+；版本太低时尝试 nvm（admin/.nvmrc）
node_ok() { command -v node >/dev/null && [[ $(node -p 'process.versions.node.split(".")[0]') -ge 18 ]]; }
if ! node_ok && [[ -s "${NVM_DIR:-$HOME/.nvm}/nvm.sh" ]]; then
  set +u
  # shellcheck disable=SC1091
  source "${NVM_DIR:-$HOME/.nvm}/nvm.sh"
  nvm install "$(cat "$ADMIN/.nvmrc")" >/dev/null || true
  set -u
fi
node_ok || die "需要 Node 18+（当前 $(node -v 2>/dev/null || echo 未安装)），建议安装 nvm 后执行 nvm install 20"
ok "Node：$(node -v)"

if [[ "$DO_NGINX" == 1 ]]; then
  command -v nginx >/dev/null || die "需要 Nginx，例如：sudo apt install nginx（或使用 --no-nginx）"
  ok "Nginx：$(nginx -v 2>&1 | cut -d/ -f2)"
fi

# ---------- 3. 后端 ----------
step "部署后端"
cd "$BACKEND"

[[ -d .venv ]] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
ok "依赖安装完成"

if [[ ! -f .env ]]; then
  SECRET=$("$PY" -c 'import secrets; print(secrets.token_urlsafe(48))')
  sed -e "s|^DEBUG=.*|DEBUG=false|" \
      -e "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" \
      -e "s|^PUBLIC_BASE_URL=.*|PUBLIC_BASE_URL=$PUBLIC_URL|" \
      -e "s|^WXPAY_NOTIFY_URL=.*|WXPAY_NOTIFY_URL=$PUBLIC_URL/api/pay/wechat/notify|" \
      .env.example > .env
  chmod 600 .env
  warn "已生成 backend/.env（DEBUG=false、随机 SECRET_KEY）。微信 AppID / 支付 / MySQL 请编辑该文件后重新执行本脚本"
else
  grep -q '^DEBUG=true' .env && warn "backend/.env 中 DEBUG=true：会开放模拟登录 / 模拟支付，生产环境请改为 false"
  grep -q "^PUBLIC_BASE_URL=$PUBLIC_URL\$" .env || warn "backend/.env 中 PUBLIC_BASE_URL 与 $PUBLIC_URL 不一致，请确认上传文件地址是否正确"
fi

DB_URL=$(grep -E '^DATABASE_URL=' .env | cut -d= -f2- || true)
if [[ -z "$DB_URL" || "$DB_URL" == sqlite* ]]; then
  WORKERS="${WORKERS:-1}"   # SQLite 多进程写入容易锁库
  DB_FILE="$BACKEND/data/xiaowang.db"
  if [[ -f "$DB_FILE" ]]; then
    mkdir -p data/backups
    BK="data/backups/xiaowang-$(date +%Y%m%d-%H%M%S).db"
    "$PY" -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d)" "$DB_FILE" "$BK"
    ls -1t data/backups/*.db | tail -n +31 | xargs -r rm -f   # 保留最近 30 份
    ok "数据库已备份：backend/$BK"
  fi
else
  WORKERS="${WORKERS:-2}"
fi

.venv/bin/python seed.py   # 已有数据时自动跳过
ok "数据库初始化完成"

SERVICE=/etc/systemd/system/$APP.service
$SUDO tee "$SERVICE" >/dev/null <<EOF
[Unit]
Description=$APP backend (FastAPI)
After=network.target mysql.service mariadb.service

[Service]
User=$RUN_USER
WorkingDirectory=$BACKEND
ExecStart=$BACKEND/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port $PORT --workers $WORKERS --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
$SUDO systemctl daemon-reload
$SUDO systemctl enable -q $APP
$SUDO systemctl restart $APP
ok "systemd 服务 $APP 已重启（$WORKERS 个进程，127.0.0.1:$PORT）"

# ---------- 4. 后台网页 ----------
step "构建后台网页"
cd "$ADMIN"
npm ci --no-audit --no-fund --loglevel=error
npm run build
[[ -f .env.local ]] || warn "未配置 admin/.env.local 的 VITE_TMAP_KEY，发货单详情不显示地图"

$SUDO mkdir -p "$WEB_ROOT"
$SUDO rm -rf "${WEB_ROOT:?}"/*
$SUDO cp -r dist/. "$WEB_ROOT"/
ok "已发布到 $WEB_ROOT"

# ---------- 5. Nginx ----------
write_nginx() {   # $1 = 1 时写入 HTTPS 配置
  local name="${DOMAIN:-_}" conf
  local common="
    client_max_body_size 20m;

    location /.well-known/acme-challenge/ { root $WEB_ROOT; }

    location / {
        root $WEB_ROOT;
        try_files \$uri \$uri/ /index.html;
    }
    location = /index.html {
        root $WEB_ROOT;
        add_header Cache-Control no-cache;
    }
    location /assets/ {
        root $WEB_ROOT;
        expires 30d;
        add_header Cache-Control public;
    }
    location ~ ^/(api|uploads)/ {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 120s;
    }"
  if [[ "$1" == 1 ]]; then
    conf="server {
    listen 80;
    server_name $name;
    location /.well-known/acme-challenge/ { root $WEB_ROOT; }
    location / { return 301 https://\$host\$request_uri; }
}

server {
    listen 443 ssl;
    http2 on;
    server_name $name;
    ssl_certificate     /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
$common
}"
  else
    conf="server {
    listen 80;
    server_name $name;
$common
}"
  fi
  echo "$conf" | $SUDO tee /etc/nginx/conf.d/$APP.conf >/dev/null
  # 旧版 Nginx（< 1.25.1）不支持 http2 on;
  if ! $SUDO nginx -t >/dev/null 2>&1 && [[ "$1" == 1 ]]; then
    $SUDO sed -i -e '/http2 on;/d' -e 's/listen 443 ssl;/listen 443 ssl http2;/' /etc/nginx/conf.d/$APP.conf
  fi
  $SUDO nginx -t
  $SUDO systemctl reload nginx 2>/dev/null || $SUDO systemctl restart nginx
}

if [[ "$DO_NGINX" == 1 ]]; then
  step "配置 Nginx"
  [[ -f /etc/nginx/sites-enabled/default && -z "$DOMAIN" ]] && \
    warn "检测到 Nginx 默认站点 sites-enabled/default，可能占用 80 端口，必要时删除它"
  $SUDO systemctl enable -q nginx
  CERT="/etc/letsencrypt/live/$DOMAIN/fullchain.pem"
  if [[ -n "$DOMAIN" && "$ENABLE_HTTPS" == 1 && ! -f "$CERT" ]]; then
    write_nginx 0
    command -v certbot >/dev/null || die "需要 certbot，例如：sudo apt install certbot"
    if [[ -n "$EMAIL" ]]; then MAIL_ARGS=(--email "$EMAIL"); else MAIL_ARGS=(--register-unsafely-without-email); fi
    $SUDO certbot certonly --webroot -w "$WEB_ROOT" -d "$DOMAIN" --non-interactive --agree-tos \
      "${MAIL_ARGS[@]}" --deploy-hook "systemctl reload nginx"
    ok "证书申请成功（certbot 会自动续期）"
  fi
  if [[ -n "$DOMAIN" && -f "$CERT" ]]; then write_nginx 1; else write_nginx 0; fi
  ok "Nginx 配置：/etc/nginx/conf.d/$APP.conf"
fi

# ---------- 6. 健康检查 ----------
step "健康检查"
for i in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/api/config" >/dev/null 2>&1; then break; fi
  [[ $i == 20 ]] && { $SUDO journalctl -u $APP -n 50 --no-pager; die "后端启动失败，日志见上方"; }
  sleep 1
done
ok "后端正常：$(curl -fsS "http://127.0.0.1:$PORT/api/config")"

if [[ "$DO_NGINX" == 1 ]]; then
  if [[ "$SCHEME" == https ]]; then
    CHECK=(curl -fsS -o /dev/null --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/api/config")
  else
    CHECK=(curl -fsS -o /dev/null -H "Host: ${DOMAIN:-localhost}" http://127.0.0.1/api/config)
  fi
  if "${CHECK[@]}" 2>/dev/null; then ok "Nginx 转发正常"; else warn "通过 Nginx 访问 /api 失败，请检查 Nginx 配置"; fi
fi

# ---------- 完成 ----------
MINI_URL=$(grep -oE "BASE_URL = '[^']+'" "$ROOT/miniapp/src/config.js" | cut -d"'" -f2)
cat <<EOF

$(echo -e "\033[1;32m部署完成\033[0m")
  后台管理： $PUBLIC_URL/
  接口地址： $PUBLIC_URL/api
  默认管理员：13800000000 / admin123（首次登录后请立即修改密码）

  常用命令：
    查看日志    sudo journalctl -u $APP -f
    重启后端    sudo systemctl restart $APP
    修改配置    $BACKEND/.env（改完重新执行 ./deploy.sh 或重启服务）

  小程序发布（需在本地电脑上操作）：
    1. miniapp/src/config.js 的 BASE_URL 改为 $PUBLIC_URL（当前：$MINI_URL）
    2. cd miniapp && npm install && npm run build:mp-weixin
    3. 微信开发者工具导入 miniapp/dist/build/mp-weixin，上传并提交审核
    4. 小程序后台配置 request / uploadFile / downloadFile 合法域名：$PUBLIC_URL
EOF
[[ "$MINI_URL" != "$PUBLIC_URL" ]] && warn "小程序 BASE_URL（$MINI_URL）与部署地址不一致"
exit 0
