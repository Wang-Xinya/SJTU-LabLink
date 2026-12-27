# AI 工具使用说明

> 对应提交清单「AI 工具使用说明」项：需说明 **AI 工具名称、工具功能、使用范围、内容标注方式**。本文档由 E 模块（刘雨芯）填写，覆盖 E 模块使用 AI 辅助的全部范围；A–D 模块成员如使用了其他工具，请在同一张表中追加行，不要覆盖已有记录。

| 项目 | 内容 |
|---|---|
| 项目名称 | SJTU-LabLink 本科生科研实验室双选与导师匹配平台 |
| 文档版本 | v1.0 |
| 编制日期 | 2026-12-27 |
| 对应模块 | E：安全测试与部署（12.25–12.27） |
| 填写人 | 刘雨芯 |

---

## 1. AI 工具名称与工具功能

| AI 工具名称 | 版本 / 形态 | 工具功能（本项目实际用到的能力） |
|---|---|---|
| WorkBuddy（腾讯混元 Hy 模型） | 桌面端 AI 助手，本地工作区 + 终端 + 文件读写 | 代码与配置阅读、静态/动态扫描报告解读、测试用例与文档撰写、部署脚本编排与预演、PPT 内容组织、提交清单核对 |
| Bandit 1.9.4 | 静态应用安全测试工具（非生成式 AI，属自动化分析工具） | 对 `src` 做 SAST，输出 `hardcoded_password_string` 等规则告警，作为漏洞核对依据 |
| ZAP 2.17.1 | 动态应用安全测试工具（非生成式 AI，属自动化扫描工具） | Spider + Active Scan，输出告警与证据 JSON，作为运行时防护核对依据 |

> 说明：Bandit / ZAP 属于课程要求的自动化安全测试工具，列入本表是为了完整交代「工具功能与使用范围」，不属于生成式 AI 工具。若课程只要求登记生成式 AI 工具，可只保留第一行。

## 2. 使用范围

| 使用范围 | 具体用途 | 对应产物 | 是否计入课程交付 |
|---|---|---|---|
| 安全扫描结果解读 | 归纳 Bandit 2 条 B105 误报成因、ZAP 首轮 3 类响应头加固项 | `scan_summary.md`、`test_plan_and_report.md` 第 3 节 | 是（结论经人工复核） |
| 漏洞修补方案设计 | 设计 `SecurityHeadersMiddleware`（CSP、中性 Server 头）、`CSRF_COOKIE_HTTPONLY` 等加固 | `src/config/middleware.py`、`src/config/settings.py` | 是（代码经 `check --deploy`、70 项测试与 ZAP 复扫验证） |
| 测试用例整理 | 将 A–D 的 70 项自动化测试映射为 FT-01～FT-30、ST-01～ST-16 共 46 条用例 | `test_cases.md` | 是 |
| 测试文档撰写 | 测试目标/范围/环境/策略/准出标准/结论与复现命令 | `test_plan_and_report.md` | 是 |
| 部署脚本与手册 | `deploy.sh` 的 10 步编排、`--dry-run` 预演、Nginx/systemd/环境变量配置、回滚方案 | `deploy.sh`、`deployment_manual.md` | 是 |
| 演示与汇报材料 | 演示面板、`demo_security_cases.py` 真打脚本、11 页汇报 PPT 的文字结构与讲稿素材 | `demo_dashboard.html`、`E模块-安全测试与部署汇报.pptx` | 是 |
| 临时操作指南 / 排障脚本 | 手把手部署指南、上线行动清单、远程部署助手、生产栈自检脚本等过程性材料 | 曾位于 `docs/security/` 的 `deploy_commands.md`、`go_live_checklist.md`、`huawei_cloud_deploy_guide.md`、`remote_deploy.py`、`verify_prod_stack.py` 等 | **否**（AI 生成的过程性辅助材料，交付前已从仓库清理） |
| 业务代码 A–D 模块 | 账号认证、主页公告、申请表单、状态机与名额审计 | `src/accounts/`、`src/labs/`、`src/opportunities/`、`src/applications/` | 是，但**非 E 模块 AI 生成**，E 模块未改动 |

**边界声明**：

1. AI 仅用于辅助分析、文档撰写、脚本编排与材料组织；**安全结论、加固代码、测试用例与部署配置均由人工复核并以工具实测为准**（Bandit 0 issues、ZAP 复扫 High/Medium/Low 全 0、70/70 自动化测试、6/6 本机生产栈验收）。
2. AI 未用于生成或改写 A–D 模块的业务代码，未用于伪造任何测试结果、扫描报告或验收截图。
3. 数据库口令、`SECRET_KEY`、证书私钥等敏感信息不由 AI 生成或记录，统一由部署环境注入。

## 3. 内容标注方式

| 标注维度 | 做法 | 示例 |
|---|---|---|
| 文档级标注 | 每份交付文档头部用「项目 / 版本 / 编制日期 / 对应模块 / 代码基线」标明来源与适用范围 | `test_plan_and_report.md`、`deployment_manual.md`、`test_cases.md` 头部信息表 |
| AI 辅助生成内容标注 | AI 起草的段落经人工核对后，在文档中注明「由扫描报告 / 自动化测试 / 复现命令可复核」，并给出证据文件链接，使内容可追溯而非无来源陈述 | `test_cases.md` 每条用例的「对应自动化用例 / 扫描证据」列；`test_plan_and_report.md` 的「证据文件清单」 |
| 代码级标注 | AI 辅助设计的代码改动以常规代码审查为准；被安全扫描判为误报的位置按工具规范加 `# nosec B105` 并在文档中注明原因 | `src/accounts/views.py`、`src/config/settings.py` 两处 `# nosec B105`，说明见 `scan_summary.md` 第 1 节 |
| 非交付内容标注与清理 | AI 生成的操作指南、临时脚本、过程性排障材料统一标注为「过程性辅助材料，不计入课程交付」，并在提交前从版本库删除，只保留项目代码与课程要求的交付物 | 提交 `494d1ae`（Remove AI-generated operation guides; keep project code and course deliverables only）删除 13 个过程性文件 |
| 提交清单标注 | 在提交清单「提交情况/备注（说明）」列逐项写明交付物路径、数量与达标情况，便于核对 | 见工作区《E 模块进度核查与提交核对表》 |

**复核链路**：AI 起草 → 人工核对（对照 `docs/acceptance/tests.txt`、`bandit_report.txt`、`zap_alerts.json`、`production_stack_acceptance.txt` 等原始证据）→ 运行复现命令验证 → 标注证据来源 → 提交归档。凡无法用命令或原始报告复核的表述，一律不写入交付文档。

## 4. 相关文档

- [测试计划与测试报告](test_plan_and_report.md)　·　[测试用例表](test_cases.md)　·　[自测写法与自测记录](self_test_guide.md)
- [部署手册](deployment_manual.md)　·　[安全扫描结果摘要](scan_summary.md)
