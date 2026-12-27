#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SJTU LabLink · 远程一键部署助手（华为云 ECS / Ubuntu 22.04/24.04）

拿到服务器公网 IP 与 root 密码后，通过 SSH 全自动完成：
  只读探测 -> 上传 deploy.sh -> --dry-run 复核 -> 真实部署 -> 6 条验收 -> 保存实测日志

用法（凭据只从命令行/环境变量传入，不写入任何文件，日志中一律脱敏）：
  python docs/security/remote_deploy.py --check
  python docs/security/remote_deploy.py --host <公网IP> --password '<root密码>' \
      [--domain <域名>] [--admin-password '<强口令>'] [--mysql-root-pass ''] \
      [--dry-run-only]
  # 密码也可由 LABLINK_SSH_PASSWORD 环境变量提供

前置：本机需 paramiko（pip install paramiko）；服务器需已放行 TCP 22/80/443，
且区域为中国香港/亚太-新加坡等非中国大陆节点（大陆节点需 ICP 备案，见
huawei_cloud_deploy_guide.md 1.4）。
"""
import argparse
import os
import re
import shlex
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEPLOY_SH = HERE / "deploy.sh"
OUT = HERE / "remote_deploy_acceptance.txt"

SENSITIVE = re.compile(
    r"(PASSWORD|PASS|SECRET_KEY|KEY)=('[^']*'|\"[^\"]*\"|\S+)", re.IGNORECASE
)


def redact(text):
    """日志脱敏：任何口令/密钥的值都替换成 ***"""
    return SENSITIVE.sub(lambda m: m.group(1) + "=***", str(text))


def main():
    ap = argparse.ArgumentParser(description="SJTU LabLink 远程一键部署助手")
    ap.add_argument("--host", help="服务器公网 IP")
    ap.add_argument("--user", default="root")
    ap.add_argument("--port", type=int, default=22)
    ap.add_argument("--password", default=os.environ.get("LABLINK_SSH_PASSWORD", ""),
                    help="SSH 密码（推荐用 LABLINK_SSH_PASSWORD 环境变量）")
    ap.add_argument("--domain", default="", help="默认 <host>.sslip.io（免 DNS、免备案）")
    ap.add_argument("--admin-user", default="admin")
    ap.add_argument("--admin-email", default="")
    ap.add_argument("--admin-password", default="", help="Django 后台管理员口令，自己定")
    ap.add_argument("--mysql-root-pass", default="", help="Ubuntu auth_socket 免密时留空")
    ap.add_argument("--dry-run-only", action="store_true", help="只上传并预演，不真实部署")
    ap.add_argument("--check", action="store_true", help="仅自检本地工具链，不联网")
    args = ap.parse_args()

    lines = []
    def p(s=""):
        s = redact(s)
        print(s, flush=True)
        lines.append(s)

    def save():
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    p("=" * 76)
    p("SJTU LabLink 远程一键部署助手 · " + time.strftime("%Y-%m-%d %H:%M:%S"))
    p("=" * 76)

    if args.check:
        ok = True
        try:
            import paramiko
            p(f"[OK] paramiko {paramiko.__version__}")
        except ImportError:
            p("[缺失] paramiko —— 执行 pip install paramiko")
            ok = False
        p(f"[{'OK' if DEPLOY_SH.is_file() else '缺失'}] deploy.sh: {DEPLOY_SH}")
        ok = ok and DEPLOY_SH.is_file()
        p(f"[OK] 日志输出: {OUT}")
        p("自检结论: " + ("通过，等待 --host / --password 即可连接" if ok else "未通过，请先补齐依赖"))
        save()
        return 0 if ok else 1

    if not args.host or not args.password:
        p("需要 --host 与 --password（或 LABLINK_SSH_PASSWORD）。")
        p("请先 --check 自检；参数说明见文件头部注释。")
        return 2

    import paramiko

    domain = args.domain or f"{args.host}.sslip.io"
    admin_email = args.admin_email or f"admin@{domain}"
    admin_password = args.admin_password or "LabLink-Admin-2026!"

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        p(f"[1/6] 连接 {args.user}@{args.host}:{args.port} ...")
        client.connect(args.host, port=args.port, username=args.user,
                       password=args.password, look_for_keys=False,
                       allow_agent=False, timeout=20, banner_timeout=30)
        p("      连接成功")

        def run(cmd, timeout=1800, label=None):
            """流式执行远程命令，实时打印并收集输出，避免缓冲区写满阻塞"""
            if label:
                p(f"\n>>> {redact(label)}")
            chan = client.get_transport().open_session()
            chan.settimeout(timeout)
            chan.exec_command(cmd)
            buf = []
            while True:
                got = False
                while chan.recv_ready():
                    chunk = chan.recv(65536).decode("utf-8", "replace")
                    buf.append(chunk)
                    for ln in chunk.splitlines():
                        p("    " + ln)
                    got = True
                while chan.recv_stderr_ready():
                    chunk = chan.recv_stderr(65536).decode("utf-8", "replace")
                    buf.append(chunk)
                    for ln in chunk.splitlines():
                        p("    " + ln)
                    got = True
                if chan.exit_status_ready() and not got:
                    break
                if not got:
                    time.sleep(0.15)
            code = chan.recv_exit_status()
            chan.close()
            return code, "".join(buf)

        # --- 2. 只读探测 ---
        p("[2/6] 只读探测服务器环境（不改动系统）")
        run("uname -a; . /etc/os-release; echo \"OS=$PRETTY_NAME\"; "
            "free -m | head -2; df -h / | tail -1; "
            "echo '--- 监听端口 ---'; ss -lntp | head -15", label="只读环境探测")

        # --- 3. 上传脚本 ---
        p("[3/6] 上传 deploy.sh")
        with client.open_sftp() as sftp:
            sftp.put(str(DEPLOY_SH), "/root/deploy.sh")
            sftp.chmod("/root/deploy.sh", 0o755)
        run("ls -l /root/deploy.sh; bash -n /root/deploy.sh && echo '语法检查通过'",
            label="确认上传与脚本语法")

        # --- 4. 预演复核 ---
        p("[4/6] 先跑 --dry-run 复核 10 步（零改动）")
        code, _ = run("bash /root/deploy.sh --dry-run", label="deploy.sh --dry-run")
        if code != 0:
            p("预演未通过，已停止；按上面输出排查后再试。")
            save()
            return 1

        if args.dry_run_only:
            p("[完成] 仅预演模式，服务器未做任何改动。")
            save()
            return 0

        # --- 5. 真实部署 ---
        p("[5/6] 执行真实部署")
        deploy_cmd = (
            "sudo "
            f"DOMAIN={shlex.quote(domain)} "
            f"ADMIN_USER={shlex.quote(args.admin_user)} "
            f"ADMIN_EMAIL={shlex.quote(admin_email)} "
            f"ADMIN_PASSWORD={shlex.quote(admin_password)} "
            f"MYSQL_ROOT_PASS={shlex.quote(args.mysql_root_pass)} "
            "bash /root/deploy.sh"
        )
        code, _ = run(deploy_cmd, timeout=3600, label="真实部署")
        if code != 0:
            p("部署脚本返回非零，已保存完整日志；按 deploy_commands.md 第 10 节回滚。")
            p("常见原因：安全组未放行 80/443、大陆节点未备案、域名未解析、Certbot 校验失败。")
            save()
            return 1

        # --- 6. 独立验收（二次确认） ---
        p("[6/6] 独立验收（对应《部署手册》第 6 节）")
        checks = [
            ("HTTP 跳转", f"curl -sS -o /dev/null -w '%{{http_code}} %{{redirect_url}}\\n' http://{domain}/"),
            ("安全响应头", f"curl -sSI https://{domain}/accounts/login/ | "
                       "grep -iE 'HTTP/|content-security-policy|strict-transport-security|"
                       "x-frame-options|x-content-type-options|server:'"),
            ("静态文件", f"curl -sSI https://{domain}/static/site.css | head -4"),
            ("服务状态", "systemctl is-active lablink nginx mysql"),
            ("部署检查", "cd /srv/lablink/src && set -a; . /etc/lablink/env; set +a; "
                       "/srv/lablink/.venv/bin/python manage.py check --deploy"),
        ]
        for name, cmd in checks:
            run(cmd, label=f"验收：{name}")
        p("=" * 76)
        p(f"完成：域名 https://{domain} ；管理员 {args.admin_user}")
        p("完整实测日志已保存到 remote_deploy_acceptance.txt（口令已脱敏）")
        p("=" * 76)
        save()
        return 0
    except Exception as exc:
        p(f"[异常] {type(exc).__name__}: {redact(exc)}")
        p("排查：公网 IP 是否正确、22 端口是否放行、密码是否正确、服务器是否运行中。")
        save()
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
