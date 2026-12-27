# 公网部署行动清单：需要你做什么 / 我做什么

> 目标：把 SJTU LabLink 部署到公网域名，浏览器可访问、HTTPS 证书可信、6 条验收通过。
> 当前状态：**代码与脚本已全部就绪**，唯一缺的是外部资源（服务器、域名、凭据）。
> 配套：[部署手册](deployment_manual.md) · [命令清单](deploy_commands.md) · [一键脚本](deploy.sh) · [本机生产栈记录](production_stack_local.md)

---

## 一、结论先说：你需要做的只有 4 件事

| # | 需要你提供 | 具体要求 | 为什么必须你来做 |
|---|---|---|---|
| 1 | **一台公网 Linux 服务器** | Ubuntu 22.04/24.04，x86_64，有公网 IP，`root` 或可 `sudo`，**安全组/防火墙放行 80 和 443** | 需要账号与付费/申请主体，我无法代为开通 |
| 2 | **一个正式域名 + DNS 管理权** | 能添加一条 **A 记录**指向服务器公网 IP；域名需能通过公网解析 | 需要域名注册商/学校 DNS 的管理权限 |
| 3 | **SSH 登录方式** | 服务器 IP、SSH 端口、用户名、密钥文件或密码；确认能 `ssh` 上去 | 凭据属于你，需你授权给我或自己执行 |
| 4 | **两项口令决策** | MySQL root 密码（Ubuntu 默认 auth_socket 免密可留空）；管理员账号 `ADMIN_USER` / `ADMIN_PASSWORD` | 敏感凭据不进仓库，由你设定 |

> 除此之外**没有别的了**。Python、Django、Nginx、Gunicorn、MySQL、TLS 证书、限速、安全头、
> systemd 服务、验收命令——脚本全部自动完成。

### 域名和服务器可以怎么来（课程场景的低成本选项）

- **服务器**：学校/实验室提供的云主机；腾讯云/阿里云「学生机/云+校园」；或云厂商免费额度机型。
  只要满足上表第 1 条即可，**不需要高配置**（1C1G/2G 足够跑 3 个 Gunicorn worker）。
- **域名**（任选其一，都能签 Let's Encrypt 证书）：
  - 向学校/实验室申请一个二级域名（如 `lablink.<实验室域>`）——最正规，推荐；
  - 自己注册一个域名（任意注册商）；
  - 免费动态域名服务（DuckDNS 等）；
  - **免 DNS 的通配符域名** `sslip.io` / `nip.io`：如服务器 IP 是 `1.2.3.4`，直接用
    `1.2.3.4.sslip.io`，无需配置 A 记录，适合课程演示（Let's Encrypt 对这类共享后缀有速率限制，
    偶尔需重试或换 `SKIP_CERTBOT` 方案）。

---

## 一·补充｜这 4 项到底去哪弄，弄到后给我什么

> 上面那张表是「要求清单」，这一节是「去哪找 + 怎么操作」的手把手版。
> 除了第 4 项是你自己拍板定的口令，前 3 项都要去某个地方**开通或申请**，不是在电脑上翻文件就能找到的。

### 1. 公网 Linux 服务器 —— 去「云厂商控制台」开通，或问导师要

**先试最省事的**：直接问导师 / 助教 / 实验室管理员「有没有一台能用的云主机或服务器」。
课程项目通常能借到，一句话的事，还不用自己付钱。

**没有就自己开一台**（任选一家，流程几乎一样）：
1. 打开腾讯云 / 阿里云 / 华为云官网，登录（需实名认证）；
2. 搜「云服务器 CVM」或「ECS」，点「新建 / 立即购买」；
3. 镜像选 **Ubuntu 22.04 或 24.04**，配置选最低档 **1 核 2G**，计费选「按量付费」或「学生机 / 云+校园」；
4. 下单开通后，进「实例列表 / 控制台」就能看到 **公网 IP**；
5. 在同一页面找「**安全组 / 防火墙**」，添加入站规则放行 **80、443**（SSH 的 22 一般默认已放行）。

> 免费额度也可考虑：Oracle Cloud Always Free、GitHub 学生包里的云额度（若有学生认证）。
> 注册可能要信用卡、且需要抢额度，课程演示场景下不如按量付费最低配省事。

**弄到后发我这 4 个值**（可以直接照这个格式填）：
```
公网 IP : 1.2.3.4
SSH 端口: 22
登录用户: ubuntu        （Ubuntu 云镜像常见；有的厂商是 root）
登录凭据: 密钥文件 C:/Users/.../xxx.pem   或   密码
```

### 2. 正式域名 + DNS —— 去「域名注册商」买，或去「学校 DNS」申请，或干脆不买

