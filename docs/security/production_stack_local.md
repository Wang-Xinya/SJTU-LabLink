# 本机真实生产栈（E 模块生产部署落地）

> 本文档记录「生产部署」这一步在**本机内网**的真实落地：不是 `deploy.sh --dry-run` 纸面预演，
> 而是真实启动 Nginx + 生产 WSGI 服务器 + Django(DEBUG=0) + MySQL 8.4.7，证书、TLS、HSTS、
> 网关限速、安全响应头全部生效，并通过《部署手册》第 6 节全部 6 条验收。
>
> **边界声明**：本栈仅监听 `127.0.0.1` / 本机内网，使用自签证书，**未绑定公网域名、未对外公网**；
> 面向公网的真实上线仍需在 Linux 服务器执行 `sudo bash deploy.sh`（见 [部署手册](deployment_manual.md)）。

## 1. 为什么用等价组件

当前机器是 Windows 11，WSL 被安全策略禁用，且生产脚本里的 **Gunicorn 是 Unix-only**（依赖 `fork()`），
无法在 Windows 原生运行。因此用**职责完全等价**的组件在本机真实跑通同一套生产拓扑：

| 层 | Linux 生产（`deploy.sh`） | 本机真实生产栈 | 职责等价性 |
|---|---|---|---|
| 反向代理 | Nginx + Let's Encrypt | **Nginx 1.28.0 (Win)** + 自签 TLS | 完全同款 Nginx，TLS/HTTP2/HSTS/`server_tokens off`/`limit_req` 配置一致 |
| WSGI | Gunicorn（3 workers） | **Waitress 3.0.2**（8 线程） | 同为生产级 WSGI 服务器，托管 `config.wsgi:application`，不直接暴露公网 |
| 应用 | Django 5.2 `DEBUG=0` | Django 5.2 `DEBUG=0` | 同一份代码、同一套 `SecurityHeadersMiddleware` 与安全配置 |
| 数据库 | MySQL 8.4 InnoDB | **MySQL 8.4.7** InnoDB | 同版本、同 `utf8mb4` / `READ COMMITTED` / 三条唯一性约束 |
| 进程托管 | systemd | 后台任务 + 启停脚本 | 等价实现「常驻 + 故障可重启」 |

**关键等价点**：Nginx 层的所有安全边界（80→443 跳转、HSTS、`server_tokens off`、登录接口 `limit_req` 429、
`X-Forwarded-Proto https` 覆盖转发）与 Linux 生产**逐行一致**；应用侧 `SECURE_PROXY_SSL_HEADER` 与
`LABLINK_TRUST_PROXY_SSL_HEADER=1` 同样生效。唯一差别是 WSGI 服务器实现与证书来源（自签 vs Let's Encrypt）。

## 2. 本次真实落地做了什么

1. 下载并解压 **Nginx 1.28.0** 到 `.prod-stack/nginx-1.28.0`，`nginx -t` 语法通过；
2. 用 OpenSSL 生成 **自签 TLS 证书**（RSA 2048，SAN 含 `DNS:localhost, IP:127.0.0.1`，有效期 1 年）；
3. 生成等价 `/etc/lablink/env` 的生产环境文件 `.prod-stack/env`（`600` 权限、随机 86 位 `SECRET_KEY`、
   `DEBUG=0`、`LABLINK_TRUST_PROXY_SSL_HEADER=1`、MySQL 8.4.7 连接）；
4. 安装 **Waitress 3.0.2**，以 `DEBUG=0` 启动生产 WSGI 绑定 `127.0.0.1:8000`，配置信任本机 Nginx 的
   `X-Forwarded-Proto`（等价 Linux 的 `SECURE_PROXY_SSL_HEADER`）；
5. 生产配置下执行 `migrate` / `collectstatic` / `check --deploy`；
6. **修复一处真实暴露的配置缺口**：`check --deploy` 报 `security.W005`/`W021` 两条 HSTS 警告
   （`settings.py` 只设了 `SECURE_HSTS_SECONDS`，未设 `INCLUDE_SUBDOMAINS`/`PRELOAD`，而 Nginx 侧已加
   `includeSubDomains`）。已在 `src/config/settings.py` 补齐 `SECURE_HSTS_INCLUDE_SUBDOMAINS` 与
   `SECURE_HSTS_PRELOAD`（可用 `LABLINK_HSTS_PRELOAD=0` 关闭），复验 **0 warnings**。

## 3. 一键启停与验收

在项目根目录（`SJTU-LabLink`）执行：

```bash
# 启动整套生产栈（MySQL 8.4.7 + Waitress + Nginx，幂等）
bash docs/security/prod_stack_ctl.sh start

# 浏览器打开 https://localhost （自签证书，点「高级 → 继续访问」）

# 跑 6 条生产验收（真实 HTTPS 请求）
bash docs/security/prod_stack_ctl.sh verify
# 或：python docs/security/verify_prod_stack.py

# 停止 Nginx（Waitress 为后台任务，可用任务管理器结束监听 8000 的 python.exe）
bash docs/security/prod_stack_ctl.sh stop
```

## 4. 实测验收结果（6/6 通过）

完整输出见 [production_stack_acceptance.txt](production_stack_acceptance.txt)：

