# 华为云服务器部署手把手指南（SJTU-LabLink）

> 配套材料：`Django项目部署-华为云服务器.pptx`（25 页）、`go_live_checklist.md`、
> `deployment_manual.md`、`deploy_commands.md`、`deploy.sh`。
> 本文按 PPT 的顺序走，把 **PPT 里没展开、你大概率不会的操作** 逐项讲清楚，
> 并给出与本项目一键脚本的对接方式。

---

## 0. 先读：PPT 与本项目方案怎么配合

| PPT 章节 | 讲什么 | 你要不要照做 |
|---|---|---|
| P2–P7 | 购买 ECS、逐项配置 | **照做**（第 1 步），但区域选择有重要调整，见 1.2 |
| P8–P9 | CloudShell 远程登录 | **照做**（第 3 步），学会怎么连上服务器 |
| P10–P11 | WinSCP 传文件 | **照做**（第 4 步），但我们只需传 **1 个文件** |
| P12–P15 | 手工装 pip 源 / venv / Django / MySQL | 不用做，`deploy.sh` 已自动完成且更完整 |
| P16–P18 | `runserver 0.0.0.0:80` 直接跑 | **不要做**：开发服务器不能用于生产，无 HTTPS、无守护进程 |
| P19–P24 | uWSGI + Nginx（仅 HTTP） | 理解原理即可；本项目用 **Gunicorn + Nginx + systemd**，并由 `deploy.sh` 自动配置 |
| P25 | `collectstatic` 收集静态文件 | 已包含在脚本第 5 步 |

**一句话**：PPT 教你「怎么买、怎么连、怎么传」，这部分照做；
后面「装环境、起服务、配 Nginx、签证书」全部交给 `deploy.sh`，
它比 PPT 多了 systemd 常驻、HTTPS/HSTS、安全响应头、网关限速、最小权限数据库账号和验收命令。

### 架构对照
```
PPT:        浏览器 -> Nginx(80) -> uwsgi.sock -> Django(runserver 也能直接顶 80)
本项目:     浏览器 -> Nginx(80 跳 443, TLS/HSTS/限速/安全头)
                    -> Gunicorn(systemd 常驻, 127.0.0.1:8000)
                    -> Django 5.2 (DEBUG=0) -> MySQL 8.4
```
`deploy.sh` 已把 PPT 里手工写的 `uwsgi.ini` / `sites-available` 配置全部等价实现并加固。

---

## 1. 第 1 步：购买弹性云服务器（PPT P2–P7）

### 1.1 先做的事（PPT 没提）
1. 打开 <https://www.huaweicloud.com/> → **注册** → 用手机号/邮箱注册账号；
2. 完成 **实名认证**（控制台右上角账号名 →「账号中心」→「实名认证」，个人选「个人认证」，
   用身份证 + 人脸识别，通常几分钟通过）。**不实名认证不能购买 ECS**；
3. 账户充值或有代金券：PPT 配置约 `¥0.15/小时`（ECS）+ `¥0.64/GB`（流量），
   课程演示几小时通常几块钱。记得最后**释放实例**，否则按小时持续扣费。

### 1.2 进入购买页（PPT P2）
控制台 → 左上角「☰ 服务列表」→ 搜索「弹性云服务器」→ 进入「云服器控制台」
→ 右上角「**购买弹性云服务器**」→ 选「**自定义购买**」（不要「快速购买」，
因为自定义才能选 Ubuntu 镜像和公网 IP）。

### 1.3 逐项配置（PPT P3–P7 的红框，逐项解释）

