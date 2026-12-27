from contextlib import nullcontext

from django.contrib import messages
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_http_methods, require_safe
from django.views.decorators.cache import never_cache

from labs.forms import AdvisorForm, LabForm
from labs.models import AdvisorProfile, Lab
from .access import platform_admin_required
from .forms import AccountManagementForm, AdvisorReviewForm, LabSelectionForm, LoginForm, RegistrationForm
from .models import AdvisorRegistration, AuditEvent, User


class LimitedLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    attempt_limit = 20
    attempt_window = 300

    def post(self, request, *args, **kwargs):
        key = "lablink:login:" + request.META.get("REMOTE_ADDR", "unknown")
        # Reserve a slot before password validation. The cache timeout stays fixed.
        cache.add(key, 0, self.attempt_window)
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, self.attempt_window)
            attempts = 1
        if attempts > self.attempt_limit:
            if attempts == self.attempt_limit + 1:
                AuditEvent.objects.create(action="login_limited")
            response = self.render_to_response(self.get_context_data(
                form=self.get_form_class()(request=request),
                limited=True,
            ), status=429)
            response["Retry-After"] = str(self.attempt_window)
            return response
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditEvent.objects.create(actor=form.get_user(), action="login_success")
        return response

    def form_invalid(self, form):
        AuditEvent.objects.create(action="login_failed")
        return super().form_invalid(form)


class AuditedPasswordChangeView(PasswordChangeView):
    template_name = "form.html"
    extra_context = {"title": "修改密码", "submit_label": "更新密码"}
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditEvent.objects.create(actor=self.request.user, action="password_changed")
        messages.success(self.request, "密码已更新。")
        return response


@require_http_methods(["GET", "POST"])
@never_cache
def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        try:
            with transaction.atomic():
                if form.is_valid():
                    user = form.save()
                    AuditEvent.objects.create(actor=user, action="registered")
                    messages.success(request, "注册成功，请登录。")
                    return redirect("login")
        except IntegrityError:
            if not User.objects.filter(username__iexact=form.cleaned_data["username"]).exists():
                raise
            form.add_error("username", "该用户名已被使用。")
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
@never_cache
def register_advisor(request):
    if request.user.is_authenticated:
        return redirect("home")
    data = request.POST if request.method == "POST" else None
    form = RegistrationForm(data)
    profile_form = AdvisorForm(data, prefix="profile")
    lab_selection = LabSelectionForm(data, initial={"mode": "existing" if Lab.objects.exists() else "new"})
    wants_new_lab = data is not None and data.get("mode") == "new"
    lab_form = LabForm(data if wants_new_lab else None, prefix="new_lab")
    if request.method == "POST":
        try:
            with transaction.atomic():
                valid = [form.is_valid(), profile_form.is_valid(), lab_selection.is_valid()]
                if wants_new_lab:
                    valid.append(lab_form.is_valid())
                if all(valid):
                    user = form.save(commit=False)
                    AdvisorRegistration.objects.create(
                        username=user.username, password_hash=user.password,
                        profile_data=profile_form.cleaned_data,
                        lab=None if wants_new_lab else lab_selection.cleaned_data["lab"],
                        new_lab_data=lab_form.cleaned_data if wants_new_lab else {},
                    )
                    response = redirect(f"{reverse('register_advisor')}?submitted=1")
                    response["Cache-Control"] = "no-store"
                    request.session["advisor_registration_submitted"] = True
                    request.session.modified = True
                    return response
        except IntegrityError:
            if not AdvisorRegistration.objects.filter(
                username__iexact=form.cleaned_data["username"], status=AdvisorRegistration.Status.PENDING,
            ).exists():
                raise
            form.add_error("username", "此用户名暂不可用。")
    submitted = request.session.pop("advisor_registration_submitted", False)
    return render(request, "accounts/register.html", {
        "form": form, "advisor": True, "profile_form": profile_form,
        "lab_selection": lab_selection, "lab_form": lab_form,
        "submitted": submitted or request.GET.get("submitted") == "1",
    })


@require_safe
@never_cache
@require_safe
@platform_admin_required
@never_cache
def advisor_registrations(request):
    items = AdvisorRegistration.objects.select_related("lab").defer("password_hash").order_by("-created_at", "-pk")
    return render(request, "accounts/advisor_registrations.html", {
        "page_obj": Paginator(items, 24).get_page(request.GET.get("page")),
        "pending_count": AdvisorRegistration.objects.filter(status=AdvisorRegistration.Status.PENDING).count(),
    })


