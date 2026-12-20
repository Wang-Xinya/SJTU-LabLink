from django.db import migrations


def clean_registration_data(apps, schema_editor):
    registration = apps.get_model("accounts", "AdvisorRegistration")
    records = registration.objects.using(schema_editor.connection.alias)
    old = records.filter(new_lab_data__has_key="is_recruiting")
    for row in old.only("pk", "new_lab_data").order_by("pk").iterator():
        row.new_lab_data.pop("is_recruiting", None)
        row.save(using=schema_editor.connection.alias, update_fields=["new_lab_data"])


class Migration(migrations.Migration):
    dependencies = [("labs", "0002_remove_lab_owner")]
    operations = [
        migrations.RunPython(clean_registration_data, migrations.RunPython.noop),
        migrations.RemoveField(model_name="lab", name="is_recruiting"),
    ]