| 配置项 | PPT 选的值 | 你应该怎么选 / 为什么 |
|---|---|---|
| **计费模式** | 按需计费 | 课程演示选「按需计费」，用完即释放；包年包月更便宜但不灵活 |
| **区域** ⚠️ | 华北-北京四 | **关键改动，见下方 1.4**。若时间紧，改选「中国香港」或「亚太-新加坡」 |
| 可用区 | 随机分配 | 保持默认即可 |
| **CPU 架构** | x86 计算 | 保持默认（鲲鹏是 ARM，部分 Python 包无预编译 wheel，会踩坑） |
| **实例规格** | 实例筛选 1vCPUs / 2GiB，选「通用入门型 T6 `t6.medium.2`」（¥0.10/小时） | 1核2G 足够跑 Nginx + 3 个 Gunicorn worker + MySQL 8.4；别选 1G 内存，MySQL + 编译 `mysqlclient` 会 OOM |
| **镜像** | 公共镜像 → **Ubuntu 22.04 server 64bit** | 必须 Ubuntu 22.04/24.04，`deploy.sh` 的 apt 命令基于 Debian 系；别选 CentOS/Huawei Cloud EulerOS |
| 主机安全防护 | 基础防护（免费一个月） | 可保持勾选，不影响部署 |
| **系统盘** | 通用型 SSD 40 GiB | 40G 够用；「开启备份/云备份」是单独计费项，**课程演示建议取消勾选**，否则多一笔费用 |
| **网络 / VPC** | `vpc-default(192.168.0.0/16)`、`subnet-default`、自动分配 IP 地址 | 全部保持默认，不要新建 VPC，避免额外网络配置 |
| **安全组** | `Sys-FullAccess` | PPT 选的是「全放通」，能跑通但不安全。⚠️ **部署完成后务必按第 2 步收紧**，见下 |
| **弹性公网 IP** | 现在购买 / 静态 BGP / **按流量计费** / 带宽 5 Mbit/s | 照 PPT 选，按流量计费对演示最省钱；带宽 5M 足够；「随实例释放」保持勾选，避免留下闲置 IP 收费 |
| **登录凭证** | 密码 / 用户名 `root` / 自设密码 | 照 PPT 做，**把密码记在备忘录里**（CloudShell 登录、WinSCP 都要用）。用户名固定 `root` |
| 云服务器名称 / 购买量 | `ecs-xxxx` / 1 台 | 随便起个名；勾选协议 →「立即购买」 |

购买提交后出现「**任务提交成功**」→ 点「**返回云服务器列表**」（PPT P7），
等状态变成「**运行中**」，在列表的「IP 地址」列记下 **公网 IP**（形如 `114.116.222.141`）。

> 💰 **成本控制**：上面这套约 `¥0.15/小时 + 流量 ¥0.64/GB`，演示 2–3 小时通常 1–2 元。
> 做完一定回控制台「更多 → 删除/释放」，或至少「关机」（关机仍可能收磁盘/IP 费用）。

### 1.4 ⚠️ 最关键的一处：区域与 ICP 备案（PPT 完全没讲）

华为云官方文档明确：**使用中国大陆节点服务器对外提供 Web 服务，必须完成 ICP 备案，
否则会被阻断**；连「只通过公网 IP 访问」也需要备案。备案流程是
「华为云初审 1–2 工作日 → 工信部短信核验（24 小时内）→ 管局审核 1–20 工作日」，
且需要域名实名认证、人脸核验、备案服务码等材料。**课程 ddl 内基本来不及。**

三条路线，按推荐度排序：

| 路线 | 做法 | 能否签 Let's Encrypt 证书 | 适合 |
|---|---|---|---|
| **A（推荐）改选非大陆区域** | 购买时区域选「**中国香港**」/「亚太-新加坡」，其余配置不变 | ✅ 能，`deploy.sh` 自动签 | 想真跑通公网 HTTPS 演示 |
| **B 大陆区域 + 等备案** | 保持华北-北京四，先提交备案，期间用非 80/443 端口或本机栈演示 | 备案完成后才能签 | 有 2–3 周时间、需要正式域名 |
| **C 不公网** | 沿用已跑通的本机生产栈 6/6 验收 + `deploy.sh --dry-run` | — | 明天就要汇报 |

选 A 时，`DOMAIN` 可以直接用 **`<公网IP>.sslip.io`**（如 `114.116.222.141.sslip.io`），
**不用买域名、不用配 DNS A 记录、不用备案**，Certbot 也能正常签发。
若买了正式域名，则在域名注册商的「解析设置」加一条 **A 记录 → 公网 IP**，等 `ping 域名` 能解析再部署。

> 官网依据：<https://support.huaweicloud.com/icp_faq/icp_05_0145.html>、
> <https://support.huaweicloud.com/icp_faq/icp_05_0102.html>、
> <https://support.huaweicloud.com/ecs_faq/zh-cn_topic_0167429326.html>

