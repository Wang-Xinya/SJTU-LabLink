# 发布说明

> **E 模块交接**　测试和部署统一使用 MySQL 8.4 / InnoDB。SQLite 已停用。部署包请排除 `.mysql-local/`、`.env`、本地数据库文件和虚拟环境。

本地课程演示步骤见 [项目 README](../README.md)。使用 [MySQL 8.4 配置](../docs/mysql.md) 连接 InnoDB。迁移文件已纳入源码，请将数据库和密钥排除在版本控制之外。

面向正式域名的完整可复现部署流程（含 Nginx / Gunicorn / 网关限速 / HTTPS+HSTS 配置与验收清单）见 [部署手册](../docs/security/deployment_manual.md)。

在面向公共网络的环境部署前完成以下配置。

1. 保持 `LABLINK_DEBUG` 未设置，注入足够长的随机 `LABLINK_SECRET_KEY`，并用 `LABLINK_ALLOWED_HOSTS` 设置逗号分隔的正式域名。
2. 使用生产 WSGI 服务加载 `config.wsgi:application`，工作目录设为 `src`。配置 HTTPS，并确保 WSGI 收到正确的请求协议。当前应用不直接信任客户端提供的转发协议和 IP 请求头。生产启用安全 Cookie、HTTPS 重定向及 HSTS。
3. 运行 `manage.py migrate` 与 `manage.py collectstatic --noinput`，由服务器提供 `src/staticfiles`，并执行 `manage.py check --deploy`。子域 HSTS 与 preload 应按实际域名策略决定。
4. 当前应用的登录限速使用进程内缓存和 `REMOTE_ADDR`。多进程或反向代理部署前，在网关基于可信客户端地址补充限速，并规划共享缓存。不要信任浏览器自行填写的转发地址。
5. 限制数据库、审计记录和密钥的访问权限，建立备份及审计保留策略。项目独立实例仅用于本机课程演示。生产环境另行配置 MySQL，限制应用账号权限，并独立管理备份、恢复和日志。

首次执行实验室一对多结构迁移前，请另行备份数据库。仓库提供的数据迁移会把旧实验室的单导师归属复制到导师的实验室外键，再删除旧的实验室所有者字段。共享关联不能无损退回原来的单导师结构。