| 路线 | 去哪办 | 具体怎么操作 |
|---|---|---|
| 最正规 | 学校 / 实验室 IT 或导师 | 申请一个二级域名，如 `lablink.<实验室域>`，请管理员**加一条 A 记录指向公网 IP** |
| 自己买 | 阿里云万网 / 腾讯云域名 / Cloudflare | 搜一个便宜后缀（`.top`、`.xyz`、`.com`），下单后进「域名解析 / DNS 管理」→「添加记录」→ 类型 **A**、主机记录 `@` 或 `lab`、记录值填**公网 IP** → 保存，等几分钟生效 |
| 免费域名 | DuckDNS 等 | 注册后领一个 `xxx.duckdns.org`，在页面上把 IP 填成你的公网 IP |
| **完全不买、不配 DNS** | `sslip.io` | 直接用 `<公网IP>.sslip.io`，例如 `1.2.3.4.sslip.io`，天生就解析到该 IP |

> **给课程演示的推荐组合**：按量付费最低配 Ubuntu 云主机 + `sslip.io` 免 DNS 域名。
> 不用买域名、不用配 A 记录，Let's Encrypt 也能签证书。

**弄到后发我**：域名字符串一行即可，例如 `lablink.example-lab.cn` 或 `1.2.3.4.sslip.io`；
并说一句「A 记录已加」或「用 sslip.io，无需 A 记录」。

### 3. SSH 登录方式 —— 就在云主机控制台里，不用另外找

- 云主机控制台的「实例详情 / 连接信息」页会直接显示**登录用户名**和**连接方式**；
- 密码忘了就在控制台点「重置密码」；用密钥的话在「密钥对」里创建/绑定并下载 `.pem` 文件；
- 本机先自测一次能否连上（Windows 用 PowerShell / Windows Terminal / Git Bash 都行）：
  ```bash
  ssh ubuntu@1.2.3.4
  ```
  能出现服务器命令行就说明通了。

**弄到后发我**：第 1 项那 4 个值，再加一句 **「我授权你连接这台服务器」**。
> 建议走方式 B 自己敲命令，密码就不必贴进聊天；若走方式 A 让我远程部署，才需要把凭据给我。

### 4. 两项口令决策 —— 不用「去找」，你自己定就行

这两项不是现成的信息，是**你拍板设定**的值，不需要去任何地方找：

- **MySQL root 密码**：Ubuntu 装的 `mysql-server` 默认 root 用 `auth_socket` 免密登录，
  **留空即可**（命令里 `MYSQL_ROOT_PASS=''`）。如果你的服务器已经设过 root 密码，把那个密码填进去。
- **管理员账号**：随手起一个，例如 `ADMIN_USER=labadmin`、邮箱 `labadmin@<你的域名>`、
  `ADMIN_PASSWORD` 用 16 位以上随机串。它是部署后登录后台用的超级管理员，不是 GitHub 或云账号。

> 口令类信息**不要写进仓库或文档**，也不要贴进聊天记录；走方式 B 时直接在服务器命令行里填最安全。

### 如果明天汇报前这 4 项拿不到

不用硬凑。课程答辩场景下这完全可以如实说明：
- 本机生产栈已真实跑通 **6/6 验收**（见 [production_stack_local.md](production_stack_local.md)），
  `deploy.sh --dry-run` 10 步预演通过，`check --deploy` 零警告；
- 公网上线属于**后续工作**，缺的是服务器/域名/SSH 这类外部资源，脚本与手册都已备好，
  拿到资源后按方式 B 三条命令即可完成。

---

## 二、两种执行方式，你选一种

### 方式 A：把 SSH 给我，我远程帮你部署（你只需 4 项信息 + 一句确认）
你把第 1–4 项信息发我，我会：
1. 先 `ssh` 探通与只读检查（系统版本、80/443 是否空闲、DNS 是否已解析）；
2. `scp` 上传 `deploy.sh`，按你的域名与口令设置环境变量；
3. 执行 `DOMAIN=<域名> sudo bash deploy.sh`，逐步回报输出；
4. 跑 `verify` 类验收（HTTPS 跳转、CSP/HSTS、安全 Cookie、静态文件、429 限速、`check --deploy`）；
5. 把实测日志整理成部署证据，写回交付文档。

> 需要你明确授权我连接该服务器。凭据只在本次会话使用，不写入任何仓库或文档。

### 方式 B：你自己敲 3 条命令（推荐，最省沟通）
```bash
# 1) 本地把脚本传到服务器
scp docs/security/deploy.sh <用户名>@<服务器IP>:/root/

# 2) SSH 登录后，设置域名与管理员口令并一键部署
ssh <用户名>@<服务器IP>
sudo DOMAIN=<你的域名> ADMIN_USER=admin ADMIN_EMAIL=admin@<你的域名> \
     ADMIN_PASSWORD='<强口令>' MYSQL_ROOT_PASS='<root密码或留空>' \
     bash deploy.sh

# 3) 部署完成后，脚本会自动跑第 8 步验收；也可单独核对
curl -I https://<你的域名>/accounts/login/
```
> 变量写在 `sudo` **之后**是 sudo 自带的变量赋值语法，不依赖 `SETENV` 权限，最通用。
> 若你已 `su` 到 root，则直接 `DOMAIN=<域名> ... bash deploy.sh` 即可。

