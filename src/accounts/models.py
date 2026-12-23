from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models
from django.utils.crypto import salted_hmac


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields["role"] = User.Role.ADMIN
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "学生"
        ADVISOR = "advisor", "导师"
        ADMIN = "admin", "平台管理员"

    role = models.CharField("业务角色", max_length=12, choices=Role.choices, default=Role.STUDENT)
    lab = models.ForeignKey("labs.Lab", null=True, blank=True, on_delete=models.PROTECT, related_name="members")
    session_version = models.PositiveBigIntegerField(default=0, editable=False)
    objects = UserManager()

    def _get_session_auth_hash(self, secret=None):
        # Django checks this on authenticated requests and rotates it on password change.
        return salted_hmac(
            "accounts.User.get_session_auth_hash", f"{self.password}:{self.session_version}",
            secret=secret, algorithm="sha256",
        ).hexdigest()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=["student", "advisor", "admin"]), name="user_valid_role"),
        ]

    @property
    def is_platform_admin(self):
        return self.is_active and (self.is_superuser or self.role == self.Role.ADMIN)


class AuditEvent(models.Model):
    class Action(models.TextChoices):
        LOGIN_SUCCESS = "login_success", "登录成功"
        LOGIN_FAILED = "login_failed", "登录失败"
        LOGIN_LIMITED = "login_limited", "触发登录限速"
        PASSWORD_CHANGED = "password_changed", "修改密码"
        REGISTERED = "registered", "注册"
        ACCOUNT_CHANGED = "account_changed", "更新账号"
        APPLICATION_DENIED = "application_denied", "拒绝访问申请"
        SLOT_CHANGED = "slot_changed", "调整招生名额"
        OPPORTUNITY_STATUS = "opportunity_status", "更新公告状态"
        OPPORTUNITY_TAKEDOWN = "opportunity_takedown", "下架公告"
        OPPORTUNITY_DELETED = "opportunity_deleted", "删除公告"
        ADVISOR_APPROVED = "advisor_approved", "通过导师注册审核"
        ADVISOR_REJECTED = "advisor_rejected", "拒绝导师注册申请"

    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=40, choices=Action.choices)
    target = models.CharField(max_length=64, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class AdvisorRegistration(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "未通过"

    username = models.CharField(max_length=150)
    password_hash = models.CharField(max_length=128, editable=False)
    profile_data = models.JSONField()
    lab = models.ForeignKey("labs.Lab", null=True, blank=True, on_delete=models.PROTECT)
    new_lab_data = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    pending_username = models.GeneratedField(
        expression=models.Case(models.When(status="pending", then=models.functions.Lower("username"))),
        output_field=models.CharField(max_length=150), db_persist=True, null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["pending_username"], name="unique_pending_advisor_username",
            ),
        ]
