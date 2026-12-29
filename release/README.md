# 发布说明

本地演示按[项目 README](../README.md)启动。华为云 ECS 的环境、配置路径、部署流程和验收记录见[部署手册](../docs/05%20部署手册.docx)。

## 发布前核对

1. 使用与待发布版本匹配的 `src/` 和 `requirements.txt`。部署手册中的 `ecs/` 和 `lablink-ip.py` 随独立部署材料提供。排除虚拟环境、本地数据库、密钥和测试数据。
2. 备份业务库，配置独立 MySQL 账号和连接参数。设置 `LABLINK_DEBUG=0`、`LABLINK_SECRET_KEY` 和 `LABLINK_ALLOWED_HOSTS`，按手册配置 HTTPS 和可信反向代理。
3. 在目标环境执行迁移和静态文件收集。用 Gunicorn 加载 `config.wsgi:application`，由 Nginx 提供静态文件并代理动态请求。
4. 更新后核对首页、登录、静态资源和申请附件上传。申请表最多接收一个 2 MiB 的 PDF，网关应为表单的其他字段和请求封装预留空间。
