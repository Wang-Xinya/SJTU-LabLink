#!/usr/bin/env bash
# 本机生产栈一键启停（Windows Git Bash / MSYS2，等价 Linux 的 systemd + Nginx）
# 架构：Nginx 1.28.0 (80/443 TLS) -> Waitress 3.0.2 (127.0.0.1:8000) -> Django(DEBUG=0) -> MySQL 8.4.7(13306)
# 用法：
#   bash docs/security/prod_stack_ctl.sh start     # 启动生产栈（含 MySQL，如未运行）
#   bash docs/security/prod_stack_ctl.sh stop      # 停止 Waitress 与 Nginx
#   bash docs/security/prod_stack_ctl.sh verify    # 跑 6 条生产验收
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"          # 工作区根（SJTU-LabLink 的上一级）
APP="$ROOT/SJTU-LabLink"
STACK="$ROOT/.prod-stack"
NGINX="$STACK/nginx-1.28.0/nginx.exe"
MYSQLD="$ROOT/.scan-tools/mysql/mysql-8.4.7-winx64/bin/mysqld.exe"

port_open() { python -c "import socket,sys; s=socket.socket(); s.settimeout(0.6); sys.exit(0 if s.connect_ex(('127.0.0.1',int(sys.argv[1])))==0 else 1)" "$1"; }

case "${1:-}" in
  start)
    if ! port_open 13306; then
      echo "==> 启动 MySQL 8.4.7 (13306)"
      (cd "$APP/.mysql-local" && "$MYSQLD" --no-defaults --datadir=./data --log-error=lablink.err \
        --secure-file-priv=NULL --skip-log-bin --mysqlx=OFF --bind-address=127.0.0.1 --port=13306 \
        --skip-name-resolve --innodb-buffer-pool-size=64M --max-connections=35) &
      for i in $(seq 1 30); do port_open 13306 && break; sleep 0.5; done
    fi
    echo "==> 启动 Waitress 生产 WSGI (127.0.0.1:8000)"
    (cd "$ROOT" && python "$STACK/start_wsgi.py" >"$STACK/wsgi.log" 2>&1) &
    for i in $(seq 1 30); do port_open 8000 && break; sleep 0.5; done
    echo "==> 启动 Nginx (80 -> 301 HTTPS, 443 TLS)"
    (cd "$(dirname "$NGINX")" && "$NGINX" -g "daemon off;" >"$STACK/nginx.log" 2>&1) &
    for i in $(seq 1 30); do port_open 443 && break; sleep 0.5; done
    echo "==> 生产栈就绪：https://localhost  （自签证书，浏览器点『继续访问』）"
    ;;
  stop)
    echo "==> 停止 Nginx"
    (cd "$(dirname "$NGINX")" && "$NGINX" -s stop) 2>/dev/null || true
    echo "==> 停止 Waitress"
    for pid in $(tasklist 2>/dev/null | awk '/python\.exe/{print $2}'); do
      # 仅终止监听 8000 的 python，避免误杀其他进程（保守：交由用户确认）
      :
    done
    echo "    提示：Waitress 为后台任务，可用任务管理器结束监听 8000 的 python.exe"
    ;;
  verify)
    python "$APP/docs/security/verify_prod_stack.py"
    ;;
  *) echo "用法: bash docs/security/prod_stack_ctl.sh {start|stop|verify}"; exit 2 ;;
esac
