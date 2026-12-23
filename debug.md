# 导师注册调试说明（MySQL 8.4）

## 1. 确认运行的是当前项目

在当前项目根目录打开 PowerShell。若已有本项目的开发服务器，请在对应窗口按 Ctrl+C 停止。使用团队服务器时按 [MySQL 配置](docs/mysql.md) 设置连接参数，跳过本地实例启动命令。

```powershell
.\.venv\Scripts\python.exe tools/local_mysql.py
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py migrate
.\.venv\Scripts\python.exe src/manage.py runserver 127.0.0.1:8000
```

浏览器必须访问 `http://127.0.0.1:8000/`。如果同时运行了其他 Django 项目，可能看到旧页面。

## 2. 确认 MySQL 连接

```powershell
.\.venv\Scripts\python.exe src/manage.py shell -c "from django.db import connection; c = connection.cursor(); c.execute('SELECT DATABASE(), VERSION(), @@port'); print(connection.vendor, c.fetchone())"
```

本机课设模式应显示 `mysql`、库名 `lablink`、MySQL 8.4 版本和端口 `13306`。SQLite 已停用。

## 3. 检查导师申请记录

```powershell
.\.venv\Scripts\python.exe src/manage.py showmigrations accounts labs
.\.venv\Scripts\python.exe src/manage.py shell -c "from accounts.models import AdvisorRegistration; print(list(AdvisorRegistration.objects.values('id','username','status','created_at')))"
```

提交导师注册后，应出现一条 `status='pending'` 的记录。

## 4. 检查管理员权限

```powershell
.\.venv\Scripts\python.exe src/manage.py shell -c "from accounts.models import User; print(list(User.objects.values('username','role','is_active','is_staff','is_superuser')))"
```

审核页面要求当前用户启用，并且是超级管理员或 `role='admin'`。页面地址是 `http://127.0.0.1:8000/accounts/advisor-registrations/`，顶部会显示待审核数量。

## 5. 检查提交成功提示

提交成功后地址应为 `/accounts/register/advisor/?submitted=1`，页面应显示绿色提示“导师注册申请已成功提交，等待管理员审核”。如果地址没有 `submitted=1`，请重启 `runserver` 并用 Ctrl+F5 强制刷新。

## 6. 自动化验证

```powershell
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput
.\.venv\Scripts\python.exe src/manage.py check
.\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run
```

本次 [MySQL 验收记录](docs/acceptance/README.md) 包含 70 项通过的测试。迁移检查应显示 `No changes detected`。

