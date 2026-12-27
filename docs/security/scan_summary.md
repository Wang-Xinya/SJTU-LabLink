# E 模块安全扫描结果摘要

扫描日期：2026-12-27。目标：本项目 `main` 分支（HEAD `d42073b`），Python 3.13.14、Django 5.2.20、MySQL 8.4.7（InnoDB）。

## 1. Bandit（SAST，静态代码分析）

- 命令：`bandit -r src -f html -o docs/security/bandit_report.html`（同时输出 `bandit_report.txt`）
- 版本：Bandit 1.9.4；扫描 2,355 行代码
- 结果：**High 0 / Medium 0 / Low 0**（已通过 `# nosec B105` 显式排除 2 条误报）

| 编号 | 原级别 | 位置 | 误报说明与处理 |
|---|---|---|---|
| B105 | Low | `src/accounts/views.py:182` | `entry.password_hash = ""` 是管理员处理导师注册时清空待审核记录中的密码哈希，非硬编码口令；已加 `# nosec B105` 并注释原因 |
| B105 | Low | `src/config/settings.py:13` | `SECRET_KEY` 仅在 `DEBUG=1` 时作为本地开发占位值；生产模式未注入 `LABLINK_SECRET_KEY` 会直接抛 `ImproperlyConfigured`；已加 `# nosec B105` 并注释原因 |

结论：无代码级安全问题，两项低危误报已按规范标注 `# nosec B105` 并附说明，最终报告为 0 issues。

## 2. ZAP（DAST，动态应用安全扫描）

- 版本：ZAP 2.17.1；目标：`http://127.0.0.1:8000`
- 扫描配置：Spider 发现 21 个 URL，Active Scan 递归扫描 9,915 个请求；目标以生产安全配置运行（`DEBUG=False`，启用 `SECURE_CONTENT_TYPE_NOSNIFF`、`X_FRAME_OPTIONS=DENY`、`Referrer-Policy`、`SESSION_COOKIE_HTTPONLY`、`CSRF_COOKIE_HTTPONLY`、`CSRF_COOKIE_SAMESITE=Lax`、CSP 与中性 Server 头；因本地 HTTP 扫描关闭 `SECURE_SSL_REDIRECT` 与 Secure Cookie 标志）
- 结果（加固后复扫）：**High 0 / Medium 0 / Low 0 / Informational 154**（4 类信息类，均为扫描探测记录，非漏洞）

**加固前 → 加固后**（针对首轮 3 类可加固项已全部修复并复扫验证）：

| 告警类型 | 加固前 | 加固后 | 修复措施 |
|---|---|---|---|
| Content Security Policy (CSP) Header Not Set | Medium ×16 | 0 | 新增 `config.middleware.SecurityHeadersMiddleware` 注入严格 CSP（`default-src 'self'` 等，站点仅同源静态资源） |
| Server Leaks Version Information via "Server" Header | Low ×16 | 0 | 中间件将 `Server` 头改写为中性值 `LabLink`，不再暴露 `WSGIServer/0.2 CPython/x.y.z` |
| Cookie No HttpOnly Flag | Low ×5 | 0 | 设置 `CSRF_COOKIE_HTTPONLY = True`，`csrftoken` 与 `sessionid` 均带 HttpOnly |

| 告警类型（信息类） | 风险 | 数量 | 说明与核对结论 |
|---|---|---|---|
| User Agent Fuzzer | Informational | 129 | 主动扫描的 UA 探测记录，非漏洞 |
| User Controllable HTML Element Attribute (Potential XSS) | Informational | 18 | 模板自动转义 + Django 表单白名单校验，未见可执行 XSS |
| Session Management Response Identified | Informational | 6 | 会话 Cookie 识别信息 |
| Authentication Request Identified | Informational | 1 | 登录表单识别信息 |

结论：**未发现 SQL 注入、XSS、CSRF 缺失、路径穿越、认证绕过等高危漏洞**，且首轮 Medium/Low 响应头加固项已全部修复，复扫降至 0 中危 / 0 低危；与 `docs/implementation.md` 的 SEC-01～SEC-08 及 `docs/acceptance/` 的 70 项自动化测试结论一致。线上部署仍须由反向代理关闭 `server_tokens` 并开启 HTTPS 与安全 Cookie（见 `release/README.md`）。

## 3. 产物清单

- `bandit_report.html` / `bandit_report.txt`：Bandit 静态扫描报告
- `zap_report.html` / `zap_report.md` / `zap_report.json`：ZAP 完整扫描报告（HTML 可直接提交）
- `zap_alerts.json`：ZAP 原始告警数据（含 URL 与证据）
