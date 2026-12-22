import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("opportunities", "0002_formfield"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Application",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(
                    choices=[
                        ("draft", "草稿"), ("submitted", "已提交"), ("under_review", "审核中"),
                        ("accepted", "拟接收"), ("rejected", "未通过"), ("withdrawn", "已撤回"),
                        ("confirmed", "已确认"), ("cancelled", "已取消"),
                    ], default="submitted", max_length=16,
                )),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("opportunity", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="applications", to="opportunities.opportunity", verbose_name="招生公告",
                )),
                ("student", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="applications", to=settings.AUTH_USER_MODEL, verbose_name="申请学生",
                )),
            ],
            options={"ordering": ["-submitted_at", "-pk"]},
        ),
        migrations.CreateModel(
            name="ApplicationAnswer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("field_label_snapshot", models.CharField(max_length=120)),
                ("field_type_snapshot", models.CharField(max_length=20)),
                ("field_order_snapshot", models.PositiveSmallIntegerField(default=0)),
                ("answer_text", models.TextField(blank=True, max_length=6000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("application", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="answers", to="applications.application",
                )),
                ("form_field", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="answers", to="opportunities.formfield",
                )),
            ],
            options={"ordering": ["field_order_snapshot", "pk"]},
        ),
        migrations.CreateModel(
            name="ApplicationEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("from_status", models.CharField(blank=True, max_length=16)),
                ("to_status", models.CharField(max_length=16)),
                ("note", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="application_events", to=settings.AUTH_USER_MODEL,
                )),
                ("application", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="events", to="applications.application",
                )),
            ],
            options={"ordering": ["created_at", "pk"]},
        ),
        migrations.AddIndex(
            model_name="application",
            index=models.Index(fields=["opportunity", "status"], name="application_opp_status_idx"),
        ),
        migrations.AddIndex(
            model_name="application",
            index=models.Index(fields=["student", "-submitted_at"], name="application_student_date_idx"),
        ),
        migrations.AddConstraint(
            model_name="application",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status__in", ("draft", "submitted", "under_review", "accepted", "confirmed"))),
                fields=("student", "opportunity"), name="uniq_active_student_opp",
            ),
        ),
        migrations.AddConstraint(
            model_name="application",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ("draft", "submitted", "under_review", "accepted", "rejected", "withdrawn", "confirmed", "cancelled"))),
                name="application_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="applicationanswer",
            constraint=models.UniqueConstraint(fields=("application", "form_field"), name="unique_application_form_answer"),
        ),
        migrations.AddIndex(
            model_name="applicationevent",
            index=models.Index(fields=["application", "created_at"], name="application_event_time_idx"),
        ),
    ]
