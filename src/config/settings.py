import json
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("LABLINK_DEBUG") == "1"
SECRET_KEY = os.getenv("LABLINK_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Production requires LABLINK_SECRET_KEY.")
    # 仅用于 DEBUG=1 的本地开发；生产模式必须先注入 LABLINK_SECRET_KEY，否则上方直接抛异常
    SECRET_KEY = "django-insecure-local-development-only-never-deploy"  # nosec B105
ALLOWED_HOSTS = [
    host.strip() for host in os.getenv("LABLINK_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles",
    "accounts", "labs", "opportunities", "applications",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "config.middleware.UploadLimitMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.SecurityHeadersMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
local_config = BASE_DIR.parent / ".mysql-local" / "client.json"
if DEBUG and local_config.is_file() and not any(k.startswith("LABLINK_MYSQL_") for k in os.environ):
    mysql = json.loads(local_config.read_text(encoding="utf-8"))
else:
    mysql = {
        "NAME": os.getenv("LABLINK_MYSQL_DATABASE", "lablink"),
        "HOST": os.getenv("LABLINK_MYSQL_HOST", "127.0.0.1"),
        "PORT": int(os.getenv("LABLINK_MYSQL_PORT", "3306")),
        "USER": os.getenv("LABLINK_MYSQL_USER", "lablink"),
        "PASSWORD": os.getenv("LABLINK_MYSQL_PASSWORD"),
    }
if not mysql.get("PASSWORD"):
    raise ImproperlyConfigured("Set LABLINK_MYSQL_PASSWORD or start tools/local_mysql.py in debug mode.")
DATABASES = {"default": {
    **mysql,
    "ENGINE": "django.db.backends.mysql",
    "OPTIONS": {
        "charset": "utf8mb4",
        "isolation_level": "read committed",
        "init_command": (
            "SET SESSION default_storage_engine='InnoDB', "
            "sql_mode='STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY,NO_ENGINE_SUBSTITUTION'"
        ),
    },
    "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_0900_ai_ci"},
}}
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_COOKIE_HTTPONLY = CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
# 正式公网启用 preload 前须确认所有子域均支持 HTTPS；如需关闭可设 LABLINK_HSTS_PRELOAD=0。
SECURE_HSTS_PRELOAD = not DEBUG and os.getenv("LABLINK_HSTS_PRELOAD", "1") != "0"
# 仅在受信任反向代理用 proxy_set_header 覆盖（而非透传客户端）X-Forwarded-Proto 时启用，
# 否则 HTTPS 终止在反代、以 HTTP 回源会导致 SECURE_SSL_REDIRECT 无限重定向。
if os.getenv("LABLINK_TRUST_PROXY_SSL_HEADER") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 128 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 1
