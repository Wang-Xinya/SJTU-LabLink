from django import forms

from opportunities.models import FormField

from .models import Application


class DynamicApplicationForm(forms.Form):
    """Build a server-validated Django form from the opportunity's saved fields."""

    def __init__(self, form_fields, *args, draft=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.form_fields = list(form_fields)
        for form_field in self.form_fields:
            field_name = f"field_{form_field.pk}"
            common = {
                "label": form_field.label,
                "required": form_field.required and not draft,
                "help_text": "必填" if form_field.required else "选填",
            }
            if form_field.field_type == FormField.FieldType.TEXT:
                self.fields[field_name] = forms.CharField(
                    max_length=500,
                    widget=forms.TextInput(attrs={"maxlength": 500, "autocomplete": "off"}),
                    **common,
                )
            elif form_field.field_type == FormField.FieldType.TEXTAREA:
                self.fields[field_name] = forms.CharField(
                    max_length=6000,
                    widget=forms.Textarea(attrs={"rows": 5, "maxlength": 6000}),
                    **common,
                )
            elif form_field.field_type == FormField.FieldType.SINGLE_CHOICE:
                choices = [("", "请选择")] + [(option, option) for option in form_field.options]
                self.fields[field_name] = forms.ChoiceField(choices=choices, **common)


class StatusFilter(forms.Form):
    status = forms.ChoiceField(label="状态", choices=[("", "全部状态"), *Application.Status.choices], required=False)
    opportunity = forms.IntegerField(label="公告编号", min_value=1, max_value=2**63 - 1, required=False)


class InboxFilter(StatusFilter):
    q = forms.CharField(label="公告标题", max_length=100, required=False)

    def __init__(self, *args, advisor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["opportunity"].widget = forms.HiddenInput()
        if advisor:
            self.fields["q"].label = "公告标题或学生用户名"
            self.fields["status"].choices = [
                pair for pair in self.fields["status"].choices if pair[0] != Application.Status.DRAFT
            ]


class AuditFilter(StatusFilter):
    application = forms.IntegerField(label="申请编号", min_value=1, max_value=2**63 - 1, required=False)
    actor = forms.CharField(label="操作人", max_length=150, required=False)
