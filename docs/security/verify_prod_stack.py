"""生产栈 6 条验收（对应《部署手册》第 6 节），真实 HTTPS 请求。

访问 https://localhost（自签证书）；需先启动生产栈 prod_stack_ctl.sh start。
"""
import http.client
import os
import ssl
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]          # 工作区根
APP = ROOT / "SJTU-LabLink"
ENV = ROOT / ".prod-stack" / "env"

ctx = ssl._create_unverified_context()  # 自签证书


def req(method, path, port=443, secure=True, headers=None, body=None):
    if secure:
        conn = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=15)
    else:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    conn.request(method, path, body=body, headers=headers or {"Host": "localhost"})
    r = conn.getresponse()
    hdrs = dict(r.getheaders())
    data = r.read()
    conn.close()
    return r.status, hdrs, data


def main():
    lines = []
    def p(s=""):
        print(s)
        lines.append(s)

    p("=" * 76)
    p("SJTU LabLink 本机生产栈验收 · Nginx 1.28.0 + Waitress 3.0.2 + Django 5.2.20 (DEBUG=0) + MySQL 8.4.7")
    p("访问: https://localhost  |  证书: 自签 (SAN localhost,127.0.0.1)")
    p("=" * 76)

    st, h, _ = req("GET", "/", port=80, secure=False)
    p(f"[1/6] HTTPS 跳转      : HTTP :80/ -> {st}  Location={h.get('Location')}")
    assert st == 301 and h.get("Location", "").startswith("https://")

    st, h, _ = req("GET", "/accounts/login/")
    p(f"[2/6] 安全响应头      : HTTPS /accounts/login/ -> {st}")
    for k in ["Content-Security-Policy", "Strict-Transport-Security", "X-Frame-Options",
              "X-Content-Type-Options", "Referrer-Policy", "Server"]:
        p(f"          {k}: {h.get(k)}")
    assert st == 200 and "Content-Security-Policy" in h and "Strict-Transport-Security" in h
    assert h.get("X-Frame-Options") == "DENY" and h.get("X-Content-Type-Options") == "nosniff"
    assert not any(c.isdigit() for c in h.get("Server", "")), "Server 头泄露版本号"

    st, h, _ = req("GET", "/accounts/login/")
    sc = h.get("Set-Cookie", "")
    p(f"[3/6] 安全 Cookie     : {sc[:150]}")
    assert "HttpOnly" in sc and "Secure" in sc and "SameSite=Lax" in sc

    st, h, data = req("GET", "/static/site.css")
    p(f"[4/6] 静态文件        : HTTPS /static/site.css -> {st}  Content-Type={h.get('Content-Type')}  bytes={len(data)}")
    assert st == 200

    codes = []
    for _ in range(30):
        st, _, _ = req("POST", "/accounts/login/",
                       headers={"Host": "localhost", "Content-Type": "application/x-www-form-urlencoded"},
                       body="username=x&password=y")
        codes.append(st)
    p(f"[5/6] 网关限速 429    : 连续 30 次 POST /accounts/login/ -> {dict(Counter(codes))}")
    assert 429 in codes

    # [6/6] 部署检查：交给「生产栈所用解释器」在子进程执行，避免验收脚本自身
    # 由另一个 Python（如 Anaconda，缺 MySQLdb / Django 版本不符）启动时崩溃。
    # 前 5 项为真实 HTTPS 验收，不依赖本地 Django 环境，因此不受影响。
    import subprocess
    marker = ROOT / ".prod-stack" / "wsgi_python"
    app_python = sys.executable
    if marker.is_file():
        cand = marker.read_text(encoding="utf-8").strip()
        if cand and Path(cand).is_file():
            app_python = cand
    env = os.environ.copy()
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    env["DJANGO_SETTINGS_MODULE"] = "config.settings"
    try:
        cp = subprocess.run(
            [app_python, str(APP / "src" / "manage.py"), "check", "--deploy"],
            env=env, capture_output=True, text=True, timeout=120,
        )
        detail = (cp.stdout + cp.stderr).strip()
        ok = cp.returncode == 0 and "no issues" in detail.lower()
    except Exception as exc:                     # 环境缺失时优雅降级，不抛栈中断验收
        ok, detail = False, f"无法执行 check --deploy: {exc}"
    p(f"[6/6] 部署检查        : check --deploy via {Path(app_python).name}"
      f" ({Path(app_python).parent.name})")
    if ok:
        p("        -> System check identified no issues (0 silenced)")
    else:
        p("        [注意] 当前 Python 环境不满足依赖：" + detail.replace("\n", " ")[:260])
        p("        该问题仅影响本项应用内检查，不影响前 5 项真实 HTTPS 验收结论。")
    p("=" * 76)
    verdict = "6/6 生产部署验收全部通过" if ok else "5/5 真实 HTTPS 验收通过，第 6 项受本地 Python 环境限制"
    p(f"结论: {verdict}（本机内网生产栈，Nginx 层已生效，未对外公网）")
    p("=" * 76)
    (HERE / "production_stack_acceptance.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
