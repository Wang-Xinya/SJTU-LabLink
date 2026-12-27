# SJTU-LabLink 测试用例表

> 对应 E 模块要求：功能用例 ≥ 20 条、安全用例 ≥ 5 条。本文档共 **功能用例 30 条（FT-01～FT-30）+ 安全用例 16 条（ST-01～ST-16）= 46 条**，每条均可在 `test/` 的 70 项自动化测试或 Bandit / ZAP 报告中找到对应执行证据。
>
> 运行状态：2026-12-27，Python 3.13.14 / Django 5.2.20 / MySQL 8.4.7（InnoDB），70 项自动化测试全部通过（见 `docs/acceptance/tests.txt`）。

## 一、功能测试用例（30 条）

### A 模块：账号与认证

| 编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 对应自动化用例 | 结果 |
|---|---|---|---|---|---|---|
| FT-01 | 学生注册并可立即登录 | 访客访问注册页 | 选择学生角色，填写合法用户名和两次一致密码提交 | 跳转登录页，创建角色为 student 的用户，密码以 PBKDF2 哈希存储 | `test_student_registers_immediately_from_role_choice`、`test_registration_uses_hash_and_ignores_privileged_fields` | 通过 |
| FT-02 | 导师注册提交与管理员审核 | 已有实验室；admin 已创建 | 导师填写主页与实验室资料提交；admin 在「导师注册审核」通过 | 提交后显示绿色等待提示；审核前不建账号与主页；通过后创建导师账号、主页与实验室关联并可登录 | `test_advisor_submission_returns_to_registration_with_success_notice_and_no_recruiting_field`、`test_existing_lab_membership_requires_approval_and_is_shared` | 通过 |
| FT-03 | 新建实验室的导师注册 | 无目标实验室 | 导师选择「创建实验室」并填写资料提交；admin 审核通过 | 审核前实验室与账号均不存在；通过后一并创建实验室、导师主页和账号 | `test_new_lab_and_user_appear_only_after_approval` | 通过 |
| FT-04 | 导师注册被拒绝后可重新申请 | 存在 pending 导师注册申请 | admin 选择拒绝；同一用户名再次提交注册 | 状态置 rejected、清空密码哈希、不建账号/实验室，用户名释放可重新申请 | `test_rejection_removes_hash_and_releases_username` | 通过 |
| FT-05 | 账号改密保留当前会话、踢出其他会话 | 同一账号在两个客户端登录 | 原密码错误校验；再用正确原密码改密 | 错误原密码被拒绝；改密成功后当前会话仍有效，其他客户端会话失效 | `test_password_change_revokes_other_sessions` | 通过 |
| FT-06 | 管理员启停账号与角色变更 | 存在导师账号及其公开主页/公告 | admin 停用账号、改角色为 student、再恢复 advisor 并启用 | 停用/降权时公开主页与公告隐藏且旧会话失效；恢复启用后内容按公告状态显示 | `test_admin_changes_role_and_status_revoking_sessions` | 通过 |

### B 模块：主页和公告

