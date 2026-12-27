# C 部分：申请表单与提交模块交接说明

## 已实现功能

- 导师在本人公告的「配置申请表单」页面新增、编辑、删除字段。
- 字段类型：`text`（单行文本）、`textarea`（多行文本）、`single_choice`（单选题）。
- 每条公告最多 20 个字段；单选题需配置 2–20 个不重复选项，每项最多 100 字。
- 公告处于 `draft` 或 `closed` 时可以编辑字段；`published` 和 `archived` 状态只读。
- 学生只能对公开、状态为 `published` 且未过截止时间的公告提交申请。
- 提交时服务端动态构造 Django Form，校验必填、长度和单选题选项白名单。
- 申请、答案和初始 `submitted` 事件在同一数据库事务中创建。
- 学生可以在「我的申请」查看本人申请和答案；其他学生访问申请详情得到 404。
- 有申请记录的公告不可删除；有答案引用的表单字段不可删除。

## 核心模型

### `opportunities.FormField`

| 字段 | 说明 |
|---|---|
| `opportunity` | 所属招生公告 |
| `label` | 字段名称 |
| `field_type` | `text` / `textarea` / `single_choice` |
| `required` | 是否必填 |
| `options` | 单选题选项 JSON 数组；文本字段为空数组 |
| `position` | 显示顺序，数值越小越靠前 |

### `applications.Application`

| 字段 | 说明 |
|---|---|
| `student` | 申请学生 |
| `opportunity` | 申请对应的公告 |
| `status` | 初始为 `submitted` |
| `submitted_at` / `updated_at` | 时间戳 |

已预留状态值：`draft`、`submitted`、`under_review`、`accepted`、`rejected`、`withdrawn`、`confirmed`、`cancelled`。

有效申请状态目前定义为 `draft`、`submitted`、`under_review`、`accepted`、`confirmed`。MySQL 生成列与复合唯一索引保证同一学生对同一公告最多存在一份有效申请。被撤回、拒绝或取消后，后续可重新申请。

### `applications.ApplicationAnswer`

每个回答对应一个表单字段，并保存 `field_label_snapshot`、`field_type_snapshot`、`field_order_snapshot`。导师后来修改字段名称、类型或顺序，不会覆盖已提交申请的历史展示信息。

### `applications.ApplicationEvent`

初次提交时写入一条事件：`from_status=""`、`to_status="submitted"`、`actor=提交学生`。后续状态流转应继续追加事件，不要覆盖或删除历史记录。

## D 部分对接建议（原始交接记录）

1. 导师待审核申请可从 `Application.objects.filter(opportunity__owner=request.user)` 查询，并使用 `select_related("student", "opportunity")`、`prefetch_related("answers")`。
2. 每次状态变更应在 `transaction.atomic()` 中锁定 `Application`，校验当前状态、操作者角色和公告归属，再更新 `application.status` 与 `updated_at`。
3. 每次状态变更后追加 `ApplicationEvent(application=..., actor=..., from_status=旧状态, to_status=新状态, note=...)`。
4. 导师只能处理自己公告下的申请；学生只能查看、撤回自己的申请。管理员不能代替导师作出录取决定。
5. 名额确认需要单独锁定公告并检查现有确认记录；不要把“收到申请数”当作“已占用名额数”。

## 路由

- `opportunities:<pk>/form/`：导师查看表单字段配置。
- `opportunities:<pk>/form/new/`：新增字段。
- `opportunities:<pk>/form/<field_pk>/edit/`：编辑字段。
- `opportunities:<pk>/form/<field_pk>/delete/`：删除字段。
- `applications/opportunity/<pk>/apply/`：学生提交申请。
- `applications/`：学生本人申请列表。
- `applications/<pk>/`：学生本人申请详情。

## D 部分接续结果

已实现草稿、审核、撤回、双选、取消、名额约束和申请审计。提交入口保留，正式规则和验收命令见 [D 模块说明](application-workflow.md)。附件上传未纳入本次开发。
