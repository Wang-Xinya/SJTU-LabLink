from django import forms

from opportunities.models import FormField


class DynamicApplicationForm(forms.Form):
    """Build a server-validated Django form from the opportunity's saved fields."""

    def __init__(self, form_fields, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.form_fields = list(form_fields)
        for form_field in self.form_fields:
            field_name = f"field_{form_field.pk}"
            common = {
                "label": form_field.label,
                "required": form_field.required,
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