| 编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 对应自动化用例 | 结果 |
|---|---|---|---|---|---|---|
| FT-07 | 公开页面与本地样式正常展示 | 已建导师、实验室、公告 | 依次访问首页、公告列表/详情、导师目录/详情、实验室目录/详情、登录/注册页 | 均返回 200，含 `site.css` 与 `lang="zh-CN"` | `test_site_pages_and_styles` | 通过 |
| FT-08 | 导师/实验室目录分页与学院筛选 | 同一学院有 13 条数据 | 按学院筛选访问第 1、2 页，再切换学院 | 每页最多 12 条，第 2 页 1 条，筛选条件在翻页中保留，可回到「全部学院」 | `test_directory_navigation_and_pagination` | 通过 |
| FT-09 | 学院导航仅列公开资料 | 存在停用导师 | 访客访问导师与实验室目录 | 仅显示公开院系，停用导师的院系不出现且去重 | `test_only_public_departments_are_listed` | 通过 |
| FT-10 | 实验室无独立招生开关 | 导师已登录 | 查看实验室列表/详情/编辑页及首页公告 | 页面无「正在招生/暂不招生」开关；招生状态由公告决定 | `test_lab_has_no_recruitment_toggle` | 通过 |
| FT-11 | 公告搜索与多条件筛选 | 存在已发布公告与草稿 | 按关键词、方向、state=open/ended 筛选；超长关键词搜索 | 命中已发布公告、不显示草稿；筛选生效；关键词超 100 字符报错 | `test_search_filters_and_escaping` | 通过 |
| FT-12 | 按导师姓名检索公告 | 公告归属「陈导师」 | 在公告列表用 `q=陈导师` 搜索，查看详情页署名顺序 | 命中该公告，详情页导师署名位于实验室名之前 | `test_byline_search_and_owner_deletion` | 通过 |
| FT-13 | 已关闭/已过期公告不进入招生中 | 存在 closed 与 deadline 过期的公告 | 查 state=open 与 state=ended 及首页 | 均不在 open 列表与首页，归入 ended 列表 | `test_closed_and_expired_are_not_open` | 通过 |
| FT-14 | 公告草稿→发布→编辑→关闭→下架 | 导师登录、admin 存在 | 创建草稿（先测 slots=0 报错）→发布→编辑→关闭→admin 填原因下架 | 各状态转换正确；草稿/下架公告公开详情 404；下架原因入审计；导师不可再发布/编辑已下架公告 | `test_draft_publish_edit_close_and_takedown` | 通过 |
| FT-15 | 过期草稿不可发布 | 存在截止已过的草稿 | 导师 POST publish | 重定向回编辑页，状态仍为 draft | `test_expired_draft_cannot_publish` | 通过 |
| FT-16 | 新导师发布公告前须完善主页 | 新导师无主页/实验室 | 尝试建公告与发布 | 先引导完善实验室主页与导师主页，完成后方可发布且显示署名 | `test_new_advisor_sets_up_public_pages_before_publishing` | 通过 |
| FT-17 | 导师删除本人无申请公告 | 公告无申请记录 | 导师在确认删除页 POST | 删除成功，公开详情 404，写入 `opportunity_deleted` 审计 | `test_byline_search_and_owner_deletion` | 通过 |
| FT-18 | 公告列表分页保留筛选 | 构造 19 条公告 | 带 q/state 筛选翻页 | 第 1 页 12 条、第 2 页 8 条，无重复，分页链接保留筛选参数 | `test_pagination_preserves_filters` | 通过 |

### C 模块：申请表单

| 编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 对应自动化用例 | 结果 |
|---|---|---|---|---|---|---|
| FT-19 | 导师自定义字段增删改 | 公告处于草稿态 | 新建单行文本→改为多行文本→删除 | 字段创建、编辑、删除均成功，属性与排序正确 | `test_advisor_can_create_edit_and_delete_own_fields` | 通过 |
| FT-20 | 单选题选项唯一性校验 | 公告处于草稿态 | 提交重复选项；再提交不重复选项 | 重复选项被拒并提示「选项不能重复」；合法选项创建成功 | `test_single_choice_requires_unique_options` | 通过 |
| FT-21 | 发布期表单只读 | 公告处于已发布态 | 导师 POST 新增字段 | 被拒绝，不创建字段 | `test_published_form_is_read_only` | 通过 |
| FT-22 | 学生填写动态表单并生成答案快照 | 公告已配置三类字段并发布 | 学生填写并提交 | 生成 submitted 申请，3 条答案快照与初始事件；后续修改字段标签不影响历史答案显示 | `test_student_submits_dynamic_form_and_answers_are_snapshotted` | 通过 |
| FT-23 | 必填项与单选白名单校验 | 公告已配置字段 | 留空必填项且伪造选项提交 | 返回 200 且不创建申请，表单报错 | `test_required_fields_and_choice_whitelist_are_validated` | 通过 |
| FT-24 | 学生端显示申请入口与本人申请列表 | 公告招生中且已配置表单 | 学生查看公告详情、「我的申请」 | 显示「立即申请」及申请链接；列表展示本人申请 | `test_public_opportunity_shows_apply_entry_to_students`、`test_student_can_see_own_application_list` | 通过 |
| FT-25 | 关闭/过期/未发布与未配置表单公告拒绝申请 | 构造各类不可申请公告 | 学生访问申请页 | 均返回 404 | `test_closed_expired_and_unpublished_opportunities_reject_applications` | 通过 |

### D 模块：申请状态转移、名额与审计

