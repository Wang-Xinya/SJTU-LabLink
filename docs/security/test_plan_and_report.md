# SJTU-LabLink 测试计划与测试报告（E 模块）

| 项目 | 内容 |
|---|---|
| 项目名称 | SJTU-LabLink 本科生科研实验室双选与导师匹配平台 |
| 文档版本 | v1.0 |
| 编制日期 | 2026-12-27 |
| 对应模块 | E：安全测试与部署（测试子项） |
| 代码基线 | `main` 分支 HEAD `d42073b`（A/B/C/D 完成版） |
| 结论 | **通过**：无高/中/低危漏洞，46 条用例（30 功能 + 16 安全）与 70 项自动化测试全部通过；首轮响应头加固项已全部修复并复扫清零 |

---

## 第一部分　测试计划

### 1. 测试目标

1. 验证 A–D 模块交付的功能在 MySQL 8.4 / InnoDB 环境下正确、完整，满足需求规格与状态机约束。
2. 依据前期安全需求分析与威胁建模（SEC-01～SEC-08，见 `docs/implementation.md`），通过静态分析（Bandit）、动态扫描（ZAP）、功能与安全用例、并发测试，核对安全控制是否落实、是否遗漏。
3. 形成可复现、可追溯的测试证据，为服务器部署与《部署手册》提供准出依据。

### 2. 测试范围

| 范围 | 覆盖内容 | 不覆盖 |
|---|---|---|
| 功能 | 账号注册/登录/改密/启停与角色、导师与实验室主页、公告生命周期与搜索筛选、自定义申请表单、申请状态机/名额/通知/审计 | 附件上传（不在本模块范围）、校内统一身份核验 |
| 安全 | 认证与口令、会话与 CSRF、授权与对象级隔离、输入校验与转义、并发与事务一致性、限速、生产安全配置、SAST/DAST | 第三方组件供应链深度审计、社会工程学、物理与环境安全 |
| 数据层 | MySQL 8.4 / InnoDB、生成列唯一约束、行锁并发、READ COMMITTED、utf8mb4 | SQLite（已停用） |

### 3. 测试环境

| 项 | 配置 |
|---|---|
| 操作系统 | Windows（本机课程演示环境） |
| Python / Django | Python 3.13.14 / Django 5.2.20 |
| 数据库 | MySQL 8.4.7，InnoDB，隔离级别 READ COMMITTED，utf8mb4，独立实例 `127.0.0.1:13306` |
| 依赖 | `requirements.txt`（Django 5.2.20、mysqlclient 2.3.2、asgiref 3.14.0、sqlparse 0.6.1、tzdata 2026.6） |
| SAST 工具 | Bandit 1.9.4 |
| DAST 工具 | ZAP 2.17.1（便携 JRE 21，Spider + Active Scan；目标以 `DEBUG=False` 生产安全配置运行于 `127.0.0.1:8000`） |
| 测试库 | 独立 `test_lablink` 库，不存放业务数据 |

> 说明：为在本地 HTTP 上执行 DAST，ZAP 扫描目标关闭了 `SECURE_SSL_REDIRECT` 与 Secure Cookie 标志，其余生产安全配置（关闭 DEBUG、安全响应头、CSP、中性 Server 头、HttpOnly、SameSite、HSTS 配置项）保持启用；线上部署须按 `release/README.md` 开启 HTTPS 与全部安全 Cookie。

### 4. 测试策略与方法

| 层次 | 方法 | 工具 / 依据 | 产出 |
|---|---|---|---|
| 功能验证 | 黑盒功能用例 + Django 自动化测试 | `test/` 下 6 个测试模块、70 项用例 | `test_cases.md` FT-01～FT-30、`docs/acceptance/tests.txt` |
| 安全验证 | 白盒审查 + 安全用例 | SEC-01～SEC-08、威胁建模、`test_cases.md` ST-01～ST-16 | `test_cases.md`、`docs/implementation.md` 安全验收表 |
| 静态分析 | SAST | `bandit -r src` | `bandit_report.html` / `.txt` |
| 动态分析 | DAST（Spider + Active Scan） | ZAP 2.17.1 | `zap_report.html` / `.md` / `.json`、`zap_alerts.json` |
| 并发与一致性 | 双连接栅栏同步并发测试 | `RaceTests`（5 组）、MySQL 核验 | `docs/acceptance/mysql.txt`、`demo.txt` |
| 部署配置核查 | Django 部署检查 | `manage.py check --deploy`、生产配置运行 | 见第二部分第 6 节及《部署手册》 |

### 5. 准入 / 准出标准

