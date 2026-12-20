from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from labs.models import Lab
from .models import AdvisorRegistration, User


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def clean_username(self):
        username = super().clean_username()
        if AdvisorRegistration.objects.filter(username__iexact=username, status=AdvisorRegistration.Status.PENDING).exists():
            raise forms.ValidationError("此用户名暂不可用。")
        return username


class LabSelectionForm(forms.Form):
    mode = forms.ChoiceField(label="关联方式", widget=forms.RadioSelect, choices=[
        ("existing", "关联现有实验室"), ("new", "创建实验室"),
    ])
    lab = forms.ModelChoiceField(label="现有实验室", queryset=Lab.objects.order_by("name", "pk"), required=False)

    def clean(self):
        data = super().clean()
        if data.get("mode") == "existing" and not data.get("lab") and "lab" not in self.errors:
            self.add_error("lab", "请选择要关联的实验室。")
        return data


class AdvisorReviewForm(forms.Form):
    decision = forms.ChoiceField(label="审核结果", choices=[("", "请选择"), ("approve", "通过"), ("reject", "拒绝")])


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "登录失败，请检查用户名和密码。",
        "inactive": "登录失败，请检查用户名和密码。",
    }


class AccountManagementForm(forms.ModelForm):
    role = forms.ChoiceField(label="业务角色", choices=[
        (User.Role.STUDENT, "学生"), (User.Role.ADVISOR, "导师"),
    ])

    class Meta:
        model = User
        fields = ("role", "is_active")
        labels = {"is_active": "允许登录及公开展示"}

    def clean_role(self):
        role = self.cleaned_data["role"]
        if (self.instance.role == User.Role.STUDENT and role == User.Role.ADVISOR
                and not (self.instance.lab_id and hasattr(self.instance, "advisor_profile"))):
            raise forms.ValidationError("导师账号须通过导师注册审核创建。")
        return role
