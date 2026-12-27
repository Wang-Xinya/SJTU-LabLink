# D 模块验收记录

> [!IMPORTANT]
> 后续开发、测试和部署统一使用 **MySQL 8.4 / InnoDB**。SQLite 已停用。初次拉取请先阅读 [数据库配置](../mysql.md)。

本次复核使用 Python 3.13、Django 5.2.20 和 MySQL 8.4.13。70 项自动化测试全部通过，包含原有 42 项和新增 28 项。截图和演示使用虚构数据。

[离线验收报告（下载 HTML 后打开）](report.html) · [状态迁移矩阵](../application-workflow.md) · [完整测试输出](tests.txt) · [数据库核验](mysql.txt) · [双选演示输出](demo.txt)

## 逐项核验

| 交付项 | 核验结果 |
|---|---|
| 申请状态机 | 验证了 8 个状态与 8 种详情页操作的组合，另测草稿保存、作废、提交和重新申请。 |
| 名额管理 | 导师通过预占一席，学生确认不增加占用，取消释放一席。缩减总量时校验已占人数。 |
| 管理员审计 | 可按申请查操作者、时间、前后状态、名额变化和原因。管理员无权代审，审计页不展示申请答案。 |
| 并发与回滚 | 5 组双连接测试分别覆盖争最后一席、同时确认两个机会、确认与取消、重复取消、作废后并发创建草稿。模拟审计写入失败后，状态与名额均未改变。 |
| MySQL | 18 张表使用 InnoDB，3 个唯一索引已存在。连接使用 utf8mb4 和 READ COMMITTED。复核结束后未残留演示库或测试库。 |

## 运行证据

下图展示同一份申请的六条事件。审计页按时间倒序展示，最下方为创建草稿，最上方为取消双选。

![管理员按申请查看的六条状态变更和名额变化](application_audit.png)

[导师收件列表](review_applications.png) · [导师审核](accept.png) · [学生确认](confirm.png)

## 复现与后续交接

在项目根目录按 [启动说明](../../README.md) 配置开发库和依赖后执行以下命令。

```powershell
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py check --database default
.\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe src/manage.py migrate --check
.\.venv\Scripts\python.exe -X utf8 test/demo_workflow.py
.\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput -v 2
```

本次复核覆盖 D 部分及已有功能的回归测试。E 部分仍需单独完成 Bandit、ZAP、正式测试文档、部署及部署手册。