- **准入**：A–D 模块合并完成，`migrate` 成功，`makemigrations --check --dry-run` 无待生成迁移，MySQL 8.4 实例可用。
- **准出**：
  1. 功能用例 ≥ 20 条、安全用例 ≥ 5 条，且全部通过；
  2. Bandit 无 High / Medium 级问题；
  3. ZAP 无 High 级漏洞，Medium / Low 已逐条核对并给出处置结论；
  4. 70 项自动化测试全通过，5 组并发测试无名额超卖或状态错乱；
  5. 安全需求 SEC-01～SEC-08 逐条闭环。

### 6. 测试进度与分工

E 模块测试子项于 2026-12-27 完成：环境搭建与源码同步 → Bandit 静态扫描 → 生产安全配置目标启动 → ZAP 蜘蛛与主动扫描 → 告警逐条核对 → 用例表与本报告编写。

---

## 第二部分　测试报告

### 1. 执行总览

| 测试项 | 数量 / 规模 | 结果 |
|---|---|---|
| 自动化测试用例（A–D 回归） | 70 项 | ✅ 70 / 70 通过，耗时 23.9s，0 失败（加固后复跑一致） |
| 功能测试用例（本文档整理） | 30 条 | ✅ 全部通过（≥ 20 达标） |
| 安全测试用例（本文档整理） | 16 条 | ✅ 全部通过（≥ 5 达标） |
| 并发测试（双连接栅栏同步） | 5 组 | ✅ 全部通过，无超卖 |
| Bandit 静态扫描 | 2,355 行代码 | ✅ High 0 / Medium 0 / Low 0（2 条 B105 误报已加 `# nosec B105` 排除） |
| ZAP 动态扫描（加固后复扫） | 21 个 URL、9,915 请求 | ✅ High 0 / Medium 0 / Low 0 / Info 154（首轮 3 类加固项已清零） |

### 2. 功能测试结论

70 项自动化测试覆盖账号认证、主页公告、自定义表单、申请状态机与管理员审计，全部通过。关键功能链路验证结果：

- **账号与认证**：学生注册即用；导师注册需管理员审核，审核前不建账号/主页、密码哈希不落公开页；改密保留当前会话并吊销其他会话；启停/变角色隐藏主页与公告并使旧会话失效。
- **主页与公告**：目录分页（每页 12 条）与学院筛选保留条件；公告草稿→发布→编辑→关闭→下架状态正确，草稿与下架公告公开详情 404；招生状态仅属于公告，实验室无独立招生开关。
- **申请表单**：导师在草稿/关闭态可增删改三类字段，发布期只读；单选选项服务端白名单校验；提交生成答案快照，后续改字段不影响历史答案。
- **状态转移与名额**：8 状态 × 8 动作迁移矩阵独立验证；拟接收/已确认占席，取消释放；名额缩减不得小于已占人数；管理员审计只读、可按多维筛选、不展示申请答案。

### 3. 安全测试结果

#### 3.1 Bandit（SAST）

扫描 2,355 行代码，初检出 2 条 Low（B105 `hardcoded_password_string`），均为误报，已按规范加 `# nosec B105` 并注明原因，复扫结果为 **0 issues**（2 条误报显式跳过）：

| 位置 | 说明 | 处理 |
|---|---|---|
| `src/accounts/views.py:182` | `entry.password_hash = ""` 为处理导师注册时清空待审核记录的密码哈希 | 非硬编码口令，加 `# nosec B105` 排除 |
| `src/config/settings.py:13` | 仅 `DEBUG=1` 的本地开发占位 `SECRET_KEY`；生产未注入 `LABLINK_SECRET_KEY` 直接抛 `ImproperlyConfigured` | 加 `# nosec B105` 排除，生产已强制外部注入 |

#### 3.2 ZAP（DAST）

首轮 Active Scan 检出 3 类可加固项（Medium ×16、Low ×21），已全部修复并复扫验证。加固后 Active Scan 发送 9,915 个请求，仅剩 4 类 Informational 告警，**High / Medium / Low 均为 0**：

| 加固项 | 加固前 | 加固后 | 修复措施 |
|---|---|---|---|
| Content Security Policy (CSP) Header Not Set | Medium ×16 | 0 | 新增 `config.middleware.SecurityHeadersMiddleware` 注入严格 CSP（`default-src 'self'` 等） |
| Server Leaks Version Information（Server 头） | Low ×16 | 0 | 中间件将 `Server` 头改写为 `LabLink`，不暴露 WSGI/Python 版本 |
| Cookie No HttpOnly Flag | Low ×5 | 0 | 设置 `CSRF_COOKIE_HTTPONLY = True`，`csrftoken` 与 `sessionid` 均带 HttpOnly |