---

## 2. 第 2 步：配置安全组（PPT 没讲，但 `deploy.sh` 必需）

安全组是云服务器的**虚拟防火墙**，默认只放行 22（SSH）。不放行 80/443，Certbot 和网站访问都会失败。

1. 控制台 →「弹性云服务器」→ 点你的实例名 → 上方「**安全组**」页签 → 点安全组名称 →
   「**入方向规则**」→「**添加规则**」；
2. 按下表添加 3 条（协议 TCP，源地址 `0.0.0.0/0` 表示允许所有来源）：

| 优先级 | 策略 | 协议端口 | 源地址 | 用途 |
|---|---|---|---|---|
| 1 | 允许 | TCP: 22 | 建议填**你自己的公网 IP**/32（百度搜「IP」可查） | SSH 登录，收紧后更安全 |
| 1 | 允许 | TCP: 80 | `0.0.0.0/0` | HTTP → HTTPS 跳转、Certbot 签发校验 |
| 1 | 允许 | TCP: 443 | `0.0.0.0/0` | HTTPS 网站访问 |

3. 若沿用 PPT 的 `Sys-FullAccess`（全放通），演示能跑通，但**汇报中不要说这是安全配置**；
   本项目的加固项是应用层的 CSP/HSTS/限速/最小权限数据库账号，网络层收紧是额外的加分项。

**自测**：在自己电脑 PowerShell 执行 `Test-NetConnection <公网IP> -Port 443`，
`TcpTestSucceeded : True` 说明通了；或浏览器打开 `http://<公网IP>` 应看到连接被拒/后续部署后的跳转页。

---

## 3. 第 3 步：远程登录（PPT P8–P9）

### 3.1 用 CloudShell（最简单，不用装软件）
1. 实例列表「操作」列 →「**远程登录**」→ 选「**CloudShell 登录**」；
2. 弹出连接框（PPT P9）：区域自动填好、云服务器选中你的实例、
   选「**公网**」那个 IP、端口 `22`、用户名 `root`、认证方式「密码认证」、
   密码填购买时设的密码 →「**连接**」；
3. 出现 `root@ecs-xxx:~#` 就是连上了。

> 注意：CloudShell **20 分钟无操作会自动断开**，且不保存密码；重连再输一次即可。
> 控制台提示需确保安全组放行来自 CloudShell 代理 IP 的 22 端口（第 2 步已覆盖）。

### 3.2 更顺手：在自己电脑用 SSH
PowerShell / Git Bash 自带 `ssh`：
```bash
ssh root@<公网IP>          # 首次输入 yes 接受指纹，再输密码
```
后面所有命令都在这个黑窗口里敲。Windows 也可装 Windows Terminal / Xshell，效果一样。

### 3.3 你可能会不熟的 Linux 命令（够用就行）
| 命令 | 作用 |
|---|---|
| `pwd` | 看当前在哪个目录 |
| `ls -la` | 列出文件（含隐藏文件） |
| `cd /root` | 切换目录 |
| `sudo <命令>` | 以管理员权限执行（我们登录的是 root，其实可省略） |
| `apt update && apt install -y <包名>` | Ubuntu 装软件 |
| `nano 文件名` | 用最简单的编辑器改文件（Ctrl+O 保存，Ctrl+X 退出）；也可用 `vim` |
| `cat 文件名` | 查看文件内容 |
| `chmod 600 文件` | 改权限（密钥文件常需） |
| `systemctl status lablink` | 看服务是否在运行 |
| `journalctl -u lablink -f` | 实时看应用日志（排障神器） |
| `curl -I https://域名` | 看响应头，验收用 |
| `ss -lntp` | 看哪些端口在监听 |

---

## 4. 第 4 步：把文件传上服务器（PPT P10–P11）

PPT 教的是 **WinSCP**（<https://winscp.net/eng/index.php>）：
下载安装 → 新建站点，文件协议 `SFTP`、主机名填**公网 IP**、端口 `22`、
用户名 `root`、密码填购买时的密码 →「登录」→ 左边是本地文件、右边是服务器目录，
把本地文件夹拖到右侧 `/home/` 即可（PPT P11 的 `/home/mysite`）。

