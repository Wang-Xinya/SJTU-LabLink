# SJTU LabLink 部署手册

> **E 模块交付物**　适用于面向正式域名、公共网络的生产部署。本地课程演示见 [项目 README](../../README.md)，数据库与环境细节见 [MySQL 8.4 配置](../mysql.md) 与 [发布说明](../../release/README.md)。
>
> 本手册与《测试计划与测试报告》配套，把其中两项部署运行时边界（**网关限速**、**反向代理 `server_tokens` 与 HTTPS/HSTS**）落成可复现配置。一键脚本见 [deploy.sh](deploy.sh)（`--dry-run` 可只打印流程不落盘）。

| 项目 | 内容 |
|---|---|
| 文档版本 | v1.1（E 模块定稿） |
| 编制日期 | 2026-12-27 |
| 对应模块 | E：安全测试与部署（部署子项） |
| 代码基线 | `main` 分支 `7079e4e` 及之后的 E 模块加固 |
| 部署现状 | 本机生产栈 6/6 验收通过；公网部署脚本与预演齐备，待正式服务器与域名执行 |

---

## 1. 部署架构（部署图定稿）

```mermaid
flowchart LR
    B["浏览器 / HTTPS"] --> N["Nginx<br/>TLS 终止 · HTTP→HTTPS 跳转<br/>HSTS · server_tokens off<br/>网关限速 · 静态文件 · 覆盖转发头"]
    N -->|"HTTP 回源 127.0.0.1:8000"| G["Gunicorn（systemd 托管）<br/>WSGI: config.wsgi:application<br/>工作目录 src · 3 workers"]
    G --> D["Django 应用<br/>SEC-01～SEC-08 安全控制<br/>SecurityHeadersMiddleware（CSP / 中性 Server 头）"]
    D --> M[("MySQL 8.4<br/>InnoDB · utf8mb4 · READ COMMITTED<br/>生成列 + 唯一索引保证唯一性")]
```

等价的文本部署图（便于纯文本环境阅读）：

```
浏览器 ──HTTPS──► Nginx（TLS 终止 / 静态文件 / 网关限速 / 安全响应头）
                     │  HTTP 回源 127.0.0.1:8000
                     ▼
                 Gunicorn（WSGI，加载 config.wsgi:application，工作目录 src）
                     │
                     ▼
                 MySQL 8.4（InnoDB，utf8mb4，READ COMMITTED）
```

| 层 | 职责 | 关键配置 |
|---|---|---|
| Nginx | HTTPS 终止与跳转、HSTS、静态文件、网关限速、隐藏版本、覆盖转发头 | `/etc/nginx/conf.d/lablink.conf`、`/etc/nginx/lablink_proxy.conf` |
| Gunicorn | 生产 WSGI 服务器，运行 Django 应用；不直接暴露公网 | `/etc/systemd/system/lablink.service` |
| Django | 业务逻辑、SEC-01～SEC-08 安全控制、应用内 `SecurityHeadersMiddleware`（CSP、中性 Server 头） | `/etc/lablink/env` |
| MySQL 8.4 | 持久化；三条唯一性规则由存储生成列 + 唯一索引在数据库层保证 | `lablink` 库，最小权限账号 |

**关键边界（务必理解）**：

1. 应用**不信任客户端自行填写的转发协议/地址头**。只有 Nginx 用 `proxy_set_header` **主动覆盖**（而非透传）时，才启用 `LABLINK_TRUST_PROXY_SSL_HEADER=1`，否则 HTTPS 终止在反代、HTTP 回源会触发 `SECURE_SSL_REDIRECT` 无限 301。
2. 应用内登录限速使用**进程内缓存 + `REMOTE_ADDR`**，多进程或反代部署必须在网关按可信客户端地址补充限速，并规划共享缓存（Redis / Memcached）。
3. `Server` 头已由中间件改写为 `LabLink`，Nginx 侧仍需 `server_tokens off`；CSP、HSTS、安全 Cookie 由应用与反代共同保证。

## 2. 环境要求

| 项 | 要求 |
|---|---|
| 操作系统 | Linux 服务器（Ubuntu 22.04/Debian 验证脚本；需 root/sudo，80/443 可达，正式域名） |
| Python | 3.10+（项目以 3.13 验证） |
| MySQL | 8.4（InnoDB，utf8mb4，`utf8mb4_0900_ai_ci`） |
| WSGI | Gunicorn（`pip install gunicorn`，未列入 `requirements.txt`，部署机单独安装） |
| 反向代理 | Nginx（含 `http_ssl_module`、`limit_req_module`） |
| TLS | 正式证书（Let's Encrypt / Certbot 或机构证书） |
| 依赖 | `requirements.txt`：Django 5.2.20、mysqlclient 2.3.2、asgiref、sqlparse、tzdata |

