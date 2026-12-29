from django.conf import settings
from django.db import models
from django.utils import timezone

from labs.models import public_owners


class OpportunityQuerySet(models.QuerySet):
    def public(self):
        return self.filter(
            **public_owners(),
            status__in=["published", "closed"],
            published_at__isnull=False,
            owner__lab_id=models.F("lab_id"),
            owner__advisor_profile__isnull=False,
        )

    def with_byline(self):
        return self.select_related("lab", "owner__advisor_profile")

    def open(self):
        return self.filter(Opportunity.open_condition())


class Opportunity(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PUBLISHED = "published", "已发布"
        CLOSED = "closed", "已关闭"
        ARCHIVED = "archived", "已下架"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opportunities")
    lab = models.ForeignKey("labs.Lab", on_delete=models.PROTECT, related_name="opportunities")
    title = models.CharField("公告标题", max_length=120)
    direction = models.CharField("研究方向", max_length=120)
    slots = models.PositiveSmallIntegerField("招生名额")
    requirements = models.TextField("公告说明与招募要求", max_length=6000)
    deadline = models.DateTimeField("报名截止时间")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    objects = OpportunityQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-pk"]
        indexes = [models.Index(fields=["status", "deadline"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(slots__gte=1, slots__lte=1000), name="opportunity_slot_range"),
            models.CheckConstraint(
                condition=models.Q(status__in=["draft", "archived"]) |
                          models.Q(status__in=["published", "closed"], published_at__isnull=False),
                name="opportunity_valid_state",
            ),
        ]

    @property
    def is_open(self):
        return self.status == self.Status.PUBLISHED and self.deadline > timezone.now()

    @classmethod
    def open_condition(cls):
        return models.Q(status=cls.Status.PUBLISHED, deadline__gt=timezone.now())


class FormField(models.Model):
    """A restricted, advisor-configurable question attached to one opportunity."""

    class FieldType(models.TextChoices):
        TEXT = "text", "单行文本"
        TEXTAREA = "textarea", "多行文本"
        SINGLE_CHOICE = "single_choice", "单选题"
        PDF = "pdf", "PDF 附件"

    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name="form_fields")
    label = models.CharField("字段名称", max_length=120)
    field_type = models.CharField("字段类型", max_length=20, choices=FieldType.choices)
    required = models.BooleanField("必填", default=True)
    options = models.JSONField("选项", default=list, blank=True)
    position = models.PositiveSmallIntegerField("显示顺序", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["opportunity", "position"], name="unique_form_field_position"),
            models.CheckConstraint(condition=models.Q(position__gte=0), name="form_field_pos_nonneg"),
            models.CheckConstraint(
                condition=models.Q(field_type__in=["text", "textarea", "single_choice", "pdf"]),
                name="form_field_valid_type",
            ),
        ]

    def __str__(self):
        return f"{self.opportunity.title} · {self.label}"