**但我们只需要传 1 个文件**，更快的做法是在本机 PowerShell 里用 `scp`：
```bash
cd C:\Users\ivy\WorkBuddy\2026-12-27-16-42-10\SJTU-LabLink
scp docs/security/deploy.sh root@<公网IP>:/root/
```
提示 `Are you sure you want to continue connecting` 输 `yes`，再输密码。
传完在 CloudShell 里 `ls -la /root/deploy.sh` 确认存在。

> 不要像 PPT 那样把整个项目文件夹上传：`deploy.sh` 会从 GitHub
> 自动 `git clone` 最新代码（含我们已推送的 E 模块全部交付物），
> 上传单文件即可，也避免本地路径与服务器路径不一致。

---

## 5. 第 5 步：真正执行部署

在 CloudShell（或 SSH）里执行，**一条命令**：
```bash
sudo DOMAIN=<你的域名> \
     ADMIN_USER=admin \
     ADMIN_EMAIL=admin@<你的域名> \
     ADMIN_PASSWORD='<自己定的强口令>' \
     MYSQL_ROOT_PASS='' \
     bash /root/deploy.sh
```
说明：
- `DOMAIN`：选路线 A 就填 `<公网IP>.sslip.io`；有正式域名就填已解析到该 IP 的域名；
- `MYSQL_ROOT_PASS`：Ubuntu 的 MySQL root 默认 `auth_socket` 免密，**留空**即可；
  若你按 PPT P15 手动改过 root 密码，则填那个密码；
- `ADMIN_USER` / `ADMIN_PASSWORD`：**自己拍板**，是部署后登录 Django 后台的账号，
  与华为云账号、GitHub 账号无关，不用去哪找；
- 变量写在 `sudo` 之后是 sudo 自带的赋值语法，不依赖 `env_reset` 权限，不会踩 `sudo -E` 的坑。

脚本自动完成 10 步（与 `deploy_commands.md` 一致）：
1. 装 `python3/venv/pip/nginx/mysql-server/curl` 及 `mysqlclient` 编译依赖、创建最小权限运行账号；
2. 建库建账号（`CREATE DATABASE` / `CREATE USER` / `GRANT`）；
3. `git clone` 代码 + 建虚拟环境 + `pip install -r requirements.txt`；
4. 写 `/etc/lablink/env`（600 权限、随机 `SECRET_KEY`、`DEBUG=0`）；
5. `migrate` / `collectstatic` / `check --deploy`、非交互创建管理员；
6. systemd 托管 Gunicorn；
7. Certbot 签 TLS 证书 + 写 Nginx 配置（`server_tokens off`、HSTS、`limit_req` 429、安全头转发）；
8. 6 条 curl 验收；9. 备份与更新；10. 回滚说明。

**只想先看不执行**（汇报演示可用）：
```bash
sudo bash /root/deploy.sh --dry-run     # 只打印 10 步，系统零改动
```

| 开关 | 用途 |
|---|---|
| `INSTALL_MYSQL_SERVER=0` | 服务器已有 MySQL / 用外部数据库时不装 mysql-server |
| `SKIP_CERTBOT=1` | 已有证书时跳过签发（需自行把证书放到 Nginx 配置指定路径） |
| `DB_HOST` / `DB_PORT` / `DB_USER` | 使用外部 MySQL 时覆盖 |

### 5.1 授权 AI 全权操作（你不想敲命令时）

如果你不想自己敲上面那些 Linux 命令，只需把 **公网 IP + root 密码** 发我并说一句
「授权连接部署」，我会用 `docs/security/remote_deploy.py` 通过 SSH 完成剩余全部操作：
只读探测 → 上传 `deploy.sh` → `--dry-run` 复核 → 真实部署 → 6 条验收 → 保存实测日志，
并把日志写回文档、更新 PPT 与交付包、同步 GitHub。凭据只在会话中使用，不写进仓库。

该脚本也可由你自己运行（依赖 `pip install paramiko`）：
```bash
python docs/security/remote_deploy.py --check
python docs/security/remote_deploy.py --host <公网IP> --password '<root密码>' \
    [--domain <域名>] [--admin-password '<强口令>'] [--dry-run-only]
```
密码也支持 `LABLINK_SSH_PASSWORD` 环境变量；日志中所有口令一律脱敏为 `***`。
`--check` 只检查本地工具链不联网；`--dry-run-only` 只上传并预演、不改服务器。

