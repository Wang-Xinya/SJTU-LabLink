# E 模块（安全测试与部署）现场演示讲稿与操作手册

> 面向课程答辩/中期汇报现场演示。配合 `demo_dashboard.html`（演示面板）、
> `demo_security_cases.py`（安全用例真打脚本）、`deploy.sh`（一键部署脚本）使用。
> 所有命令均已在 2026-12-27 本机实测通过，输出样例见 `demo_security_cases_output.txt`
> 与 `deploy_dry_run_output.txt`。

---

## 一、演示前 5 分钟准备清单

| 项目 | 需要什么 | 怎么确认 |
|---|---|---|
| 演示面板 | 浏览器打开 `docs/security/demo_dashboard.html` | 能看到「0 / 0 / 0」「0 issues」「70 / 70」三张卡片 |
| 原始报告 | 面板底部链接可点开 `bandit_report.html`、`zap_report.html` | 点击后新标签页能打开 |
| 数据库 | 本地 MySQL 8.4（端口 13306） | 脚本会自动检测并启动；若已启动则直接复用 |
| Python 环境 | Python 3.13 + Django 5.2 + mysqlclient | `python -c "import django; print(django.get_version())"` 输出 `5.2.20` |
| 终端 | 能运行 python 与 bash（Windows 用 Git Bash / PowerShell） | 进入项目根 `SJTU-LabLink` |
| 字体/投屏 | 终端字号调大、浏览器缩放 110%~125% | 后排能看清 429 / 403 / CSP 关键字 |
| 备用截图 | 面板、实测输出 txt、PPT 第 6 页起 | 万一环境异常可直接展示静态结果 |

**演示目录路径**：`SJTU-LabLink/docs/security/`，以下命令默认在**项目根目录 `SJTU-LabLink`** 执行。

---

## 二、演示总览与节奏

| 场次 | 内容 | 用时 | 核心一句话 |
|---|---|---|---|
| 第一场 | Bandit / ZAP 报告 + 加固前后对比表 | 2~3 min | 「静态 0 issues、动态 0 高危，三类加固项 100% 闭环」 |
| 第二场 | 现场真打 HTTP：安全头、CSRF、429、越权 | 3~4 min | 「不是看报告，是现场让系统把攻击挡回去」 |
| 第三场 | `sudo bash deploy.sh --dry-run` | 2~3 min | 「14 条部署命令封装成 10 步一键脚本，先预演零改动」 |

- **3 分钟极简版**：只讲第一场对比表 + 第二场 429 与越权 + 第三场 dry-run 结尾。
- **10 分钟完整版**：按上表完整走一遍，并回答提问。

---

## 三、第一场：Bandit / ZAP 报告与加固前后对比

### 操作
1. 打开 `demo_dashboard.html`，停在顶部三张 KPI 卡片。
2. 指着「加固前后对比」表讲，然后现场点开 `bandit_report.html` 与 `zap_report.html` 佐证。
3. 翻到 `test_cases.md`（46 条用例）与 `test_plan_and_report.md`（70/70 通过）作交叉印证。

### 讲解词（可直接照读）
> 「我负责的是 E 模块：安全测试与部署。先看结论：**Bandit 静态扫描 0 issues，ZAP 动态扫描高危 0、中危 0、低危 0**，全部 70 项自动化测试通过，`manage.py check --deploy` 零警告。
>
> 这张表是加固前后的对比。首轮 ZAP 扫出三类可加固项：**CSP 响应头缺失 16 条中危、Server 头泄露版本 16 条低危、Cookie 缺 HttpOnly 5 条低危**。我们加了 `SecurityHeadersMiddleware` 注入严格同源 CSP、把 Server 头改成中性的 `LabLink`、打开 `CSRF_COOKIE_HTTPONLY`，复扫 9,915 个请求后三类全部归零。剩下的 154 条都是 Informational 信息类，是扫描器的探测记录，不是漏洞。
>
> Bandit 这边有两条 B105 低危误报：一条是审核导师注册后清空暂存密码哈希，一条是 DEBUG 模式下的本地占位密钥，生产环境没注入密钥会直接抛异常拒绝启动。两条都按规范加了 `# nosec B105` 并写明原因，最终 0 issues。
>
> 所以我们的结论是：**未发现 SQL 注入、XSS、CSRF 缺失、路径穿越、认证绕过等高危漏洞**，与项目 SEC-01 到 SEC-08 的安全设计一致。」

### 老师可能追问
- **「154 条 Informational 要不要处理？」** → 不需要。它们是 UA Fuzzer、会话识别、模板转义核查等扫描探测记录，无可执行利用；我们在 `scan_summary.md` 逐类做了核对结论。
- **「为什么 CSP 用这么严格的 `default-src 'self'`？」** → 站点只加载同源静态文件 `site.css` 和 `advisor-registration.js`，没有内联脚本/样式，因此同源白名单不影响功能，却能拦住外部注入脚本。

