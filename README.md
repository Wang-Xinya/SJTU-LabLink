# SJTU LabLink

上海交通大学本科生科研实验室双选与导师匹配平台。学生可以查找招生机会、提交申请并确认双选，导师可以发布公告、审核申请并管理名额

<img src="images/平台展示.png" width="1000">

## 主要功能

- **访客与学生**　按学院浏览导师和实验室，按导师、关键词、方向或招生状态筛选公告。学生注册后即可登录，可保存申请草稿、上传 PDF、查看进度、在审核前撤回申请。
- **导师**　注册时填写个人主页，关联或新建实验室。审核通过后，可与同室导师共同维护实验室主页，独立管理本人的公告、申请表单和审核结果。
- **管理员**　审核导师注册，管理账号启停和角色，下架公告，查询操作日志与申请状态变化。

导师通过申请时预占一个名额。学生确认后沿用该名额，每名学生同时只能确认一个机会。取消双选后释放名额

## 部署情况

项目已在华为云 ECS 上完成部署，地址为 [https://122.9.7.38/](https://122.9.7.38/)，部署手册见 [部署手册](docs/05%20部署手册.docx)

服务器使用 Ubuntu 22.04、Nginx、Gunicorn、Django 和 MySQL。发布包与本地开发环境的区别见[发布说明](release/README.md)

## 本地启动（Windows PowerShell）

在项目根目录（含 `requirements.txt`）打开 PowerShell。安装 Python 3.13 和 MySQL Server 8，确保能找到 `mysqld.exe`。本地验收使用 Python 3.13.5、Django 5.2.20 和 MySQL 8.0.44

### 首次运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tools/local_mysql.py
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py migrate
.\.venv\Scripts\python.exe src/manage.py createsuperuser
.\.venv\Scripts\python.exe src/manage.py runserver
```

打开 [本地首页](http://127.0.0.1:8000/)。新库没有预设账号。先在注册页提交导师资料，再用管理员账号进入「平台管理 → 导师注册审核」。审核通过后，导师即可登录，在「导师工作台」创建公告、配置申请表单并发布

### 日常启动

```powershell
.\.venv\Scripts\python.exe tools/local_mysql.py
$env:LABLINK_DEBUG = '1'
.\.venv\Scripts\python.exe src/manage.py runserver
```

按 `Ctrl+C` 停止 Django。拉取依赖或模型变更后，重新安装依赖并在启动前执行 `migrate`

### 数据库配置

- 本地脚本启动独立实例，默认监听 `127.0.0.1:13306`。端口占用时在脚本命令后加 `--port 13307`，脚本会记住端口。找不到服务端程序时，可加 `--mysqld "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe"` 指定实际路径
- 本地数据库和连接配置保存在 `.mysql-local/`。请保留该目录并避免提交或打包。项目使用 MySQL，不读取 SQLite 文件
- 使用已有 MySQL 实例时，跳过本地脚本，提前建好数据库，设置 `LABLINK_MYSQL_HOST`、`LABLINK_MYSQL_PORT`、`LABLINK_MYSQL_DATABASE`、`LABLINK_MYSQL_USER` 和 `LABLINK_MYSQL_PASSWORD`。设置任何一项后，应用将停止读取本地脚本的连接配置

## 项目目录

| 路径 | 内容 |
| --- | --- |
| `src/` | Django 应用、数据库迁移、模板和静态资源 |
| `tools/local_mysql.py` | Windows 本地 MySQL 启动脚本 |
| `docs/` | 01–05 号文档、项目汇报 PPT 和 AI 使用报告 |
| `release/` | 正式发布说明 |

功能用例、安全控制验收结果及扫描结果见[测试计划与测试报告](docs/04%20测试计划与测试报告.docx)