---

## 6. 第 6 步：验收（对应《部署手册》第 6 节）

```bash
curl -I http://<域名>/                       # 301 跳 https
curl -I https://<域名>/accounts/login/       # 200 + CSP/HSTS/X-Frame-Options/nosniff
curl -I https://<域名>/static/site.css       # 200 text/css
systemctl status lablink nginx               # 两个服务 active (running)
sudo /opt/lablink/.venv/bin/python /opt/lablink/src/manage.py check --deploy   # 0 warnings
```
浏览器打开 `https://<域名>` 应看到登录页且证书有效（小锁图标）。
再连续快速 POST 登录接口可触发 **429** 网关限速。

完整验收脚本与实测样例见 `production_stack_acceptance.txt`（本机生产栈 6/6 通过）。

---

## 7. 第 7 步：常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| 网页打不开 / 连接超时 | 安全组没放行 80/443 | 回第 2 步加规则；`ss -lntp` 看服务是否监听 |
| 出现「该网站暂时无法访问」阻断页 | **大陆区域未备案** | 改用非大陆区域（路线 A），或等备案 |
| `certbot` 报 `Challenge failed` / 连不上 | 域名没解析到本机，或 80 被占/被拦 | `ping 域名` 核对 A 记录；`systemctl stop apache2`；确认 80 可达 |
| `pip install mysqlclient` 编译失败 | 缺编译依赖 | 脚本已装 `default-libmysqlclient-dev pkg-config python3-dev build-essential`；若仍失败看 `pip` 报错缺哪个头文件 |
| 502 Bad Gateway | Gunicorn 没起来 | `systemctl status lablink` + `journalctl -u lablink -n 50` |
| 静态文件 404 | 没跑 collectstatic | 脚本第 5 步已做；手工补 `manage.py collectstatic --noinput` |
| HTTPS 后无限 301 跳转 | 反代 TLS 终止后回源被判为 HTTP | 脚本已设 `LABLINK_TRUST_PROXY_SSL_HEADER=1`，对应 `SECURE_PROXY_SSL_HEADER` |
| `No module named 'MySQLdb'` | 用错 Python 解释器 | 见 `production_stack_local.md` 5.1；服务器上用 `/opt/lablink/.venv/bin/python` |
| 想重来 | 脚本可重复执行 | 或按 `deploy_commands.md` 第 10 节回滚；数据库改动前先 `mysqldump` 备份 |

---

## 8. 汇报里怎么讲这一步

> 「公网部署我参考了华为云 ECS 的标准流程：购买 Ubuntu 22.04 实例、CloudShell/SSH 登录、
> SFTP 传文件、配置安全组放行 80/443；然后把《部署手册》里 14 条命令固化成 `deploy.sh`，
> 一条命令完成 Nginx + Gunicorn + MySQL 8.4 的生产栈、Let's Encrypt 证书、HSTS 与网关限速，
> 并用 6 条 curl 命令验收。大陆节点需要 ICP 备案，因此课程演示采用非大陆区域 + sslip.io
> 免 DNS 域名；当前本机等价生产栈已 6/6 验收通过，公网实例作为后续工作。」

若明天还没买到服务器，如实说「公网部署的前置资源（服务器/域名）待申请，脚本与手册已就绪，
本机已用等价生产栈完成 6/6 验收」即可，配合 `deploy.sh --dry-run` 现场演示并不失分。

---

## 9. 做完记得清理

控制台 →「弹性云服务器」→ 实例「更多」→「**删除/释放**」（勾选同时释放弹性公网 IP、
云硬盘），否则按小时持续计费。若做了备案，域名解析也要一并删除。

---

## 相关文件
| 文件 | 用途 |
|---|---|
| `go_live_checklist.md` | 4 项前置怎么弄到手、方式 A/B、验收表、失败排查 |
| `deploy.sh` / `deploy_commands.md` / `deployment_manual.md` | 一键脚本、命令清单、部署手册 |
| `production_stack_local.md` | 本机等价生产栈（6/6 验收）与 Linux 映射 |
| `production_stack_acceptance.txt` | 6/6 实测输出 |
