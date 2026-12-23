from django import forms
from django.utils import timezone

from applications.services import occupied

from .models import Opportunity


class OpportunityForm(forms.ModelForm):
    slots = forms.IntegerField(label="招生名额", min_value=1, max_value=1000)
    deadline = forms.DateTimeField(
        label="报名截止时间（北京时间）",
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
    )

    class Meta:
        model = Opportunity
        fields = ("title", "direction", "slots", "requirements", "deadline")

    def clean_slots(self):
        slots = self.cleaned_data["slots"]
        if self.instance.pk:
            used = occupied(self.instance)
            if slots < used:
                raise forms.ValidationError(f"已有 {used} 席拟接收或已确认，招生名额不能低于该数。")
        return slots

    def clean_deadline(self):
        deadline = self.cleaned_data["deadline"]
        if self.instance.status == Opportunity.Status.PUBLISHED and deadline <= timezone.now():
            original = Opportunity.objects.filter(pk=self.instance.pk).values_list("deadline", flat=True).first()
            if original is None or deadline != original:
                raise forms.ValidationError("已发布公告的新截止时间必须在未来。")
        return deadline


class SearchForm(forms.Form):
    q = forms.CharField(label="关键词", max_length=100, required=False, widget=forms.TextInput(attrs={"placeholder": "导师姓名、标题或实验室"}))
    direction = forms.CharField(label="研究方向", max_length=100, required=False, widget=forms.TextInput(attrs={"placeholder": "例如 人工智能"}))
    state = forms.ChoiceField(label="招生状态", required=False, choices=[
        ("", "全部状态"), ("open", "招生中"), ("ended", "未开放"),
    ])


class TakedownForm(forms.Form):
    reason = forms.CharField(label="下架原因", max_length=300, widget=forms.Textarea(attrs={"rows": 3}))
