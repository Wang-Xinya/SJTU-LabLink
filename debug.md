# 导师注册修改2调试说明

## 1. 确认运行的是当前项目

先停止旧的 Django 进程，再在项目根目录启动：

```powershell
cd D:\\AllHere\\2026_Software_Cource\\for_codex\\SJTU_Lablink
Get-Process python -ErrorAction SilentlyContinue | Stop-Process
$env:LABLINK_DEBUG = '1'
.\\.venv\\Scripts\\python.exe src/manage.py migrate
.\\.venv\\Scripts\\python.exe src/manage.py runserver 127.0.0.1:8000
```

浏览器必须访问 `http://127.0.0.1:8000/`。如果同时运行了其他 Django 项目，可能看到旧页面。

## 2. 确认使用的数据库文件

```powershell
.\\.venv\\Scripts\\python.exe src/manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default']['NAME'])"
```

默认数据库应为项目下的 `src/db.sqlite3`。

## 3. 检查导师申请记录

```powershell
.\\.venv\\Scripts\\python.exe src/manage.py showmigrations accounts labs
.\\.venv\\Scripts\\python.exe src/manage.py shell -c "from accounts.models import AdvisorRegistration; print(list(AdvisorRegistration.objects.values('id','username','status','created_at')))"
```

提交导师注册后，应出现一条 `status='pending'` 的记录。

## 4. 检查管理员权限

```powershell
.\\.venv\\Scripts\\python.exe src/manage.py shell -c "from accounts.models import User; print(list(User.objects.values('username','role','is_active','is_staff','is_superuser')))"
```

审核页面要求当前用户启用，并且是超级管理员或 `role='admin'`。页面地址是 `http://127.0.0.1:8000/accounts/advisor-registrations/`，顶部会显示待审核数量。

## 5. 检查提交成功提示

提交成功后地址应为 `/accounts/register/advisor/?submitted=1`，页面应显示绿色提示“导师注册申请已成功提交，等待管理员审核”。如果地址没有 `submitted=1`，请重启 `runserver` 并用 Ctrl+F5 强制刷新。

## 6. 自动化验证

```powershell
$env:LABLINK_DEBUG = '1'
.\\.venv\\Scripts\\python.exe src/manage.py test test --top-level-directory test --noinput
.\\.venv\\Scripts\\python.exe src/manage.py check
.\\.venv\\Scripts\\python.exe src/manage.py makemigrations --check --dry-run
```

当前项目应通过 26 项测试，并显示 `No changes detected`。

