# E 模块自测写法与自测记录

> 回答「自测怎么写」。E 模块要求的「功能测试（功能用例 ≥ 20 条，安全用例 ≥ 5 条）」本质上就是**自测**：由 E 负责人对 A–D 全链路功能与前期安全需求逐条验证、留证、给出结论，再把结果写进《测试计划与测试报告》。
>
> 本文档给出写法（第 1–3 节）、可直接抄用的模板（第 4 节）、本项目已完成的自测记录（第 5 节）、复现命令与证据清单（第 6–7 节）、结论模板（第 8 节）。

---

## 1. 自测要覆盖什么

| 维度 | 覆盖内容 | 本项目达标情况 |
|---|---|---|
| 功能 | A 账号与认证、B 主页和公告、C 申请表单、D 申请状态机/名额/审计 | FT-01～FT-30，30 条 ≥ 20 ✅ |
| 安全 | SEC-01～SEC-08 安全需求 + STRIDE 威胁建模条目 | ST-01～ST-16，16 条 ≥ 5 ✅ |
| 工具验证 | Bandit 静态扫描、ZAP 动态扫描、加固前后对比与复扫 | 0 issues / High·Medium·Low 全 0 ✅ |
| 回归与并发 | 自动化测试、MySQL 并发一致性 | 70/70 通过，5 组并发无超卖 ✅ |
| 部署检查 | `check --deploy`、生产栈验收 | 0 warnings、6/6 通过 ✅ |

## 2. 五步写法

1. **定范围**：写清被测版本（代码基线 commit）、环境（Python / Django / MySQL / 工具版本）、测什么不测什么。
2. **列用例**：一条用例一行，字段固定为「编号｜标题｜前置条件｜操作步骤｜预期结果｜实际结果｜证据｜结论」。编号按模块分组（FT/ST），安全用例额外标 **对应需求**（SEC-XX）与**威胁类型**（STRIDE）。
3. **执行留证**：每条用例必须能指向一份原始证据——自动化测试名、`tests.txt` 输出、Bandit/ZAP 报告、截图或 curl 响应。**不要只写「通过」**。
4. **判定与闭环**：不通过的用例记录缺陷现象、定位、修复 commit / 配置项、复测结果；扫描发现的问题要有「加固前 → 加固后 → 复扫」三段数据。
5. **写结论**：汇总数量、达标情况、遗留风险与部署边界，给出「准出通过 / 不予准出」的明确判断。

## 3. 用例表字段怎么写（模板说明）

| 字段 | 写法要求 | 反例 |
|---|---|---|
| 编号 | 全局唯一、连续、按模块分组 | 「用例 1」「测试 A」 |
| 用例标题 | 一句话点明被测行为与安全属性 | 「测试登录」过于笼统 |
| 前置条件 | 数据、账号、状态、环境 prerequisites | 留空 |
| 操作步骤 | 可复现的动作序列，含输入数据 | 「正常操作」 |
| 预期结果 | 可判定的具体结果（状态码、字段值、状态迁移、数量） | 「正常运行」「无异常」 |
| 实际结果 | 实测值，与预期逐项对应 | 只写「同预期」 |
| 证据 | 测试函数名 / 报告文件 / 截图 / 日志行号 | 无 |
| 结论 | 通过 / 不通过 / 阻塞 + 日期 | 空 |

## 4. 可直接套用的空白模板

```markdown
| 编号 | 对应需求/威胁 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 实际结果 | 证据 | 结论 |
|---|---|---|---|---|---|---|---|---|
| ST-XX | SEC-0X / STRIDE-欺骗 | <一句话> | <账号/数据/状态> | 1. … 2. … | <状态码/字段/数量> | <实测值> | <测试函数名或报告路径> | 通过 |
```

自测结论模板见第 8 节。

## 5. 本项目已完成自测记录

完整 46 条见 [test_cases.md](test_cases.md)；以下为分组统计与 4 条示范写法（演示「实际结果」和「证据」如何填）。

| 分组 | 编号 | 条数 | 覆盖 |
|---|---|---|---|
| A 账号与认证 | FT-01～FT-06 | 6 | 注册、导师审核、改密、启停与角色 |
| B 主页和公告 | FT-07～FT-18 | 12 | 目录分页筛选、公告生命周期、搜索、下架 |
| C 申请表单 | FT-19～FT-25 | 7 | 自定义字段、只读、答案快照、白名单 |
| D 状态转移/名额/审计 | FT-26～FT-30 | 5 | 8 状态 × 8 动作、名额、并发、审计 |
| 安全 | ST-01～ST-16 | 16 | SEC-01～SEC-08 全闭环 |
| **合计** | FT-01～FT-30 + ST-01～ST-16 | **46** | 功能 30 ≥ 20、安全 16 ≥ 5 |

**示范 1（功能）**

| 编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 实际结果 | 证据 | 结论 |
|---|---|---|---|---|---|---|---|
| FT-08 | 导师/实验室目录分页与学院筛选 | 同一学院 13 条数据 | 按学院筛选访问第 1、2 页，再切换学院 | 每页最多 12 条，第 2 页 1 条，翻页保留筛选 | 第 1 页 12 条、第 2 页 1 条，筛选参数保留 | `test_directory_navigation_and_pagination`，`docs/acceptance/tests.txt` | 通过 |

**示范 2（安全）**