**可选开关**（写在命令前即可）：
- `INSTALL_MYSQL_SERVER=0 DB_HOST=<RDS地址>`：用外部 MySQL，不在本机装服务端；
- `SKIP_CERTBOT=1 CERT_CRT=/path/fullchain.pem CERT_KEY=/path/privkey.pem`：已有机构证书时跳过自动签发；
- 不设 `ADMIN_*`：跳过创建超级管理员，部署后手工执行 `createsuperuser`。

---

## 三、部署前必须确认的 3 个硬条件（否则会中途报错）

脚本已内置防呆，但提前确认更省事：

1. **DNS 生效**：`getent ahostsv4 <你的域名>` 能解析出服务器公网 IP（脚本步骤 7 会检查）；
2. **80 端口空闲且可达**：Certbot `standalone` 模式临时占用 80 做验证，此时 Nginx 还没启动；
   云厂商**安全组必须放行 80/443**，否则证书签发失败；
3. **服务器能访问 GitHub 与 apt 源**：步骤 3 要 `git clone` 仓库，步骤 1/7 要 `apt install`。
   若服务器在国内访问 GitHub 不稳，可先在本地把 `SJTU-LabLink` 打包上传，再用
   `APP_DIR` 指向已解压目录（脚本检测到 `src/manage.py` 存在会跳过 clone）。

---

## 四、部署完成后怎么算「真的成了」

脚本第 8 步自动跑，人工再核一遍（与《部署手册》第 6 节一致）：

| 检查 | 期望 |
|---|---|
| `curl -I http://<域名>/` | 301 → `https://` |
| `curl -I https://<域名>/accounts/login/` | 200 + CSP / HSTS / `X-Frame-Options: DENY` / `nosniff` / `Server: nginx`（无版本） |
| `Set-Cookie` | `HttpOnly; Secure; SameSite=Lax` |
| `https://<域名>/static/site.css` | 200 |
| 连续高频 POST `/accounts/login/` | 出现 429（网关 `limit_req`） |
| `systemctl is-active lablink nginx mysql` | 均 `active` |
| `check --deploy` | 0 warnings |

浏览器打开 `https://<域名>` 能登录、能提交申请、管理员/导师页面按角色可见，即为上线完成。

---

## 五、常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| `DOMAIN 仍是占位域名` | 忘填域名 | 按方式 B 加 `DOMAIN=...` |
| `域名无法解析` | A 记录未生效 | 等 DNS 生效或换 `sslip.io` 免 DNS 方案 |
| `80 端口已被占用` | 已有 Web 服务 / 安全组 | 停掉占用服务；或 `SKIP_CERTBOT=1` 用已有证书 |
| Certbot `Challenge failed` | 80/443 未放行、DNS 指向错误 | 检查安全组与 A 记录，重跑证书签发 |
| `pip install mysqlclient` 失败 | 缺编译依赖 | 脚本已补 `default-libmysqlclient-dev` 等；确认 apt 源可用 |
| `git clone` 超时 | 服务器访问 GitHub 不稳 | 本地打包上传 + `APP_DIR` 指向已有目录 |
| 访问出现无限 301 | 代理头没被信任 | 脚本已写 `/etc/lablink/env` 的 `LABLINK_TRUST_PROXY_SSL_HEADER=1` 与 Nginx `X-Forwarded-Proto https`，核对两者是否一致 |
| 静态文件 404 | `collectstatic` 未执行 / Nginx alias 路径不符 | 步骤 5 已执行；核对 `APP_DIR` 与 `alias` |

---

## 六、我已经做完、你不用再操心的部分

- `deploy.sh` 已修健壮：补齐 MySQL 服务端与 `mysqlclient` 编译依赖、`createsuperuser` 改为非交互 `--noinput`、
  Certbot 前置检查（域名解析/80 空闲）、`SKIP_CERTBOT` 与 `INSTALL_MYSQL_SERVER` 开关、占位域名防呆；
- `src/config/settings.py` 补齐 `SECURE_HSTS_INCLUDE_SUBDOMAINS` / `SECURE_HSTS_PRELOAD`，`check --deploy` 实测 0 warnings；
- 本机已真实跑通等价生产栈与 6/6 验收（见 [production_stack_local.md](production_stack_local.md)），
  证明同一套配置在生产模式下可正常运行；
- 部署手册、命令清单、备份/回滚模板、验收清单均已就绪。

**所以：只要你把服务器 + 域名 + SSH 给我（方式 A），或自己按方式 B 敲 3 条命令，公网部署就能完成。**