| # | 检查项 | 实测结果 |
|---|---|---|
| 1 | HTTPS 跳转 | `HTTP :80/` → **301** `Location: https://localhost/` |
| 2 | 安全响应头 | `HTTPS /accounts/login/` → **200**；CSP 严格同源、HSTS `max-age=31536000; includeSubDomains`、`X-Frame-Options: DENY`、`nosniff`、`Referrer-Policy: same-origin`、`Server: nginx`（无版本） |
| 3 | 安全 Cookie | `csrftoken=...; HttpOnly; Max-Age=31449600; Path=/; SameSite=Lax; Secure` |
| 4 | 静态文件 | `HTTPS /static/site.css` → **200** `text/css`（9211 bytes） |
| 5 | 网关限速 | 连续 30 次 POST `/accounts/login/` → **429** 真实触发（Nginx `limit_req` 生效） |
| 6 | 部署检查 | `manage.py check --deploy` → **0 warnings** |

## 5. 与「公网生产部署」的关系

- **本机已真实完成**：生产拓扑、TLS/HSTS、网关限速、安全响应头、安全 Cookie、数据库迁移与静态文件、6 条验收——
  证明**应用在生产配置下可以真实跑起来并通过全部安全边界**。
- **公网仍待条件**：有公网 IP 的 Linux 服务器、正式域名（DNS A 记录）、80/443 可达、root/sudo 与 MySQL 凭据；
  届时执行 `DOMAIN=<你的域名> sudo bash deploy.sh` 即可完成公网上线（脚本已修健壮性说明见下）。
- **`deploy.sh` 已完成健壮性修复**（早期版本面向"已有 MySQL 服务"的服务器，以下 3 处会阻塞真部署，现已补齐）：
  1. 步骤 1 补 `mysql-server`（`INSTALL_MYSQL_SERVER=0` 可关）及 `default-libmysqlclient-dev pkg-config python3-dev build-essential`（`mysqlclient` 编译依赖）；
  2. 步骤 5 的 `createsuperuser` 改为 `--noinput` + `ADMIN_USER`/`ADMIN_EMAIL`/`ADMIN_PASSWORD`，未设置则跳过，不再卡住非交互脚本；
  3. Certbot 增加域名解析与 80 端口前置检查，`SKIP_CERTBOT=1` 可复用已有证书；另加占位域名与非 Linux 环境防呆。
  `bash -n`、`--dry-run` 10 步、变量覆盖与防呆检查均已复验通过。详见 `go_live_checklist.md`。

## 5.1 常见故障：`ModuleNotFoundError: No module named 'MySQLdb'`

**现象**：在 PowerShell 里执行 `python docs/security/verify_prod_stack.py`，前 5 项 HTTPS 验收全部通过，
第 6 项 `check --deploy` 抛栈报 `Error loading MySQLdb module / Did you install mysqlclient?`。

**根因**：本机并存多个 Python 环境，PowerShell 的 `python` 命中 `D:\install\Anaconda\python.exe`
（Django 4.2.30、未装 mysqlclient），而生产栈由项目所用解释器启动（Django 5.2.20、已装 mysqlclient）。
旧版验收脚本在当前进程内 `django.setup()` 加载 MySQL backend，因此被启动它的 Python 环境拖累。
**生产栈本身没有故障**——Waitress 用的是正确解释器，前 5 项真实 HTTPS 请求即为证据。

**已修复**：
- `.prod-stack/start_wsgi.py` 启动时把 `sys.executable` 写入 `.prod-stack/wsgi_python` 标记；
- `verify_prod_stack.py` 第 6 项改为**子进程**调用 `manage.py check --deploy`，解释器优先取该标记，
  并对依赖缺失做优雅降级（给出中文提示，不再抛栈中断整份验收）；
- `demo_security_cases.py` 增加 `ensure_app_python()` 自愈：检测到环境不符时自动切到生产栈解释器重跑。

**验证**：在 PowerShell（Anaconda Python）下重跑，
`verify_prod_stack.py` → **6/6 通过**，`demo_security_cases.py` → **19/19 通过**。
若仍遇到环境异常，也可直接用项目解释器显式运行：
`C:/Users/ivy/.workbuddy/binaries/python/versions/3.13.12/python.exe docs/security/verify_prod_stack.py`。

## 6. 现场汇报怎么讲

> 「生产部署这一步，我在本机真实起了一套生产栈：Nginx 1.28 加自签 TLS、Waitress 生产 WSGI、
> Django 关闭 DEBUG、MySQL 8.4.7，和 Linux 生产用同一份 Nginx 安全配置。`bash prod_stack_ctl.sh verify`
> 现场跑出 6/6 通过：80 跳 443、CSP/HSTS、安全 Cookie、静态文件、登录网关 429 限速、`check --deploy`
> 零警告，全部是真实 HTTPS 请求。因为课程环境没有公网服务器和域名，这套栈监听本机、未对外公网；
> 拿到服务器后 `sudo bash deploy.sh` 即可按同一套配置上线。」

## 7. 相关文件

| 文件 | 用途 |
|---|---|
| `prod_stack_ctl.sh` | 生产栈一键启停/验收脚本 |
| `verify_prod_stack.py` | 6 条生产验收脚本（真实 HTTPS） |
| `production_stack_acceptance.txt` | 6/6 实测验收输出 |
| `demo_security_cases.py` / `demo_security_cases_output.txt` | 现场安全用例真打脚本与 19/19 实测输出 |
| `go_live_checklist.md` | 公网部署行动清单（4 项前置怎么弄、两种执行方式、排障） |
| `deployment_manual.md` / `deploy_commands.md` / `deploy.sh` | 面向公网 Linux 的部署手册、命令清单与一键脚本 |
