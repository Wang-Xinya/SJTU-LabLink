# SJTU LabLink 部署命令清单

> Linux 服务器（Ubuntu/Debian）上按顺序执行即可完成生产部署。详细原理与边界说明见 [部署手册](deployment_manual.md)。
>
> 想一键自动跑完？用 [deploy.sh](deploy.sh)：先在服务器上 `sudo bash deploy.sh --dry-run` 预演，确认无误后 `sudo bash deploy.sh` 真实执行。
>
> 约定：`#` 开头为注释/说明；需要 root 的命令带 `sudo`；`<占位符>` 需替换为实际值。以 `set -e` 开头，任一步失败即停止。

## 预演校验（部署前先跑，不改动系统）

`deploy.sh` 支持 `--dry-run` 只打印流程不落盘，可在任意 GNU bash 环境先校验编排：

```bash
bash -n docs/security/deploy.sh                # 语法检查
bash docs/security/deploy.sh --dry-run         # 完整 10 步预演
DOMAIN=lab.sjtu.edu.cn bash docs/security/deploy.sh --dry-run   # 变量覆盖预演
```

若本机有 Docker，可在 Ubuntu 容器里以接近生产 Linux 的 bash 环境复现同一预演（只读挂载脚本，不改动宿主）：

```bash
docker run --rm -v "$PWD/docs/security/deploy.sh:/deploy.sh:ro" ubuntu:22.04 \
  bash -c 'apt-get update -qq && apt-get install -y -qq bash >/dev/null && bash -n /deploy.sh && bash /deploy.sh --dry-run'
```

> 容器/GNU bash 预演仅验证脚本编排与语法，不会安装 Nginx/证书或启动服务；真实部署仍需在有公网域名、80/443 可达、root/sudo 权限的 Linux 服务器上执行 `sudo bash deploy.sh`。

## 0. 变量与前置信息

先确认并填写以下变量（密码交互输入，不写入命令历史）：

```bash
set -e
DOMAIN=lablink.example.edu.cn          # 改成正式域名
APP_DIR=/srv/lablink                   # 代码目录
REPO_URL=https://github.com/Wang-Xinya/SJTU-LabLink.git   # 或内网镜像地址
RUN_USER=lablink                       # 运行账号
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=lablink
DB_USER=lablink

read -rsp 'MySQL 应用账号密码: ' DB_PASS; echo
SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(64))")
echo "已生成 SECRET_KEY（长度 ${#SECRET_KEY}），不要外泄"
```

## 1. 安装前置软件与创建账号

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx mysql-client curl

# 创建专用运行账号与目录（禁止登录 shell）
sudo useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$RUN_USER"
sudo mkdir -p "$APP_DIR" /etc/lablink
sudo chown -R "$RUN_USER:$RUN_USER" "$APP_DIR"
sudo chmod 700 /etc/lablink
```

## 2. 创建 MySQL 数据库与最小权限账号

在具备建库权限的 MySQL 上执行（会提示输入管理员密码）：

```bash
mysql -h "$DB_HOST" -P "$DB_PORT" -u root -p <<SQL
CREATE DATABASE IF NOT EXISTS ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'127.0.0.1' IDENTIFIED BY '${DB_PASS}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON ${DB_NAME}.* TO '${DB_USER}'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
```

> 迁移完成后可收紧权限：`REVOKE CREATE, ALTER, INDEX ON lablink.* FROM 'lablink'@'127.0.0.1'; FLUSH PRIVILEGES;`

## 3. 部署代码与 Python 环境

```bash
sudo -u "$RUN_USER" bash -c '
  set -e
  cd "'"$APP_DIR"'"
  # 首次部署：克隆到当前空目录；后续更新改用 git pull --ff-only
  if [ ! -f src/manage.py ]; then git clone "'"$REPO_URL"'" .; fi
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
  .venv/bin/pip install gunicorn
'
```

> 部署包请排除 `.mysql-local/`、`.env`、本地数据库文件与虚拟环境；不要把密钥或 `.venv` 提交进版本库。

## 4. 写入环境变量文件

```bash
sudo tee /etc/lablink/env >/dev/null <<EOF
LABLINK_DEBUG=0
LABLINK_SECRET_KEY=${SECRET_KEY}
LABLINK_ALLOWED_HOSTS=${DOMAIN}
LABLINK_MYSQL_HOST=${DB_HOST}
LABLINK_MYSQL_PORT=${DB_PORT}
LABLINK_MYSQL_DATABASE=${DB_NAME}
LABLINK_MYSQL_USER=${DB_USER}
LABLINK_MYSQL_PASSWORD=${DB_PASS}
LABLINK_TRUST_PROXY_SSL_HEADER=1
EOF
sudo chmod 600 /etc/lablink/env
sudo chown "$RUN_USER:$RUN_USER" /etc/lablink/env
```

> `LABLINK_TRUST_PROXY_SSL_HEADER=1` 仅在下面 Nginx 用 `proxy_set_header` **覆盖** `X-Forwarded-Proto` 时启用，否则 HTTPS 回源会无限 301。

## 5. 迁移、静态文件、部署检查与管理员

```bash
sudo -u "$RUN_USER" bash -c '
  set -e
  cd "'"$APP_DIR"'/src"
  set -a; . /etc/lablink/env; set +a
  ../.venv/bin/python manage.py migrate
  ../.venv/bin/python manage.py collectstatic --noinput
  ../.venv/bin/python manage.py check --deploy
  # 仅首次创建管理员：
  ../.venv/bin/python manage.py createsuperuser
