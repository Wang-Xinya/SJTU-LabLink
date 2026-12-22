from django.conf import settings
from django.db import models


ACTIVE_APPLICATION_STATUSES = ("draft", "submitted", "under_review", "accepted", "confirmed")
VALID_APPLICATION_STATUSES = (
    "draft", "submitted", "under_review", "accepted", "rejected", "withdrawn", "confirmed", "cancelled",
)


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        SUBMITTED = "submitted", "已提交"
        UNDER_REVIEW = "under_review", "审核中"
        ACCEPTED = "accepted", "拟接收"
        REJECTED = "rejected", "未通过"
        WITHDRAWN = "withdrawn", "已撤回"
        CONFIRMED = "confirmed", "已确认"
        CANCELLED = "cancelled", "已取消"

    # These statuses occupy the student's one active application slot for an opportunity.
    ACTIVE_STATUSES = ("draft", "submitted", "under_review", "accepted", "confirmed")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="applications",
        verbose_name="申请学生",
    )
    opportunity = models.ForeignKey(
        "opportunities.Opportunity", on_delete=models.PROTECT, related_name="applications",
        verbose_name="招生公告",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-submitted_at", "-pk"]
        indexes = [
            models.Index(fields=["opportunity", "status"], name="application_opp_status_idx"),
            models.Index(fields=["student", "-submitted_at"], name="application_student_date_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "opportunity"],
                condition=models.Q(status__in=ACTIVE_APPLICATION_STATUSES),
                name="uniq_active_student_opp",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=VALID_APPLICATION_STATUSES),
                name="application_valid_status",
            ),
        ]

    def __str__(self):
        return f"{self.student} · {self.opportunity} · {self.get_status_display()}"


class ApplicationAnswer(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="answers")
    # PROTECT preserves the field definition while submitted answers refer to it.
    form_field = models.ForeignKey(
        "opportunities.FormField", on_delete=models.PROTECT, related_name="answers",
    )
    # Snapshots keep the submitted form readable if an advisor later edits a field.
    field_label_snapshot = models.CharField(max_length=120)
    field_type_snapshot = models.CharField(max_length=20)
    field_order_snapshot = models.PositiveSmallIntegerField(default=0)
    answer_text = models.TextField(max_length=6000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["field_order_snapshot", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["application", "form_field"], name="unique_application_form_answer"),
        ]

    def __str__(self):
        return self.field_label_snapshot


class ApplicationEvent(models.Model):
    """Append-only status history shared with the later review/state-machine task."""

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="application_events",
    )
    from_status = models.CharField(max_length=16, blank=True)
    to_status = models.CharField(max_length=16)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        indexes = [models.Index(fields=["application", "created_at"], name="application_event_time_idx")]
