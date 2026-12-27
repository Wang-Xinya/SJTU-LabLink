#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SJTU LabLink · E 模块现场安全用例演示脚本（真实 HTTP 请求）

一键演示：
  1. 生产安全配置：HTTP -> HTTPS 301、CSP / HSTS / X-Frame-Options / nosniff、
     中性 Server 头、HttpOnly + Secure + SameSite Cookie
  2. CSRF 拦截：不带 CSRF token 的 POST 返回 403，带 token 返回 200
  3. 登录限速 429：连续 21 次错误登录，前 20 次 200，第 21 次 429 + Retry-After
  4. 越权访问被拒：角色越权 403、对象级越权 404、未登录 302 跳转登录

运行方式（项目根目录）：
  python docs/security/demo_security_cases.py

原理：在本机以 wsgiref 起一个真实 WSGI HTTP 服务（端口随机），用 http.client
发送真实 HTTP 请求，走完整的 Django 中间件 / CSRF / 缓存限速 / 权限校验链路。
用 X-Forwarded-Proto: https 模拟反向代理已终止 TLS 的回源请求（与部署手册一致）。
"""

import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
LOCAL_MYSQL = ROOT / ".mysql-local"
CLIENT = LOCAL_MYSQL / "client.json"


def ensure_app_python():
    """自愈：若当前解释器缺 MySQLdb 或 Django 版本不符，改用生产栈所用解释器重跑。

    本机常并存多个 Python（如 Anaconda 的 Django 4.2 与项目所需的 Django 5.2），
    直接从 PowerShell 敲 `python docs/security/demo_security_cases.py` 时可能命中
    错误环境而在 django.setup() 阶段报 ModuleNotFoundError: No module named 'MySQLdb'。
    这里读取 .prod-stack/wsgi_python 标记，自动切换到与生产栈一致的运行环境。
    """
    import importlib.util
    try:
        import django
        ver = tuple(int(x) for x in django.get_version().split(".")[:2])
        ok = importlib.util.find_spec("MySQLdb") is not None and ver >= (5, 2)
    except Exception:
        ok = False
    if ok:
        return
    marker = ROOT.parent / ".prod-stack" / "wsgi_python"
    cand = marker.read_text(encoding="utf-8").strip() if marker.is_file() else ""
    if cand and Path(cand).is_file() and Path(cand).resolve() != Path(sys.executable).resolve():
        os.execv(cand, [cand, str(Path(__file__).resolve())] + sys.argv[1:])
    raise SystemExit(
        "当前 Python 缺少 mysqlclient(MySQLdb) 或 Django 版本低于 5.2，无法运行演示。\n"
        "请改用项目所用解释器，例如：\n"
        "  C:/Users/ivy/.workbuddy/binaries/python/versions/3.13.12/python.exe "
        "docs/security/demo_security_cases.py\n"
        "或先启动生产栈（prod_stack_ctl.sh start）生成 .prod-stack/wsgi_python 标记。"
    )


ensure_app_python()

# ---------------------------------------------------------------------------
# 0. 环境准备：生产安全配置 + 本地 MySQL 凭据
# ---------------------------------------------------------------------------
os.environ["LABLINK_DEBUG"] = "0"  # 以生产安全配置运行，真实展示安全头与 Cookie
os.environ["LABLINK_SECRET_KEY"] = secrets.token_urlsafe(48)  # 演示用一次性密钥
os.environ["LABLINK_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
os.environ["LABLINK_TRUST_PROXY_SSL_HEADER"] = "1"  # Nginx 覆盖 X-Forwarded-Proto 场景

if CLIENT.is_file():
    cfg = json.loads(CLIENT.read_text(encoding="utf-8"))
    os.environ["LABLINK_MYSQL_HOST"] = cfg["HOST"]
    os.environ["LABLINK_MYSQL_PORT"] = str(cfg["PORT"])
    os.environ["LABLINK_MYSQL_DATABASE"] = cfg["NAME"]
    os.environ["LABLINK_MYSQL_USER"] = cfg["USER"]
    os.environ["LABLINK_MYSQL_PASSWORD"] = cfg["PASSWORD"]
elif not os.environ.get("LABLINK_MYSQL_PASSWORD"):
    raise SystemExit("未找到 .mysql-local/client.json，也未设置 LABLINK_MYSQL_PASSWORD。")


def mysql_ready(host, port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((host, int(port))) == 0


def ensure_mysql():
    host = os.environ["LABLINK_MYSQL_HOST"]
    port = os.environ["LABLINK_MYSQL_PORT"]
    if mysql_ready(host, port):
        return
    if os.name == "nt":
        candidates = list((ROOT.parent / ".scan-tools" / "mysql").glob("*/bin/mysqld.exe"))
        pf = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "MySQL"
        candidates += list(pf.glob("MySQL Server */bin/mysqld.exe"))
        if candidates:
            print(f"[*] 本地 MySQL 未运行，正在启动 {candidates[0].name} ...")
            subprocess.run([sys.executable, str(ROOT / "tools" / "local_mysql.py"),
                            "--mysqld", str(candidates[0])], check=True)
            return
    raise SystemExit(f"MySQL {host}:{port} 未运行，请先启动数据库。")


ensure_mysql()
sys.path.insert(0, str(SRC))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django  # noqa: E402

django.setup()

from django.core.cache import cache  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402
from django.utils import timezone  # noqa: E402
from django.db import connection  # noqa: E402
from wsgiref.simple_server import make_server, WSGIRequestHandler  # noqa: E402

from accounts.models import AuditEvent, User  # noqa: E402
from applications.models import Application  # noqa: E402
from labs.models import AdvisorProfile, Lab  # noqa: E402
from opportunities.models import Opportunity  # noqa: E402

# ---------------------------------------------------------------------------
# 1. 幂等准备演示数据（学生 A / 学生 B / 导师 / 管理员 + 一条属于 B 的申请）
# ---------------------------------------------------------------------------
DEMO_PWD = "DemoPassw0rd!2026"


def prepare_fixtures():
    def user(username, role, superuser=False):
        u, created = User.objects.get_or_create(username=username, defaults={"role": role})
        if created or not u.check_password(DEMO_PWD):
            u.set_password(DEMO_PWD)
            u.role = role
            u.is_superuser = superuser
            u.is_staff = superuser
            u.is_active = True
            u.save()
        return u

    student_a = user("demo_student_a", User.Role.STUDENT)
    student_b = user("demo_student_b", User.Role.STUDENT)
    advisor = user("demo_advisor", User.Role.ADVISOR)
    admin = user("demo_admin", User.Role.ADMIN, superuser=True)

    lab, _ = Lab.objects.get_or_create(
        name="演示实验室",
        defaults={"department": "演示院系", "direction": "安全测试", "description": "现场演示专用实验室"},
    )
    AdvisorProfile.objects.get_or_create(
        owner=advisor,
        defaults={"name": "演示导师", "department": "演示院系",
                  "direction": "安全测试", "bio": "现场演示专用导师"},
    )
    advisor.lab = lab
    advisor.save(update_fields=["lab"])

    opp, _ = Opportunity.objects.get_or_create(
        title="演示招生公告",
        defaults={
            "owner": advisor, "lab": lab, "direction": "安全测试",
            "slots": 2, "requirements": "现场演示专用公告",
            "deadline": timezone.now() + timezone.timedelta(days=30),
            "status": Opportunity.Status.PUBLISHED,
            "published_at": timezone.now(),
        },
    )
    app_b, _ = Application.objects.get_or_create(
        student=student_b, opportunity=opp, defaults={"status": Application.Status.SUBMITTED},
    )
    return student_a, student_b, advisor, admin, app_b


try:
    student_a, student_b, advisor, admin, app_b = prepare_fixtures()
except Exception as exc:
    raise SystemExit(f"演示数据准备失败（是否已执行 migrate？）：{exc}")

# ---------------------------------------------------------------------------
# 2. 启动本地真实 WSGI HTTP 服务
# ---------------------------------------------------------------------------
class QuietHandler(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        pass


httpd = make_server("127.0.0.1", 0, get_wsgi_application(), handler_class=QuietHandler)
PORT = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
PROXY = {"X-Forwarded-Proto": "https"}  # 模拟 Nginx TLS 终止后回源

BOLD = "\033[1m"
GREEN = "\033[32m"
RED = "\033[31m"
CYAN = "\033[36m"
DIM = "\033[2m"
RESET = "\033[0m"
if not sys.stdout.isatty():
    BOLD = GREEN = RED = CYAN = DIM = RESET = ""

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    mark = f"{GREEN}[PASS]{RESET}" if ok else f"{RED}[FAIL]{RESET}"
    print(f"  {mark} {name}" + (f"  {DIM}— {detail}{RESET}" if detail else ""))


class Browser:
    """最小 Cookie 容器，走真实 HTTP 请求。"""

    def __init__(self):
        self.cookies = {}

    def request(self, method, path, data=None, headers=None, csrf=True, proxy=True):
        h = dict(headers or {})
        if proxy:
            h.setdefault("X-Forwarded-Proto", "https")
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if method == "POST" and csrf and "csrftoken" in self.cookies:
            h.setdefault("X-CSRFToken", self.cookies["csrftoken"])
        body = urlencode(data).encode() if data is not None else None
        if body is not None:
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
        if method == "POST":
            # 生产 HTTPS 配置下 Django CsrfViewMiddleware 会校验 Origin/Referer，
            # 真实浏览器会自动携带，这里如实模拟。
            scheme = "https" if proxy else "http"
            h.setdefault("Origin", f"{scheme}://127.0.0.1:{PORT}")
            h.setdefault("Referer", f"{scheme}://127.0.0.1:{PORT}/accounts/login/")
        conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=15)
        conn.request(method, path, body=body, headers=h)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8", "replace")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        for raw in resp.getheaders():
            if raw[0].lower() == "set-cookie":
                pair = raw[1].split(";", 1)[0]
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    self.cookies[k.strip()] = v.strip()
        status = resp.status
        conn.close()
        return status, hdrs, text

    def get_csrf(self):
        self.request("GET", "/accounts/login/")
        return self.cookies.get("csrftoken")

    def login(self, username, password):
        token = self.get_csrf()
        return self.request("POST", "/accounts/login/", {
            "csrfmiddlewaretoken": token, "username": username, "password": password,
        })


def section(title):
    print(f"\n{BOLD}{CYAN}==> {title}{RESET}")


print(f"{BOLD}SJTU LabLink · E 模块安全用例现场演示{RESET}")
print(f"本地真实 HTTP 服务：http://127.0.0.1:{PORT}  |  生产安全配置 (DEBUG=0)  |  "
      f"数据库 {os.environ['LABLINK_MYSQL_HOST']}:{os.environ['LABLINK_MYSQL_PORT']}")

# ---------------------------------------------------------------------------
# 演示 1：生产安全响应头与 Cookie
# ---------------------------------------------------------------------------
section("演示 1/4  生产安全配置：安全响应头 & 安全 Cookie（ST-13 / SEC-07）")
b = Browser()
status, hdrs, _ = b.request("GET", "/accounts/login/")
csp = hdrs.get("content-security-policy", "")
hsts = hdrs.get("strict-transport-security", "")
xfo = hdrs.get("x-frame-options", "")
nosniff = hdrs.get("x-content-type-options", "")
server = hdrs.get("server", "")
set_cookies = "; ".join(v for k, v in hdrs.items() if k == "set-cookie")
print(f"  GET /accounts/login/ -> {status}")
print(f"  Content-Security-Policy     : {csp}")
print(f"  Strict-Transport-Security   : {hsts}")
print(f"  X-Frame-Options             : {xfo}   X-Content-Type-Options: {nosniff}")
print(f"  Server                      : {server}  （不再暴露框架/Python 版本）")
print(f"  Set-Cookie                  : {set_cookies}")
check("CSP 严格同源策略存在", "default-src 'self'" in csp, "阻断外部脚本/内联注入")
check("HSTS 强制 HTTPS 存在", "max-age=31536000" in hsts, "1 年有效期")
check("X-Frame-Options=DENY", xfo == "DENY", "防点击劫持")
check("X-Content-Type-Options=nosniff", nosniff == "nosniff", "防 MIME 嗅探")
check("Server 头中性化", server == "LabLink", "无版本泄露")
check("Cookie 带 HttpOnly + Secure + SameSite",
      "HttpOnly" in set_cookies and "Secure" in set_cookies and "SameSite=Lax" in set_cookies,
      "防 JS 读取 / 仅 HTTPS 传输 / 防跨站携带")

b2 = Browser()
status, hdrs, _ = b2.request("GET", "/accounts/login/", proxy=False)
check("HTTP 请求强制 301 跳转 HTTPS", status == 301 and hdrs.get("location", "").startswith("https://"),
      f"status={status} Location={hdrs.get('location', '')}")

# ---------------------------------------------------------------------------
# 演示 2：CSRF 拦截
# ---------------------------------------------------------------------------
section("演示 2/4  CSRF 拦截（ST-06 / SEC-03）")
b = Browser()
b.get_csrf()
status_nocsrf, _, _ = b.request(
    "POST", "/accounts/login/",
    {"username": "demo_student_a", "password": DEMO_PWD},
    csrf=False,  # 仅关闭 CSRF 头，其余与真实浏览器一致
)
print(f"  POST /accounts/login/ （不带 X-CSRFToken） -> {status_nocsrf}")
check("无 CSRF token 的写操作被拒", status_nocsrf == 403, "403 CSRF verification failed")

status_csrf, hdrs, _ = b.login("demo_student_a", DEMO_PWD)
print(f"  POST /accounts/login/ （带正确 X-CSRFToken） -> {status_csrf}")
check("带合法 CSRF token 可正常登录",
      status_csrf == 302 and "/accounts/login/" not in hdrs.get("location", ""), "302 跳转首页")

# ---------------------------------------------------------------------------
# 演示 3：登录限速 429（20 次阈值）
# ---------------------------------------------------------------------------
section("演示 3/4  登录限速 429（ST-15 / SEC-08）")
cache.delete("lablink:login:127.0.0.1")
before_limited = AuditEvent.objects.filter(action="login_limited").count()
failed_pk_before = (AuditEvent.objects.filter(action="login_failed")
                    .order_by("-pk").values_list("pk", flat=True).first() or 0)
b = Browser()
b.get_csrf()
codes = []
for i in range(1, 22):
    status, hdrs, text = b.request(
        "POST", "/accounts/login/",
        {"csrfmiddlewaretoken": b.cookies.get("csrftoken", ""),
         "username": "demo_student_a", "password": "wrong-password-for-demo"},
    )
    codes.append(status)
    if i in (1, 20, 21):
        print(f"  第 {i:>2} 次错误登录 -> {status}" +
              (f"  Retry-After={hdrs.get('retry-after')}s" if "retry-after" in hdrs else ""))
print(f"  状态码统计：{ {c: codes.count(c) for c in sorted(set(codes))} }")
check("前 20 次放行（200）", codes[:20].count(200) == 20, "应用层按来源 IP 计数，窗口 300 秒")
check("第 21 次触发 429", codes[20] == 429, "Too Many Requests")
check("返回 Retry-After: 300", hdrs.get("retry-after") == "300", "告诉客户端重试等待时间")
check("页面提示登录尝试过多", "登录尝试过多" in text, "友好提示，不泄露账号是否存在")
after_limited = AuditEvent.objects.filter(action="login_limited").count()
check("写入 login_limited 审计事件", after_limited == before_limited + 1, "可追溯的限速日志")
# 清理本次错误登录审计，仅保留限速事件作为证据（保持演示库整洁）
AuditEvent.objects.filter(action="login_failed", pk__gt=failed_pk_before).delete()

# ---------------------------------------------------------------------------
# 演示 4：越权访问被拒
# ---------------------------------------------------------------------------
section("演示 4/4  越权访问被拒（ST-04 / SEC-02）")
# 上一节把来源 IP 的登录计数打满（窗口 300s），此处重置以便正常登录
cache.delete("lablink:login:127.0.0.1")
stu = Browser()
s_login, _, _ = stu.login("demo_student_a", DEMO_PWD)
check("学生 A 登录成功（后续越权测试前提）", s_login == 302, f"status={s_login}")
s1, _, _ = stu.request("GET", "/accounts/manage/")
s2, _, _ = stu.request("GET", "/accounts/audit/")
s3, _, _ = stu.request("GET", "/applications/review/")
print(f"  学生访问平台管理员页 /accounts/manage/      -> {s1}")
print(f"  学生访问审计页       /accounts/audit/       -> {s2}")
print(f"  学生访问导师审核页   /applications/review/  -> {s3}")
check("角色越权访问全部 403", s1 == s2 == s3 == 403, "platform_admin_required / advisor_required")

s4, _, _ = stu.request("GET", f"/applications/{app_b.pk}/")
print(f"  学生 A 访问学生 B 的申请 /applications/{app_b.pk}/ -> {s4}")
check("对象级越权被拒（404）", s4 == 404, "visible_to() 按所属关系过滤，不泄露是否存在")

cache.delete("lablink:login:127.0.0.1")
stu_b = Browser()
stu_b.login("demo_student_b", DEMO_PWD)
s5, _, _ = stu_b.request("GET", f"/applications/{app_b.pk}/")
check("本人访问自己的申请正常（200）", s5 == 200, "对照，证明并非路由失效")

anon = Browser()
s6, hdrs, _ = anon.request("GET", "/applications/")
print(f"  未登录访问 /applications/ -> {s6}  Location={hdrs.get('location', '')}")
check("未登录访问受保护页 302 跳登录", s6 == 302 and "/accounts/login/" in hdrs.get("location", ""),
      "@login_required 拦截")

# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------
passed = sum(1 for _, ok in RESULTS if ok)
total = len(RESULTS)
print(f"\n{BOLD}汇总：{passed}/{total} 项现场演示通过{RESET}")
if passed != total:
    print(f"{RED}存在失败项，请检查上方 [FAIL] 细节。{RESET}")
    sys.exit(1)
print(f"{GREEN}结论：429 限速 / CSRF 拦截 / 越权拒绝 / 安全响应头均已在真实 HTTP 层验证通过。{RESET}")
httpd.shutdown()