| 编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 | 对应自动化用例 | 结果 |
|---|---|---|---|---|---|---|
| FT-26 | 完整双选流程与站内通知 | 学生、导师、已配置表单公告 | 提交→导师开始审核→拟接收→学生确认→导师取消双选 | 状态依次 submitted→under_review→accepted→confirmed→cancelled；名额 0→1→1→0；通知接收人与 slot_delta 正确 | `test_submit_review_offer_confirm_cancel_and_notifications` | 通过 |
| FT-27 | 草稿部分保存、版本校验与最终提交 | 学生进入申请页 | 保存草稿→带 version 部分保存→旧版本提交→正确版本提交 | 草稿不占名额；版本冲突返回 409；提交后转为 submitted，事件链正确 | `test_draft_partial_save_version_and_final_validation` | 通过 |
| FT-28 | 八状态八动作迁移矩阵 | 构造全部状态与动作组合 | 逐格调用状态机服务并回滚 | 仅 8 个合法转换成功，其余均被拒绝且不写事件 | `test_eight_state_whitelist` | 通过 |
| FT-29 | 撤回重申、作废重申与名额复核 | 已提交/草稿申请 | 撤回后重申、作废后重申、名满时提交草稿 | 原记录保留为新终态、重申请获新 ID；名额不足时返回 409 且草稿状态不变 | `test_withdraw_then_reapply_preserves_original_record`、`test_discard_hides_draft_and_reapply_gets_new_id`、`test_draft_submit_rechecks_remaining_seats` | 通过 |
| FT-30 | 名额维护、下架影响与管理员审计 | accepted/confirmed 申请存在 | 缩减名额、下架公告、按条件查询审计 | 低于已占人数时被拒；拟接收不可确认但可释放；审计可按申请/公告/状态/操作人筛选，只读且不含答案 | `test_capacity_edit_checks_both_states_and_logs_changes`、`test_archived_offer_cannot_confirm_but_can_release`、`test_audit_search_read_only_and_no_answers` | 通过 |

## 二、安全测试用例（16 条，覆盖 SEC-01～SEC-08）