## 3. 部署前准备

### 3.1 数据库与账号

由具备建库权限的人员创建库与最小权限账号（密码由部署系统注入，不写入源码或命令历史）：

```sql
CREATE DATABASE lablink CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'lablink'@'127.0.0.1' IDENTIFIED BY '<强随机密码>';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON lablink.* TO 'lablink'@'127.0.0.1';
FLUSH PRIVILEGES;
```

- 首次迁移（建表、改索引）需要 `CREATE / ALTER / INDEX` 权限；迁移完成后可收紧为仅 `SELECT, INSERT, UPDATE, DELETE`。
- 测试与演示使用隔离的 `test_lablink` / `demo_lablink`，**不要**给生产应用账号授予 `CREATE DATABASE` 权限。

### 3.2 生成密钥与环境变量

生成足够长的随机 `SECRET_KEY`（≥ 50 字符）：

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

创建服务环境文件 `/etc/lablink/env`（权限 `600`，仅运行账号可读）：

```ini
LABLINK_DEBUG=0
LABLINK_SECRET_KEY=<上一步生成的随机串>
LABLINK_ALLOWED_HOSTS=lablink.example.edu.cn
LABLINK_MYSQL_HOST=127.0.0.1
LABLINK_MYSQL_PORT=3306
LABLINK_MYSQL_DATABASE=lablink
LABLINK_MYSQL_USER=lablink
LABLINK_MYSQL_PASSWORD=<数据库账号密码>
# 仅在 Nginx 用 proxy_set_header 覆盖 X-Forwarded-Proto 时设为 1
LABLINK_TRUST_PROXY_SSL_HEADER=1
```

> `LABLINK_DEBUG` 未设置或不为 `1` 即视为生产模式：强制要求 `LABLINK_SECRET_KEY`（缺失直接抛 `ImproperlyConfigured`），并自动开启 `SECURE_SSL_REDIRECT`、HSTS、安全 Cookie、`SECURE_CONTENT_TYPE_NOSNIFF`、`X_FRAME_OPTIONS=DENY`、`Referrer-Policy`、`SESSION/CSRF_COOKIE_HTTPONLY`、`SameSite=Lax`。

### 3.3 预演校验（部署前先跑，不改动系统）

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

预演输出留档见 [deploy_dry_run_output.txt](deploy_dry_run_output.txt)。容器/GNU bash 预演仅验证脚本编排与语法，不会安装 Nginx/证书或启动服务；真实部署仍需在有公网域名、80/443 可达、root/sudo 权限的 Linux 服务器上执行 `sudo bash deploy.sh`。

## 4. 部署步骤

以专用系统账号 `lablink`、目录 `/srv/lablink` 为例（工作目录须为 `src`）：

```bash
# 1. 获取代码（部署包排除 .mysql-local/、.env、本地数据库文件、虚拟环境）
sudo -u lablink bash
cd /srv/lablink
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install gunicorn

# 2. 加载环境变量
set -a; . /etc/lablink/env; set +a

# 3. 数据库迁移与静态文件收集
cd src
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py collectstatic --noinput
../.venv/bin/python manage.py check --deploy    # 应为 0 warnings

# 4. 创建管理员（仅首次）
../.venv/bin/python manage.py createsuperuser
```

> **首次执行实验室一对多结构迁移前请先备份数据库**：该迁移会把旧实验室的单导师归属复制到导师外键，再删除旧所有者字段，共享关联无法无损退回单导师结构。

用 systemd 托管 Gunicorn（`/etc/systemd/system/lablink.service`）：

```ini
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
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now lablink
sudo systemctl status lablink
```

## 5. Nginx 配置（含两项运行时边界）

`/etc/nginx/conf.d/lablink.conf`：

```nginx
# 网关限速区：按可信客户端地址，防止登录/表单爆破（与 SEC-08 呼应）
# 若前方有受信任的 CDN/负载均衡，用 set_real_ip_from + real_ip_header 取真实客户端 IP，
# 切勿直接信任客户端自报的 X-Forwarded-For。
limit_req_zone $binary_remote_addr zone=lablink_login:10m rate=10r/m;
limit_req_zone $binary_remote_addr zone=lablink_general:10m rate=60r/m;

server {
    listen 80;
    server_name lablink.example.edu.cn;
    return 301 https://$host$request_uri;          # HTTP 强制跳转 HTTPS
}

server {
    listen 443 ssl http2;
    server_name lablink.example.edu.cn;

    ssl_certificate     /etc/letsencrypt/live/lablink.example.edu.cn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/lablink.example.edu.cn/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    server_tokens off;                              # 边界②：隐藏 Nginx 版本
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;  # 边界②：HSTS

    location /static/ {
        alias /srv/lablink/src/staticfiles/;
        limit_req zone=lablink_general burst=20 nodelay;
    }

    # 边界①：登录入口网关限速（5 分钟 20 次 ≈ 12 r/m，留少量突发）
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
```

