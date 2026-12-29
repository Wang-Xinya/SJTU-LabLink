from django import forms

from .models import FormField


class FormFieldForm(forms.ModelForm):
    options_text = forms.CharField(
        label="单选题选项",
        required=False,
        max_length=2020,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "每行填写一个选项"}),
        help_text="仅单选题需要填写，每行一个选项，至少 2 个、最多 20 个。",
    )

    class Meta:
        model = FormField
        fields = ("label", "field_type", "required")
        labels = {
            "label": "字段名称",
            "field_type": "字段类型",
            "required": "是否必填",
        }
        help_texts = {
            "label": "例如：请介绍你的研究经历。",
            "field_type": "注：每份表单最多设置一个 PDF 附件，例如简历。限 2 MiB、1 至 10 页。",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["options_text"].initial = "\n".join(self.instance.options or [])

    def clean_field_type(self):
        kind = self.cleaned_data["field_type"]
        if kind == FormField.FieldType.PDF and self.instance.opportunity_id:
            if self.instance.opportunity.form_fields.filter(field_type=kind).exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("每份表单最多设置一个 PDF 附件。")
        elif self.instance.field_type == FormField.FieldType.PDF and self.instance.answers.filter(
            application__status="draft", pdf__isnull=False,
        ).exists():
            raise forms.ValidationError("已有学生在草稿中保存附件，不能更改该字段类型。")
        return kind

    def clean(self):
        cleaned = super().clean()
        field_type = cleaned.get("field_type")
        raw_options = cleaned.get("options_text", "")
        options = [line.strip() for line in raw_options.splitlines() if line.strip()]
        if field_type == FormField.FieldType.SINGLE_CHOICE:
            if not 2 <= len(options) <= 20:
                self.add_error("options_text", "单选题必须填写 2 至 20 个选项。")
            elif any(len(option) > 100 for option in options):
                self.add_error("options_text", "每个选项不能超过 100 个字符。")
            elif len({option.casefold() for option in options}) != len(options):
                self.add_error("options_text", "选项不能重复。")
        elif options:
            self.add_error("options_text", "只有单选题需要填写选项。")
        cleaned["options"] = options if field_type == FormField.FieldType.SINGLE_CHOICE else []
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.options = self.cleaned_data.get("options", [])
        if commit:
            instance.save()
            self.save_m2m()
        return instance
