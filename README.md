# SJTU LabLink

> [!IMPORTANT]
> **从 D 模块起，开发、测试和部署统一使用 MySQL 8.4（InnoDB）。SQLite 已停用。**
> 拉取本次更新后，请重新安装 `requirements.txt` 中的依赖，按 [MySQL 配置](docs/mysql.md) 启动数据库，再执行 `migrate`。
> 原来的 `src/db.sqlite3` 和 `LABLINK_DB_PATH` 不再生效。旧数据不会自动导入，请先保留本地备份。

上海交通大学本科生科研实验室双选与导师匹配平台。当前交付覆盖账号认证、导师及实验室主页、招生公告、自定义申请表单、导师审核、学生双选、名额管理与申请审计。

## 1. 本地启动

在 `SJTU_Lablink` 目录打开 PowerShell。使用 Python 3.10 或更新的兼容版本，本项目用 Python 3.13 验证。

数据库使用 MySQL 8.4 和 InnoDB。本机课设模式要求已安装 MySQL Server 8.4，可与原有 Windows 服务并存。团队使用已有服务器时请按 [MySQL 配置](docs/mysql.md) 设置环境变量，跳过独立实例的启动命令。

创建环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

首次运行和重启电脑后，在项目目录启动专用 MySQL 实例。它只监听 `127.0.0.1:13306`，首次运行自动初始化 `lablink`，重复执行会检测已运行的实例。

```powershell
.\.venv\Scripts\python.exe tools/local_mysql.py
```

初次运行项目（且创建管理员）：

```powershell
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py migrate
.\.venv\Scripts\python.exe src/manage.py createsuperuser
.\.venv\Scripts\python.exe src/manage.py runserver
```

已创建管理员时可跳过 `createsuperuser`。更新代码后，先运行 `migrate` 再启动服务。D 模块迁移保留已有申请，增加版本号、通知接收人和学生唯一确认约束。

```powershell
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py migrate
.\.venv\Scripts\python.exe src/manage.py runserver
```

运行后在浏览器打开 `http://127.0.0.1:8000/`。

公告、导师和实验室列表每页最多显示 12 条。导师和实验室目录支持按学院筛选，选择「全部学院」即可清除筛选。

首次迁移后的新数据库不会自动创建演示账号。请先通过 `createsuperuser` 创建管理员；再从注册页面创建学生账号。导师注册后需要管理员在「平台管理」→「导师注册审核」中审核通过，才可以使用导师账号登录。

## 2. 当前功能

1. 注册页可选学生或导师。学生注册后可立即登录。导师需填写主页，选择已有实验室或填写新实验室资料。新实验室注册时不填写招生状态，招生状态由导师发布的公告决定。
2. 管理员登录后进入「平台管理」→「导师注册审核」，核对资料并通过申请。此时系统创建导师账号和主页，并关联或创建实验室。
3. 用导师注册时填写的用户名和密码登录。右上角显示当前用户名。同一实验室的多位导师都能在工作台编辑实验室主页。
4. 新建公告并保存草稿，在「预览与维护」中配置申请表单，支持单行文本、多行文本和单选题；公告发布期间表单只读，关闭招生后可调整。
5. 学生打开正在招生且已配置表单的公告，填写并提交申请；系统保存申请记录、答案快照和初始提交事件，并阻止同一学生重复提交有效申请。
6. 学生在「我的申请」保存或继续草稿、查看进度、在审核前撤回、确认或取消。导师在「导师工作台 → 申请审核」处理本人公告的申请。导师通过预占一席，学生确认沿用名额，取消释放一席。
7. 按导师姓名检索公告。导师可在「预览与维护」中确认删除自己的公告；已有申请记录的公告不可删除。管理员可在「公告管理」填写原因下架公告。
8. 管理员在「平台管理 → 申请审计」按申请、公告、状态或操作人筛选事件。名额总数调整和拒绝访问记录在「审计记录」中查看。

导师提交注册后会返回导师注册页面，并显示绿色的“已成功提交，等待管理员审核”提示。管理员进入「平台管理」→「导师注册审核」即可看到待审核申请。

## 3. 运行测试

请在开发实例上运行。测试使用独立的 `test_lablink` 库，演示使用 `demo_lablink` 库，不要在这两个库中存放业务数据。

```powershell
$env:LABLINK_DEBUG = '1'
& .\.venv\Scripts\python.exe src/manage.py test test --top-level-directory test --noinput
& .\.venv\Scripts\python.exe src/manage.py makemigrations --check --dry-run
```

运行独立的 D 模块演示。脚本使用独立的 MySQL 临时库 `demo_lablink` 和三个模拟会话，不会给本地站点添加账号或数据。

```powershell
.\.venv\Scripts\python.exe -X utf8 test/demo_workflow.py
```

- [D 模块状态机、演示与验收](docs/application-workflow.md)
- [D 模块交付记录、页面截图和 MySQL 测试结果](docs/acceptance/README.md)
- [实现说明与权限矩阵](docs/implementation.md)
- [C 部分与 D 部分接口说明](docs/applications-handoff.md)
- [发布配置与部署边界](release/README.md)