`/etc/nginx/lablink_proxy.conf`（由 Nginx **覆盖**转发头，配合 `LABLINK_TRUST_PROXY_SSL_HEADER=1`）：

```nginx
proxy_pass http://127.0.0.1:8000;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto https;   # 覆盖而非透传，应用据此判定 HTTPS
proxy_redirect off;
```

```bash
sudo nginx -t && sudo systemctl reload nginx
```

**关于两项边界的核对**：

- **网关限速**：应用内 `LimitedLoginView` 以进程内缓存 + `REMOTE_ADDR` 限制登录 20 次 / 5 分钟、表单 30 次 / 分钟（超限 429 + `Retry-After`）。多 worker / 反代下 `REMOTE_ADDR` 会变成 `127.0.0.1`，导致进程内计数失真，故在 Nginx 以 `$binary_remote_addr` 补充限速。若需精确的应用内计数，可把 Django `CACHES` 切到共享 Redis/Memcached，并通过受信任反代头传递真实客户端地址（需同步调整 `LimitedLoginView` 取址逻辑），但**始终不要信任浏览器自报的转发地址**。
- **`server_tokens` 与 HTTPS/HSTS**：应用中间件已将 `Server` 头改写为 `LabLink`（不再暴露 `WSGIServer/0.2 CPython/x.y.z`），Nginx `server_tokens off` 避免反代层泄露版本；HSTS 由应用（`SECURE_HSTS_SECONDS=31536000`）与 Nginx `Strict-Transport-Security` 共同保证。子域 HSTS / preload 按实际域名策略决定，启用 preload 前须确认所有子域均支持 HTTPS。

## 6. 配置清单

| 类别 | 配置项 / 文件 | 值或要求 | 权限 / 备注 |
|---|---|---|---|
| 环境变量 | `LABLINK_DEBUG` | 未设置或 `0` | 缺失即生产模式 |
| 环境变量 | `LABLINK_SECRET_KEY` | ≥50 字符随机串 | 不入库、不入版本库 |
| 环境变量 | `LABLINK_ALLOWED_HOSTS` | 正式域名，逗号分隔 | 不要用 `*` |
| 环境变量 | `LABLINK_MYSQL_HOST / PORT / DATABASE / USER / PASSWORD` | `127.0.0.1:3306` / `lablink` / `lablink` | 密码由部署系统注入 |
| 环境变量 | `LABLINK_TRUST_PROXY_SSL_HEADER` | `1`（仅当 Nginx 覆盖 `X-Forwarded-Proto`） | 透传时勿开启 |
| 环境文件 | `/etc/lablink/env` | 上述 9 项 | `600`，`lablink:lablink` |
| 服务单元 | `/etc/systemd/system/lablink.service` | Gunicorn 3 workers，`127.0.0.1:8000` | `systemctl enable --now` |
| 反代配置 | `/etc/nginx/conf.d/lablink.conf` | 80→443、TLS、HSTS、限速、`server_tokens off` | `nginx -t` 后 reload |
| 反代配置 | `/etc/nginx/lablink_proxy.conf` | 覆盖 `X-Forwarded-Proto https` | 不信任客户端自报头 |
| 静态文件 | `/srv/lablink/src/staticfiles/` | `collectstatic --noinput` 产出 | 由 Nginx `alias` 提供 |
| 应用代码 | `/srv/lablink/` | `main` 分支，排除 `.mysql-local/`、`.env`、db 文件、`.venv` | `git clone` / `git pull --ff-only` |
| 数据库 | `lablink` 库 | InnoDB / utf8mb4 / READ COMMITTED | 最小权限账号 |
| TLS | `/etc/letsencrypt/live/<域>/` | Certbot 或机构证书 | 到期自动续期 |
| 备份 | `/var/backups/lablink/` | `mysqldump --single-transaction` | 密钥独立保管 |

## 7. 部署后验收清单

