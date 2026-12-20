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
