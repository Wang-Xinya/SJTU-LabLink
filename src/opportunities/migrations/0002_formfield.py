from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("opportunities", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="FormField",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(max_length=120, verbose_name="字段名称")),
                ("field_type", models.CharField(
                    choices=[("text", "单行文本"), ("textarea", "多行文本"), ("single_choice", "单选题")],
                    max_length=20, verbose_name="字段类型",
                )),
                ("required", models.BooleanField(default=True, verbose_name="必填")),
                ("options", models.JSONField(blank=True, default=list, verbose_name="选项")),
                ("position", models.PositiveSmallIntegerField(default=0, verbose_name="显示顺序")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("opportunity", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="form_fields", to="opportunities.opportunity",
                )),
            ],
            options={"ordering": ["position", "pk"]},
        ),
        migrations.AddIndex(
            model_name="formfield",
            index=models.Index(fields=["opportunity", "position"], name="formfield_order_idx"),
        ),
        migrations.AddConstraint(
            model_name="formfield",
            constraint=models.CheckConstraint(
                condition=models.Q(("position__gte", 0)), name="form_field_pos_nonneg",
            ),
        ),
        migrations.AddConstraint(
            model_name="formfield",
            constraint=models.CheckConstraint(
                condition=models.Q(("field_type__in", ["text", "textarea", "single_choice"])),
                name="form_field_valid_type",
            ),
        ),
    ]