| 编号 | 对应需求 | 用例标题 | 操作步骤 | 预期结果 | 对应自动化用例 / 扫描证据 | 结果 |
|---|---|---|---|---|---|---|
| ST-01 | SEC-01 | 弱口令被密码策略拒绝 | 注册提交 `123456` 等弱口令 | 表单报错，不创建用户 | `test_weak_password_is_rejected` | 通过 |
| ST-02 | SEC-01 | 口令哈希存储且审计不含明文 | 合法注册后查 User.password 与 AuditEvent | 以 `pbkdf2_sha256$` 开头，审计无口令明文 | `test_registration_uses_hash_and_ignores_privileged_fields` | 通过 |
| ST-03 | SEC-02 | 注册时伪造特权字段无效 | 注册表单附加 `role=admin`、`is_staff=on`、`is_superuser=on` | 用户仍为 student，非 staff/superuser | `test_registration_uses_hash_and_ignores_privileged_fields` | 通过 |
| ST-04 | SEC-02 | 跨角色与跨对象越权访问 | 学生访问管理页、跨导师访问/编辑他人公告与实验室、跨学生查看申请详情 | 管理页 403/302，跨对象 404，跨学生 404 | `test_role_permissions`、`test_object_permissions_and_profile_ownership`、`test_only_owner_or_applicant_and_no_admin_override`、`test_applications.test_only_students_can_apply_and_only_applicant_can_view` | 通过 |
| ST-05 | SEC-02 | 管理员不能绕过导师注册审核 | admin 直接把学生角色改为 advisor | 被拒绝并提示须经导师注册审核 | `test_admin_cannot_bypass_advisor_registration_review` | 通过 |
| ST-06 | SEC-03 | 特权状态变更强制 CSRF 与 POST | 关闭 CSRF 校验的客户端直接 POST 登录/退出/公告/账号/下架/状态变更；GET 状态变更端点 | 无 CSRF token 一律 403，GET 返回 405 | `test_csrf_session_rotation_and_safe_redirect`、`test_privileged_mutations_require_csrf`、`test_csrf_get_and_version_guards` | 通过 |
| ST-07 | SEC-04 | 输入校验与模板转义防 XSS | 公告要求、导师简介、拒绝原因插入 `<script>`，超长文本/重复选项/伪造单选 | 表单校验拦截非法输入；合法内容渲染为 `&lt;script&gt;`，不执行脚本 | `test_search_filters_and_escaping`、`test_reasons_required_trimmed_and_escaped`、`test_single_choice_requires_unique_options`、`test_required_fields_and_choice_whitelist_are_validated` | 通过 |
| ST-08 | SEC-04 | 静态扫描无注入/命令执行风险 | Bandit 1.9.4 扫描 `src` 全量代码 | High 0 / Medium 0 / Low 0（2 条 B105 误报已加 `# nosec B105` 排除）；ZAP 主动扫描 9,915 请求未见 SQLi/XSS | `bandit_report.html`、`zap_report.html` | 通过 |
| ST-09 | SEC-05 | 申请材料对象级授权且不泄露 | 其他学生、其他导师、admin 访问申请详情与审核列表 | 返回 404/403，响应不含答案；审计页不展示答案且带 `no-store` | `test_only_owner_or_applicant_and_no_admin_override`、`test_audit_search_read_only_and_no_answers` | 通过 |
| ST-10 | SEC-06 | 伪造动作、角色、目标与失效操作者被拒 | 请求体注入 `role/status/student/set_status`；停用导师后调用状态机 | 伪造参数不生效、返回 403/409；停用操作者抛 PermissionDenied | `test_forged_action_role_and_target_are_not_trusted`、`test_inactive_or_reassigned_actor_is_rechecked` | 通过 |
| ST-11 | SEC-06 | 数据库唯一约束与并发名额不超卖 | 5 组双连接并发竞争最后一席/同时确认两机会/确认与取消/重复取消/作废后建草稿 | 每场恰一成功一 409；唯一有效申请与唯一确认约束生效，名额不超卖 | `RaceTests` 5 项、`test_unique_confirmation_and_active_pair_in_database`、`test_mysql_retains_multiple_terminal_rows_and_one_active` | 通过 |
| ST-12 | SEC-06 | 事务失败回滚状态、名额与事件 | mock 审计事件写入抛 DatabaseError | 返回 503 且不泄露数据库细节；状态、版本、名额、事件均回滚 | `test_event_failure_rolls_back_status_seat_notice_and_version` | 通过 |
| ST-13 | SEC-07 | 生产安全配置与响应头 | `DEBUG=False` 下访问登录页、检查 Cookie 与安全头 | HTTP→HTTPS 301，csrftoken 带 Secure/HttpOnly，`X-Frame-Options=DENY`、`X-Content-Type-Options=nosniff`、`Content-Security-Policy` 存在、`Server` 不含版本信息 | `test_production_redirect_and_secure_cookie`、`test_mysql_uses_innodb_and_read_committed`、ZAP 报告 | 通过 |
| ST-14 | SEC-07 | ZAP 动态扫描无高危漏洞 | ZAP 2.17.1 Spider + Active Scan 对生产配置实例扫描；首轮 3 类加固项修复后复扫 | High 0 / Medium 0 / Low 0（仅信息类 154）；CSP 头、中性 Server 头、CSRF Cookie HttpOnly 均已修复 | `zap_report.html`、`scan_summary.md` | 通过 |
| ST-15 | SEC-08 | 登录频率限制 | 同一来源连续 20 次错误登录后再请求 | 前 20 次 200，第 21 次 429 + `Retry-After: 300`，写入 `login_limited` 审计 | `test_login_rate_limit` | 通过 |
| ST-16 | SEC-08 | 申请表单提交频率限制 | 单账号超过表单提交上限（测试中以 limit=1 模拟） | 超限返回 429 + `Retry-After: 60`；其他账号不受影响 | `test_submission_limit_is_per_account` | 通过 |

## 三、用例统计

| 类别 | 数量 | 要求 | 达标 |
|---|---|---|---|
| 功能测试用例 | 30 | ≥ 20 | ✅ |
| 安全测试用例 | 16 | ≥ 5 | ✅ |
| 合计 | 46 | — | 全部通过 |

> 用例与 70 项自动化测试的映射关系：功能用例与安全用例合计覆盖全部 70 项自动化测试中的核心场景；完整 70 项原始断言输出见 `docs/acceptance/tests.txt`，并发与 MySQL 核验见 `docs/acceptance/mysql.txt`、`docs/acceptance/demo.txt`。
