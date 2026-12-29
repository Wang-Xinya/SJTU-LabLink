from django import forms

from .artwork import AVATARS, COVER_LABELS
from .models import AdvisorProfile, Lab


class AdvisorForm(forms.ModelForm):
    class Meta:
        model = AdvisorProfile
        fields = ("name", "title", "department", "direction", "bio", "public_email")


class LabForm(forms.ModelForm):
    class Meta:
        model = Lab
        fields = ("name", "department", "direction", "description", "public_email")


class AvatarForm(forms.Form):
    avatar_id = forms.ChoiceField(
        widget=forms.RadioSelect,
        choices=[("auto", "使用默认头像"), *((str(n), f"头像 {n}") for n in AVATARS)],
    )

    def clean_avatar_id(self):
        value = self.cleaned_data["avatar_id"]
        return None if value == "auto" else int(value)


class LabEditForm(LabForm):
    # Registration continues to use LabForm. Only members can set a shared cover.
    cover_key = forms.ChoiceField(
        required=False, widget=forms.RadioSelect,
        choices=[("auto", "自动匹配"), *COVER_LABELS.items()],
        error_messages={"invalid_choice": "请从实验室封面库中选择图片。"},
    )

    class Meta(LabForm.Meta):
        fields = ("cover_key", *LabForm.Meta.fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        key = self.instance.cover_key
        self.initial["cover_key"] = key if key in COVER_LABELS else "auto"

    def clean_cover_key(self):
        value = self.cleaned_data["cover_key"]
        # A text-only edit must not undo another member's more recent choice.
        if not value or value == self.data.get("original_cover"):
            return self.instance.cover_key
        return "" if value == "auto" else value