'
```

> `check --deploy` 应输出 `0 warnings`。首次执行实验室一对多结构迁移前请先备份数据库（见第 9 节）。

## 6. systemd 托管 Gunicorn

```bash
sudo tee /etc/systemd/system/lablink.service >/dev/null <<'EOF'
[Unit]
Description=SJTU LabLink Gunicorn
After=network.target mysql.service

[Service]
User=lablink
Group=lablink
WorkingDirectory=/srv/lablink/src
EnvironmentFile=/etc/lablink/env
ExecStart=/srv/lablink/.venv/bin/gunicorn config.wsgi:application \
    --bind 127.0.0.1:8000 --workers 3 --timeout 60 --access-logfile - --error-logfile -
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now lablink
sudo systemctl status lablink --no-pager
```

## 7. 申请 TLS 证书并配置 Nginx

```bash
# 证书：已有证书可跳过，直接改成实际路径
sudo apt install -y certbot python3-certbot-nginx
sudo certbot certonly --standalone -d "$DOMAIN"
```

网关限速区（写入 `http` 上下文）：

```bash
sudo tee /etc/nginx/conf.d/lablink_limits.conf >/dev/null <<'EOF'
limit_req_zone $binary_remote_addr zone=lablink_login:10m rate=10r/m;
limit_req_zone $binary_remote_addr zone=lablink_general:10m rate=60r/m;
EOF
```

共享代理头（Nginx **覆盖**而非透传）：

```bash
sudo tee /etc/nginx/lablink_proxy.conf >/dev/null <<'EOF'
proxy_pass http://127.0.0.1:8000;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto https;
proxy_redirect off;
EOF
```

站点配置（`<DOMAIN>` 占位符随后统一替换）：

```bash
sudo tee /etc/nginx/conf.d/lablink.conf >/dev/null <<'EOF'
server {
    listen 80;
    server_name <DOMAIN>;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name <DOMAIN>;

    ssl_certificate     /etc/letsencrypt/live/<DOMAIN>/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/<DOMAIN>/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    server_tokens off;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    location /static/ {
        alias /srv/lablink/src/staticfiles/;
        limit_req zone=lablink_general burst=20 nodelay;
    }

    location = /accounts/login/ {
        limit_req zone=lablink_login burst=5 nodelay;
        limit_req_status 429;
        include /etc/nginx/lablink_proxy.conf;
    }

    location / {
        limit_req zone=lablink_general burst=30 nodelay;
        limit_req_status 429;
        include /etc/nginx/lablink_proxy.conf;
    }
}
EOF

sudo sed -i "s|<DOMAIN>|${DOMAIN}|g" /etc/nginx/conf.d/lablink.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 8. 验收命令

```bash
# HTTPS 跳转
curl -I "http://${DOMAIN}/" | grep -iE 'HTTP/|location'

# 安全响应头（含 CSP、HSTS、Server 无版本）
curl -I "https://${DOMAIN}/accounts/login/" | grep -iE 'HTTP/|content-security-policy|strict-transport-security|x-frame-options|x-content-type-options|referrer-policy|server:'

# 安全 Cookie（Secure; HttpOnly; SameSite=Lax）
curl -s -D - -o /dev/null "https://${DOMAIN}/accounts/login/" | grep -i 'set-cookie'

# 静态文件
curl -I "https://${DOMAIN}/static/site.css" | grep -iE 'HTTP/|content-type'

# 网关限速（连续高频请求，超限应见 429）
for i in $(seq 1 30); do curl -s -o /dev/null -w '%{http_code}\n' -X POST "https://${DOMAIN}/accounts/login/"; done | sort | uniq -c

# 服务状态
sudo systemctl is-active lablink nginx
```

## 9. 备份与日常更新

```bash
# 备份（带时间戳）
mkdir -p /var/backups/lablink
mysqldump -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASS" \
  --single-transaction --routines --triggers "$DB_NAME" \
  | gzip > "/var/backups/lablink/${DB_NAME}-$(date +%F-%H%M).sql.gz"

# 日常更新代码（先备份，再执行）
sudo -u "$RUN_USER" bash -c '
  set -e
  cd "'"$APP_DIR"'"
  git pull --ff-only
  .venv/bin/pip install -r requirements.txt
  cd src
  set -a; . /etc/lablink/env; set +a
  ../.venv/bin/python manage.py migrate
  ../.venv/bin/python manage.py collectstatic --noinput
  ../.venv/bin/python manage.py check --deploy
'
sudo systemctl restart lablink
```

## 10. 回滚

```bash
# 恢复上一版本代码
sudo -u "$RUN_USER" bash -c 'cd "'"$APP_DIR"'" && git checkout "$(git rev-parse HEAD~1)"'

# 恢复数据库备份（不可无损回滚的迁移须用「恢复备份 + 回退代码」）
gunzip < /var/backups/lablink/<备份文件>.sql.gz \
  | mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASS" "$DB_NAME"

sudo systemctl restart lablink
```

> 若前方有受信任的 CDN/负载均衡，需在 Nginx 增加 `set_real_ip_from <可信网段>;` 与 `real_ip_header X-Forwarded-For;` 再取真实客户端 IP，切勿信任浏览器自报的转发地址。