---

## 四、第二场：现场真打 HTTP 演示安全用例

### 操作（一条命令跑完全部 19 项）
```bash
python docs/security/demo_security_cases.py
```
脚本会在本机起一个真实 WSGI HTTP 服务，用 `http.client` 发送真实 HTTP 请求，走完整的 Django 中间件、CSRF、缓存限速、权限校验链路，并以生产安全配置（`DEBUG=0`）运行。演示数据（学生 A/B、导师、管理员、一条属于学生 B 的申请）会自动幂等创建，重复运行不报错。

### 现场看到的 4 段输出与讲解词

**① 生产安全响应头与安全 Cookie（对应 ST-13 / SEC-07）**
```
Content-Security-Policy : default-src 'self'; script-src 'self'; ...
Strict-Transport-Security : max-age=31536000
X-Frame-Options : DENY    X-Content-Type-Options : nosniff
Server : LabLink
Set-Cookie : csrftoken=...; HttpOnly; SameSite=Lax; Secure
HTTP 请求强制 301 跳转 HTTPS
```
> 「这是登录页的真实响应头：CSP 限制只加载同源资源，HSTS 强制一年 HTTPS，X-Frame-Options=DENY 防点击劫持，Server 头不再暴露框架和 Python 版本；Cookie 同时带 HttpOnly、Secure、SameSite=Lax，防脚本读取、防明文传输、防跨站携带。用 HTTP 访问会 301 跳到 HTTPS。」

**② CSRF 拦截（对应 ST-06 / SEC-03）**
```
POST /accounts/login/ （不带 X-CSRFToken） -> 403
POST /accounts/login/ （带正确 X-CSRFToken） -> 302
```
> 「同样一个登录 POST，不带 CSRF token 直接 403 拒绝，带上合法 token 才 302 跳转首页。这证明所有写操作都被 `CsrfViewMiddleware` 保护，防止跨站请求伪造。」

**③ 登录限速 429（对应 ST-15 / SEC-08）**
```
第  1 次错误登录 -> 200
第 20 次错误登录 -> 200
第 21 次错误登录 -> 429  Retry-After=300s
状态码统计：{200: 20, 429: 1}
写入 login_limited 审计事件
```
> 「同一来源连续 21 次错误登录：前 20 次放行，第 21 次返回 **429 Too Many Requests** 并带 `Retry-After: 300`，页面提示『登录尝试过多』，同时写一条 `login_limited` 审计事件。既挡暴力破解，又不泄露账号是否存在。上线后 Nginx 还会再加一层 `limit_req` 网关限速（10 次/分钟、burst 5），应用层与网关层双保险。」

**④ 越权访问被拒（对应 ST-04 / SEC-02）**
```
学生访问 /accounts/manage/      -> 403
学生访问 /accounts/audit/       -> 403
学生访问 /applications/review/  -> 403
学生 A 访问学生 B 的申请 /applications/1/ -> 404
学生 B 访问自己的申请           -> 200
未登录访问 /applications/ -> 302 Location=/accounts/login/?next=...
```
> 「学生登录后会 `platform_admin_required` / `advisor_required` 挡住管理页、审计页和导师审核页，全部 403；学生 A 访问学生 B 的申请详情返回 404，用 `visible_to()` 按所属关系过滤，连『这条申请是否存在』都不泄露；而本人访问自己的申请是 200，说明不是路由坏了。未登录访问受保护页则 302 跳登录。」

### 讲解要点
- 强调「**这不是静态报告，是现场真实 HTTP 请求**」，状态码和响应头都是刚才实时打出来的。
- 每讲一个用例，顺口报出对应测试编号（ST-13 / ST-06 / ST-15 / ST-04），与 `test_cases.md` 对齐。
- 结尾报汇总：**19/19 项现场演示通过**。

---

## 五、第三场：`sudo bash deploy.sh --dry-run` 一键部署预演

### 操作
- **Linux 服务器（答辩现场若有 Linux 环境）**：
  ```bash
  cd docs/security
  sudo bash deploy.sh --dry-run
  ```
- **Windows 本机（当前环境，Git Bash / PowerShell 均可）**：
  ```bash
  cd docs/security
  bash deploy.sh --dry-run
  ```
  说明：`--dry-run` 模式不会真的调用 `sudo`，所以 Windows 下用 `bash` 即可完整演示；所有 `sudo` 命令只打印不执行，系统零改动。

- 想换域名预演：`DOMAIN=lablink.example.edu.cn bash deploy.sh --dry-run`。
- 静态对照输出：`deploy_dry_run_output.txt`。

