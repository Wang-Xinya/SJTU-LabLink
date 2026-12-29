from contextlib import nullcontext

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import DetailView, ListView

from accounts.access import advisor_required
from accounts.models import User
from opportunities.models import Opportunity
from .directory import public_departments
from .artwork import DEFAULT_COVER, DEPARTMENT_COVERS, default_cover
from .forms import AdvisorForm, AvatarForm, LabEditForm
from .models import AdvisorProfile, Lab, public_owners


class PublicDirectory:
    def get_queryset(self):
        items = self.model.objects.order_by("name", "pk")
        if self.model is Lab:
            return items.filter(**public_owners("members")).distinct()
        return items.filter(**public_owners()).select_related("owner__lab")


class DirectoryList(PublicDirectory, ListView):
    template_name = "labs/directory.html"
    paginate_by = 12

    def get_queryset(self):
        items = super().get_queryset()
        self.department = self.request.GET.get("department", "").strip()
        if self.department:
            return items.filter(department=self.department)
        return items

    def get_context_data(self, **kwargs):
        return super().get_context_data(departments=public_departments(), department=self.department, **kwargs)


class AdvisorList(DirectoryList):
    model = AdvisorProfile
    extra_context = {"title": "导师目录", "kind": "advisor"}


class LabList(DirectoryList):
    model = Lab
    extra_context = {"title": "实验室目录", "kind": "lab"}


class AdvisorDetail(PublicDirectory, DetailView):
    model = AdvisorProfile
    template_name = "labs/profile.html"

    def get_context_data(self, **kwargs):
        owner_id = self.object.owner_id
        return super().get_context_data(
            lab=self.object.owner.lab,
            announcements=Opportunity.objects.public().filter(owner_id=owner_id).with_byline()[:8],
            **kwargs,
        )


class LabDetail(PublicDirectory, DetailView):
    model = Lab
    template_name = "labs/profile.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            advisors=AdvisorProfile.objects.filter(**public_owners(), owner__lab=self.object).order_by("name", "pk"),
            announcements=Opportunity.objects.public().filter(lab=self.object).with_byline()[:8],
            kind="lab",
            **kwargs,
        )


def edit_owned(request, model, form_type, title, destination):
    is_post = request.method == "POST"
    with transaction.atomic() if is_post else nullcontext():
        owner = User.objects.select_for_update().get(pk=request.user.pk) if is_post else request.user
        if not owner.is_active or owner.role != User.Role.ADVISOR or owner.is_platform_admin:
            raise PermissionDenied
        if model is Lab:
            labs = Lab.objects.select_for_update() if is_post else Lab.objects.all()
            profile = labs.get(pk=owner.lab_id) if owner.lab_id else Lab()
        else:
            profiles = AdvisorProfile.objects.select_for_update() if is_post else AdvisorProfile.objects.all()
            profile = profiles.filter(owner=owner).first() or AdvisorProfile(owner=owner)
        form = form_type(request.POST if request.method == "POST" else None, instance=profile)
        if request.method == "POST" and form.is_valid():
            profile = form.save()
            if model is Lab and owner.lab_id is None:
                owner.lab = profile
                owner.save(update_fields=["lab"])
            messages.success(request, "公开资料已保存。")
            return redirect(destination, pk=profile.pk)
    return render(request, "labs/edit_lab.html" if model is Lab else "form.html", {
        "automatic_cover": default_cover(profile) if model is Lab else None,
        "cover_lookup": {"departments": DEPARTMENT_COVERS, "fallback": DEFAULT_COVER} if model is Lab else None,
        "form": form, "title": title, "submit_label": "保存并公开",
        "description": (
            "同一实验室的导师均可编辑此页面。保存后公开展示，请只填写允许公开的信息。"
            if model is Lab else "本页资料保存后公开展示，请只填写允许公开的信息。"
        ),
    })


@require_http_methods(["GET", "POST"])
@advisor_required
def edit_advisor(request):
    return edit_owned(request, AdvisorProfile, AdvisorForm, "编辑导师主页", "advisor_detail")


@require_http_methods(["GET", "POST"])
@advisor_required
def edit_lab(request):
    return edit_owned(request, Lab, LabEditForm, "编辑实验室主页", "lab_detail")


@require_POST
@advisor_required
def edit_avatar(request):
    form = AvatarForm(request.POST)
    if not form.is_valid():
        messages.error(request, "请从头像库中选择头像。")
        return redirect("workspace")
    avatar_id = form.cleaned_data["avatar_id"]
    if not AdvisorProfile.objects.filter(owner=request.user).update(avatar_id=avatar_id):
        messages.info(request, "请先完善导师主页，再选择头像。")
        return redirect("advisor_edit")
    messages.success(request, "已恢复默认头像。" if avatar_id is None else "头像已更新。")
    return redirect("workspace")