@require_http_methods(["GET", "POST"])
@platform_admin_required
def review_advisor_registration(request, pk):
    is_post = request.method == "POST"
    form = AdvisorReviewForm(request.POST if is_post else None)
    with transaction.atomic() if is_post else nullcontext():
        entries = AdvisorRegistration.objects.defer("password_hash")
        if is_post:
            entries = entries.select_for_update()
            actor = User.objects.select_for_update().get(pk=request.user.pk)
            if not actor.is_platform_admin:
                raise PermissionDenied
        entry = get_object_or_404(entries, pk=pk)
        if is_post and entry.status != AdvisorRegistration.Status.PENDING:
            messages.info(request, "此申请已处理。")
            return redirect("advisor_registrations")
        if is_post and form.is_valid():
            if form.cleaned_data["decision"] == "approve":
                if User.objects.filter(username__iexact=entry.username).exists():
                    form.add_error(None, "该用户名已被占用。可拒绝此申请，申请人可换用其他用户名重新注册。")
                else:
                    lab = entry.lab or Lab.objects.create(**{
                        key: entry.new_lab_data[key] for key in LabForm.base_fields if key in entry.new_lab_data
                    })
                    user = User.objects.create(
                        username=entry.username, password=entry.password_hash, role=User.Role.ADVISOR, lab=lab,
                    )
                    AdvisorProfile.objects.create(owner=user, **entry.profile_data)
                    entry.lab = lab
                    entry.status = AdvisorRegistration.Status.APPROVED
                    action = AuditEvent.Action.ADVISOR_APPROVED
            else:
                entry.status = AdvisorRegistration.Status.REJECTED
                action = AuditEvent.Action.ADVISOR_REJECTED
            if not form.errors:
                # 审核完成后清除待审核记录中暂存的密码哈希，避免敏感数据留存；并非硬编码口令
                entry.password_hash = ""  # nosec B105
                entry.save(update_fields=["password_hash", "status", "lab"])
                AuditEvent.objects.create(actor=request.user, action=action, target=f"advisor_registration:{pk}")
                messages.success(request, "导师注册申请已处理。")
                return redirect("advisor_registrations")
    return render(request, "accounts/advisor_review.html", {"entry": entry, "form": form})


@require_safe
@platform_admin_required
def account_list(request):
    query = request.GET.get("q", "").strip()[:150]
    users = User.objects.order_by("username", "pk")
    if query:
        users = users.filter(username__icontains=query)
    return render(request, "accounts/list.html", {
        "page_obj": Paginator(users, 24).get_page(request.GET.get("page")),
        "q": query,
    })


@require_http_methods(["GET", "POST"])
@platform_admin_required
def account_edit(request, pk):
    is_post = request.method == "POST"
    users = User.objects.select_for_update() if is_post else User.objects.all()
    with transaction.atomic() if is_post else nullcontext():
        user = get_object_or_404(
            users.filter(
                role__in=[User.Role.STUDENT, User.Role.ADVISOR], is_superuser=False, is_staff=False,
            ),
            pk=pk,
        )
        before = {"role": user.role, "is_active": user.is_active}
        form = AccountManagementForm(request.POST if request.method == "POST" else None, instance=user)
        if request.method == "POST" and form.is_valid():
            after = {field: form.cleaned_data[field] for field in before}
            if before != after:
                user.role, user.is_active = after["role"], after["is_active"]
                user.session_version += 1
                user.save(update_fields=["role", "is_active", "session_version"])
                AuditEvent.objects.create(
                    actor=request.user, action="account_changed", target=f"user:{pk}",
                    changes={"before": before, "after": after},
                )
            messages.success(request, "账号设置已保存。")
            return redirect("account_list")
    return render(request, "form.html", {
        "form": form, "title": f"管理账号 · {user.username}", "submit_label": "保存",
        "description": "停用账号或将导师改为学生会隐藏其主页和公告。恢复导师资格后，未下架内容将按原状态显示。",
    })


@require_safe
@platform_admin_required
def audit_list(request):
    return render(request, "accounts/audit.html", {
        "page_obj": Paginator(AuditEvent.objects.select_related("actor"), 30).get_page(request.GET.get("page")),
    })