| 检查项 | 命令 / 方法 | 期望结果 |
|---|---|---|
| 部署检查 | `manage.py check --deploy` | 0 warnings |
| 迁移与静态文件 | `manage.py showmigrations`、`curl -I https://<域>/static/site.css` | 迁移全已应用、静态文件 200 |
| HTTPS 跳转 | `curl -I http://<域>/` | 301 → `https://` |
| 安全响应头 | `curl -I https://<域>/accounts/login/` | `Content-Security-Policy`、`Strict-Transport-Security`、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff`、`Referrer-Policy: same-origin`、`Server: LabLink`（不含版本） |
| 安全 Cookie | 同上查看 `Set-Cookie` | `sessionid` / `csrftoken` 均含 `Secure; HttpOnly; SameSite=Lax` |
| 网关限速 | 对 `/accounts/login/` 连续高频 POST | 超限返回 429 |
| 无敏感信息 | 响应体 / 审计记录 | 不含密码哈希、`SECRET_KEY`、CSRF 令牌 |
| 动态复扫（可选） | 对正式域名跑 ZAP Baseline / Active Scan | 无 High / Medium / Low（信息类除外） |

> 上线前安全基线见 [测试计划与测试报告](test_plan_and_report.md) 与 [安全扫描结果摘要](scan_summary.md)：Bandit 0 issues、ZAP 复扫 High/Medium/Low 均为 0，70 项自动化测试全通过。
>
> **已完成证据**：[本机生产栈 6/6 验收](production_stack_acceptance.txt)（Nginx 1.28 + Waitress + Django 5.2.20 `DEBUG=0` + MySQL 8.4.7）、[deploy.sh --dry-run 10 步预演](deploy_dry_run_output.txt)。本机生产栈仅在内网/本机生效，公网部署须在具备服务器与域名的环境执行第 4–7 节并按本节清单复核。

## 8. 回滚方案

**触发条件**：上线后 `check --deploy` 异常、迁移失败、5xx 大面积报错、安全响应头/HTTPS 跳转失效、限额或状态机行为异常。

**回滚前置**：每次部署前必须有数据库备份与上一版本代码标识（`git rev-parse HEAD`），否则不允许上线。

```bash
# 0. 部署前（必做）：记录版本与备份
git -C /srv/lablink rev-parse HEAD > /var/backups/lablink/last_known_good.commit
mysqldump --single-transaction lablink | gzip > /var/backups/lablink/lablink-$(date +%F-%H%M).sql.gz

# 1. 回退代码到上一版
sudo -u lablink git -C /srv/lablink checkout "$(cat /var/backups/lablink/last_known_good.commit)"

# 2. 恢复数据库（仅在数据已损坏/迁移不可逆时使用，会丢失备份点之后的业务数据）
gunzip < /var/backups/lablink/lablink-<时间点>.sql.gz | mysql lablink

# 3. 恢复依赖与静态文件、重启服务
/srv/lablink/.venv/bin/pip install -r /srv/lablink/requirements.txt
sudo -u lablink /srv/lablink/.venv/bin/python /srv/lablink/src/manage.py collectstatic --noinput
sudo systemctl restart lablink && sudo nginx -t && sudo systemctl reload nginx

# 4. 按第 7 节验收清单复核，确认 HTTPS 跳转、安全头、Cookie、限速与登录链路
```

**分级处置**：

| 级别 | 情形 | 处置 |
|---|---|---|
| L1 | 仅 Nginx / 环境变量配置错误 | 改回配置 → `nginx -t` → reload，不动代码与数据库 |
| L2 | 新版本代码缺陷、迁移可向前修复 | `git checkout` 回退代码 → `collectstatic` → 重启 → 复核；数据库保持不动 |
| L3 | 数据结构损坏或不可逆迁移 | L2 + 从备份恢复数据库；先停 Gunicorn 避免写入，恢复后再启动 |

**不可无损回滚的迁移**：实验室一对多结构迁移（`0002_remove_lab_owner` 等）会把旧单导师归属复制到导师外键再删除旧字段，共享关联不能退回单导师结构；此类变更必须走「恢复备份 + 回退代码」，**切勿直接删除迁移文件**或手工改表结构。

**回滚后必做**：记录故障时间、影响范围、回滚原因与恢复验证结果，并在下一次上线前补充对应测试用例（见 [测试用例表](test_cases.md)）。

## 9. 备份、日志与运维

- **备份**：定期备份 MySQL（`mysqldump --single-transaction lablink`）与上传/配置文件；密钥与密码独立保管，不进入备份明文或版本库。
- **审计保留**：`AuditEvent` 记录登录、限速、名额调整、公告下架、导师审核等关键操作；按课程/合规要求设定保留周期与访问权限，仅管理员只读查看。
- **日志**：Gunicorn access/error 与 Nginx 日志纳入轮转；避免在日志中记录请求体里的密码或令牌。
- **更新流程**：先备份数据库 → 拉取代码 → `pip install -r requirements.txt` → `migrate` → `collectstatic --noinput` → `check --deploy` → 重启 Gunicorn → 按验收清单复核。

## 10. 相关文档

- [测试计划与测试报告](test_plan_and_report.md)　·　[测试用例表](test_cases.md)　·　[自测写法与自测记录](self_test_guide.md)　·　[安全扫描结果摘要](scan_summary.md)
- [发布配置与部署边界](../../release/README.md)　·　[MySQL 8.4 环境与验收](../mysql.md)　·　[AI 工具使用说明](AI工具使用说明.md)
