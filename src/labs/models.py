from django.conf import settings
from django.db import models

from accounts.models import User


def public_owners(prefix="owner"):
    return {
        f"{prefix}__is_active": True,
        f"{prefix}__role": User.Role.ADVISOR,
        f"{prefix}__is_superuser": False,
    }


class AdvisorProfile(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="advisor_profile")
    avatar_id = models.PositiveSmallIntegerField("头像编号", null=True, blank=True)
    name = models.CharField("公开姓名", max_length=80)
    title = models.CharField("职称", max_length=80, blank=True)
    department = models.CharField("院系", max_length=120)
    direction = models.CharField("研究方向", max_length=120)
    bio = models.TextField("个人简介", max_length=4000)
    public_email = models.EmailField("公开联系邮箱", blank=True)


class Lab(models.Model):
    name = models.CharField("实验室名称", max_length=120)
    cover_key = models.CharField("封面主题", max_length=32, blank=True, default="")
    department = models.CharField("院系", max_length=120)
    direction = models.CharField("研究方向", max_length=120)
    description = models.TextField("实验室简介", max_length=4000)
    public_email = models.EmailField("公开联系邮箱", blank=True)

    def __str__(self):
        return f"{self.name} · {self.department}"