| 编号 | 对应需求 | 用例标题 | 操作步骤 | 预期结果 | 实际结果 | 证据 | 结论 |
|---|---|---|---|---|---|---|---|
| ST-15 | SEC-08 / 欺骗·拒绝服务 | 登录频率限制 | 同一来源连续 20 次错误登录后再请求 | 前 20 次 200，第 21 次 429 + `Retry-After: 300`，写入 `login_limited` 审计 | 20 次 200，第 21 次 429，头为 `Retry-After: 300` | `test_login_rate_limit`；`production_stack_acceptance.txt` 中 30 次 POST 得 `{403: 4, 429: 26}` | 通过 |

**示范 3（扫描发现与闭环）**

| 编号 | 加固项 | 加固前 | 修复措施 | 加固后复扫 | 证据 | 结论 |
|---|---|---|---|---|---|---|
| ZAP-01 | CSP 响应头缺失 | Medium ×16 | 新增 `SecurityHeadersMiddleware` 注入 `default-src 'self'` 等严格 CSP | 0 | `src/config/middleware.py`、`zap_alerts.json`、`scan_summary.md` | 已闭环 |

**示范 4（并发）**

| 编号 | 用例标题 | 操作步骤 | 预期结果 | 实际结果 | 证据 | 结论 |
|---|---|---|---|---|---|---|
| ST-11 | 数据库唯一约束与并发名额不超卖 | 5 组双连接栅栏同步竞争最后一席/同时确认/确认与取消等 | 每场恰一成功一 409，名额不超卖 | 5/5 符合预期，无超卖 | `RaceTests` 5 项、`docs/acceptance/mysql.txt` | 通过 |

**加固项闭环清单**（首轮 ZAP 3 类可加固项）：CSP 头缺失 Medium ×16 → 0；Server 版本泄露 Low ×16 → 0；csrftoken 无 HttpOnly Low ×5 → 0。Bandit 2 条 B105 误报加 `# nosec B105` 并注明原因 → 0 issues。

## 6. 复现命令（自测可重跑）

```powershell
# 在项目根目录，开发实例上运行；测试用独立 test_lablink 库
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput
.\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run

# 静态扫描
bandit -r src -f html -o docs/security/bandit_report.html
bandit -r src -f txt  -o docs/security/bandit_report.txt

# 部署配置检查（注入生产环境变量后）
python src/manage.py check --deploy

# 部署脚本预演（不改系统）
bash docs/security/deploy.sh --dry-run
```

ZAP 动态扫描：以 `DEBUG=False` 生产安全配置启动目标 `http://127.0.0.1:8000`，执行 Spider + Active Scan，导出 `zap_report.html` / `.json` 与 `zap_alerts.json`。本地 HTTP 扫描需关闭 `SECURE_SSL_REDIRECT` 与 Secure Cookie 标志，其余生产安全配置保持启用；线上部署须按 [部署手册](deployment_manual.md) 开启 HTTPS 与全部安全 Cookie。

## 7. 证据留存清单

| 类别 | 文件 |
|---|---|
| 自动化测试原始输出（70 项） | `docs/acceptance/tests.txt`、`docs/acceptance/report.html` |
| MySQL 并发与一致性核验 | `docs/acceptance/mysql.txt`、`docs/acceptance/demo.txt` |
| 页面截图 | `docs/acceptance/accept.png`、`application_audit.png`、`confirm.png`、`review_applications.png` |
| 用例表 / 报告 | `test_cases.md`、`test_plan_and_report.md` |
| SAST | `bandit_report.html`、`bandit_report.txt` |
| DAST | `zap_report.html`、`.md`、`.json`、`zap_alerts.json`、`scan_summary.md` |
| 生产配置验收 | `production_stack_acceptance.txt`、`deploy_dry_run_output.txt` |
| 安全用例真打 | `demo_security_cases.py`、`demo_security_cases_output.txt`、`demo_dashboard.html` |

## 8. 自测结论模板（可直接粘贴）

> 本次自测于 2026-12-27 在 Python 3.13.14 / Django 5.2.20 / MySQL 8.4.7（InnoDB）环境完成，代码基线 `main` 分支 E 模块加固版。共执行功能用例 30 条（≥ 20）、安全用例 16 条（≥ 5），合计 46 条，全部通过；70 项自动化测试 70/70 通过，5 组并发测试无名额超卖；Bandit 1.9.4 扫描 2,381 行代码，0 issues（2 条 B105 误报已标注）；ZAP 2.17.1 Spider + Active Scan 9,915 请求，首轮 3 类加固项修复后复扫 High / Medium / Low 均为 0（仅 154 条信息类探测记录）；SEC-01～SEC-08 逐条闭环；`check --deploy` 0 warnings，本机生产栈 6/6 验收通过。
>
> 遗留边界（非代码缺陷）：应用内登录限速依赖进程内缓存与 `REMOTE_ADDR`，多进程/反代环境须在网关补充限速；公网部署需正式服务器与域名，按《部署手册》执行并复核 HTTPS、HSTS、安全 Cookie 与 `server_tokens`。
>
> **结论：自测准出通过，可进入/已完成部署阶段。**

## 9. 常见扣分点

1. 只有用例条数，没有「实际结果 + 证据」，无法复核。
2. 安全用例未关联 SEC 编号 / 威胁建模条目，看不出「基于之前的安全需求分析和威胁建模核对遗漏」这一要求。
3. 只贴扫描报告，没有加固前后对比与**复扫**数据，无法证明漏洞已修补。
4. 用例数量写「≥20 / ≥5」但不给编号区间与统计表。
5. 报告与原始证据数字对不上（如扫描行数、请求数、用例数），务必以 `bandit_report.txt`、`zap_alerts.json`、`tests.txt` 为准。
6. 把 AI 生成的过程性操作指南当作交付物提交；交付前应按 [AI 工具使用说明](AI工具使用说明.md) 清理并标注。
