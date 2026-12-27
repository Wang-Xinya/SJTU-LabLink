# MySQL 8.4 环境与验收

项目统一使用 Django 的 MySQL 后端、mysqlclient、utf8mb4 和 InnoDB。连接隔离级别为 READ COMMITTED，启用严格模式。旧的 `LABLINK_DB_PATH` 不再使用。更换数据库不会自动迁移其他人电脑上的历史业务数据。

## 本机课设模式

安装 MySQL Server 8.4，在项目根目录按 README 安装依赖后执行：

```powershell
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe tools/local_mysql.py
.\.venv\Scripts\python.exe src/manage.py migrate
.\.venv\Scripts\python.exe src/manage.py runserver
```

- 使用系统已安装的 MySQL 二进制文件。默认搜索 PATH 及 Windows 标准安装路径，其他位置可以传入 `--mysqld "完整路径\mysqld.exe"`。
- 该脚本在后台启动独立实例，监听 `127.0.0.1:13306`，不注册系统服务。重启电脑后再次执行第一组命令。原有 Windows 服务不用停。
- 使用 `lablink` 数据库和同名本机专用账号。随机密码保存在 `.mysql-local/client.json`。该目录还保存数据、日志和初始化凭据，已排除在 Git 外，请勿分享或在运行期间移动、删除。
- Django 仅在 DEBUG 模式且没有设置任何 `LABLINK_MYSQL_*` 环境变量时读取这份本机配置。使用已配置的团队数据库时跳过 `tools/local_mysql.py`。
- 本地实例关闭二进制日志，仅用于开发。业务库与两个可抛弃的数据库分离。Django 测试自动创建和删除 `test_lablink`。演示脚本仅在成功新建 `demo_lablink` 后使用它，并在退出时删除该临时库。请勿在这两个库中存储正式数据。

## 已有 MySQL 服务器

先准备 utf8mb4 数据库及专用账号。可由具备建库权限的人员在空环境中运行以下 SQL。

```sql
CREATE DATABASE lablink CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
```

通过环境变量配置连接，密码由本机交互输入或部署系统提供。不要把真实口令写入源码或命令历史。

```powershell
$env:LABLINK_MYSQL_HOST = '127.0.0.1'
$env:LABLINK_MYSQL_PORT = '3306'
$env:LABLINK_MYSQL_DATABASE = 'lablink'
$env:LABLINK_MYSQL_USER = 'lablink'
$env:LABLINK_MYSQL_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'MySQL 密码' -AsSecureString)).Password
.\.venv\Scripts\python.exe src/manage.py migrate
```

本地开发另设 `LABLINK_DEBUG=1`。生产环境按发布说明配置密钥和域名，迁移账号需要建表和修改索引权限。运行时账号只授予业务所需权限。测试和演示在隔离的开发环境执行，不给生产应用账号授予建库权限。

## 三个唯一性规则

MySQL 适配迁移为应用和账号模块增加可空的存储生成列。数据库根据状态自动更新它们。符合条件的行需满足唯一索引，其他行生成 NULL，可保留多条历史记录。

| 规则 | 生成列非空的条件 | 唯一索引列 |
|---|---|---|
| 同人同公告一份有效申请 | 草稿、已提交、审核中、拟接收、已确认 | student_id、opportunity_id、active_key |
| 每位学生最多一份确认 | 已确认 | student_id、confirmed_key |
| 同名导师仅一份待审注册 | 待审核 | pending_username，即小写用户名 |

复查方法：

```powershell
.\.venv\Scripts\python.exe src/manage.py check --database default
.\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput
.\.venv\Scripts\python.exe -X utf8 test/demo_workflow.py
```

`test/test_workflow.py` 直接验证存储引擎、连接字符集、事务隔离级别、重复记录写入失败、历史记录保留、5 组并发竞争以及事件写入失败的事务回滚。