### 讲解词
> 「部署这部分我把 `deploy_commands.md` 里的 14 个命令块封装成了一个 `deploy.sh`，支持 `--dry-run` 和 `--help`，开启 `set -euo pipefail` 任一步出错即停。现在跑的是预演模式，所有步骤只打印不执行，不改动系统。
>
> 大家看这 10 步：前置软件与运行账号 → MySQL 最小权限账号 → 代码与虚拟环境 → `/etc/lablink/env` 密钥文件（600 权限）→ migrate/collectstatic/check --deploy → systemd 托管 Gunicorn → Certbot 申请 TLS + Nginx 配置（含 `server_tokens off`、HSTS、网关 `limit_req` 限速）→ 6 条 curl 验收 → 备份/更新模板 → 回滚模板。
>
> 关键的三项安全加固都写进去了：Nginx 关闭 `server_tokens`，全站 HTTPS + HSTS，登录接口 `limit_req zone=lablink_login burst=5 nodelay; limit_req_status 429`。真实部署只需在有公网 IP、域名和 SSH 的 Linux 服务器上执行 `sudo bash deploy.sh`，按提示填 MySQL 密码即可；脚本会自动生成 64 位 `SECRET_KEY` 并写入 600 权限的环境文件。」

### 老师可能追问
- **「为什么用 `--dry-run` 而不是真部署？」** → 当前课程环境没有公网 Linux 服务器、正式域名和 TLS 证书，无法完成真实的 Certbot 签发与公网访问；用 dry-run 完整校验脚本语法、流程顺序和参数注入，避免在未授权环境改动系统。真实部署命令与差异已写进 `deployment_manual.md` 与 `deploy_commands.md`。
- **「HSTS 和 HTTPS 跳转在哪一层做？」** → 两层：Nginx `listen 80` 301 跳 443、443 加 `Strict-Transport-Security`；Django 生产配置同时有 `SECURE_SSL_REDIRECT` 和 `SECURE_HSTS_SECONDS=31536000`，`LABLINK_TRUST_PROXY_SSL_HEADER=1` 配合 Nginx 的 `proxy_set_header X-Forwarded-Proto https;` 避免 TLS 在反代终止、HTTP 回源时无限 301。
- **「密钥和数据库密码怎么管？」** → 不进代码仓库：运行时生成 `SECRET_KEY`，与其他敏感项一起写入 `/etc/lablink/env`（chmod 600、属主 `lablink`）；数据库账号只授予该库 CRUD/DDL 最小权限。

---

## 六、应急预案

| 情况 | 处理 |
|---|---|
| 本地 MySQL 起不来 | 脚本在 Windows 下会自动调用 `tools/local_mysql.py` 启动；仍失败则直接展示 `demo_security_cases_output.txt` 实测输出 |
| 终端没有 `sudo` | `--dry-run` 不需要 sudo，用 `bash deploy.sh --dry-run` |
| 现场断网 | 三场演示全部本地运行，不依赖网络；面板是本地静态页 |
| 时间被压缩 | 第一场讲对比表 + 第二场只跑脚本报 429/403/404 + 第三场 dry-run 结尾 |
| 投屏看不清 | 浏览器/终端放大，或直接用 `demo_dashboard.html` 的 KPI 卡片与大字号对比表 |

---

## 七、一页速查命令卡（现场可直接复制）

```bash
# 在 SJTU-LabLink 项目根目录执行

# 第一场：打开演示面板（双击 docs/security/demo_dashboard.html）

# 第二场：安全用例现场真打（19/19 PASS）
python docs/security/demo_security_cases.py

# 第三场：一键部署预演（Linux 加 sudo；Windows 用 bash）
sudo bash docs/security/deploy.sh --dry-run
```

> 自动化测试 70/70、`manage.py check --deploy` 零警告的实测记录见 `test_plan_and_report.md`；
> 若需在现场重跑，请先注入 `LABLINK_SECRET_KEY` 与 `LABLINK_MYSQL_PASSWORD`（由 `deploy.sh` 自动写入 `/etc/lablink/env`）。

---

## 八、交付物索引

| 文件 | 用途 |
|---|---|
| `demo_dashboard.html` | 现场演示面板（对比表 + 报告入口） |
| `demo_guide.md` | 本讲稿与操作手册 |
| `demo_security_cases.py` | 安全用例真打脚本（19 项） |
| `demo_security_cases_output.txt` | 安全用例实测输出样例 |
| `deploy.sh` | 一键部署脚本（10 步，支持 --dry-run） |
| `deploy_dry_run_output.txt` | dry-run 预演输出样例 |
| `bandit_report.html` / `.txt` | Bandit 静态扫描报告 |
| `zap_report.html` / `.md` / `.json` | ZAP 动态扫描报告 |
| `scan_summary.md` | 扫描汇总与加固前后对比 |
| `test_cases.md` | 30 功能 + 16 安全用例表 |
| `test_plan_and_report.md` | 测试计划与测试报告 |
| `deployment_manual.md` / `deploy_commands.md` | 部署手册与可执行命令清单 |