| 风险（加固后） | 告警 | 数量 | 核对结论 |
|---|---|---|---|
| Informational | User Agent Fuzzer / User Controllable HTML Element Attribute / Session & Auth Request Identified | 154 | 主动探测与识别信息；模板自动转义 + 表单白名单，未发现可执行 XSS 或注入 |

**未发现**：SQL 注入、反射/存储型 XSS、CSRF 缺失、路径穿越、目录浏览、认证绕过、敏感信息泄露等高危漏洞。

#### 3.3 与前期安全需求 / 威胁建模的核对

| 需求 | 核对结论 | 主要证据 |
|---|---|---|
| SEC-01 口令与哈希 | ✅ 落实 | PBKDF2、最小长度 12、弱口令拒绝、改密吊销其他会话 |
| SEC-02 认证授权与对象归属 | ✅ 落实 | 角色/活动状态/对象归属服务端校验、不可伪造特权字段、不可绕过导师审核 |
| SEC-03 CSRF 与状态变更 | ✅ 落实 | 特权变更全部要求带 CSRF 的 POST，GET 返回 405 |
| SEC-04 输入校验与输出转义 | ✅ 落实 | 表单/选项白名单/长度校验、ORM 参数化、模板自动转义；Bandit/ZAP 无注入 |
| SEC-05 申请材料对象级授权 | ✅ 落实 | 仅申请人或所属导师可查看，跨访问 404，审计不含答案 |
| SEC-06 状态机与名额一致性 | ✅ 落实 | 唯一约束 + 行锁 + 版本号 + 事务回滚，5 组并发无超卖 |
| SEC-07 生产安全配置与审计 | ✅ 落实（含加固项已修复） | 关闭 DEBUG、安全 Cookie/头、CSP、中性 Server 头、审计不记密码与令牌；ZAP 复扫 0 中低危 |
| SEC-08 频率限制 | ✅ 落实 | 登录 20 次/5 分钟、表单 30 次/分钟，超限 429；多进程部署需在网关补充限速（见 `release/README.md`） |

### 4. 已修复项与部署阶段注意事项

首轮 ZAP 的 3 类响应头加固项均已在代码中修复并复扫清零（见 3.2），部署阶段仍需处理以下运行时边界问题（非代码缺陷）：

1. **登录限速的部署边界**：当前使用进程内缓存与 `REMOTE_ADDR`，多进程或反代环境须在网关基于可信客户端地址补充限速并规划共享缓存（与 `release/README.md` 第 4 条一致）。
2. **反向代理 Server 头与 HTTPS**：中间件已将 `Server` 改写为 `LabLink`，Nginx 侧仍建议 `server_tokens off;` 并开启 HTTPS、安全 Cookie、HTTPS 跳转与 HSTS；注入足够长的随机 `LABLINK_SECRET_KEY` 与正式 `LABLINK_ALLOWED_HOSTS`。

### 5. 测试结论

功能与安全防护整体达标：70 项自动化测试、46 条整理用例、5 组并发测试全部通过，Bandit 0 issues，ZAP 复扫 High / Medium / Low 均为 0（仅剩信息类探测记录），SEC-01～SEC-08 逐条闭环。**测试准出通过，可进入服务器部署阶段。**

---

## 附录　复现命令

> 在项目根目录执行；测试使用独立 `test_lablink` 库，勿存放业务数据。

```powershell
# 1. 自动化测试（70 项）
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput
.\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run

# 2. Bandit 静态扫描
bandit -r src -f html -o docs/security/bandit_report.html
bandit -r src -f txt  -o docs/security/bandit_report.txt

# 3. ZAP 动态扫描（启动生产安全配置目标后，Spider + Active Scan 并导出报告）
#    目标：http://127.0.0.1:8000；报告见 docs/security/zap_report.html

# 4. 部署配置检查（生产环境变量注入后）
python src/manage.py check --deploy
```

### 证据文件清单

- 本报告：`docs/security/test_plan_and_report.md`
- 用例表：`docs/security/test_cases.md`
- 扫描摘要：`docs/security/scan_summary.md`
- Bandit：`docs/security/bandit_report.html`、`.txt`
- ZAP：`docs/security/zap_report.html`、`.md`、`.json`、`zap_alerts.json`
- D 模块验收：`docs/acceptance/README.md`、`tests.txt`、`mysql.txt`、`demo.txt`、`report.html`、`application-workflow.md`
- 安全需求与部署边界：`docs/implementation.md`、`release/README.md`
