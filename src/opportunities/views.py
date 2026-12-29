from contextlib import nullcontext

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from django.views.generic import DetailView, ListView, TemplateView

from accounts.access import advisor_required, platform_admin_required
from accounts.models import AuditEvent, User
from applications.models import Application, ApplicationEvent
from applications.services import active_for, confirmed_match_id, occupied, visible_to, with_capacity
from labs.artwork import default_avatar
from labs.directory import public_departments
from labs.forms import AvatarForm
from labs.models import AdvisorProfile, Lab, public_owners
from .forms import OpportunityForm, SearchForm, TakedownForm
from .form_field_forms import FormFieldForm
from .models import FormField, Opportunity


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        public = Opportunity.objects.public()
        return super().get_context_data(
            announcements=public.open().with_byline()[:6],
            advisor_count=AdvisorProfile.objects.filter(**public_owners()).count(),
            lab_count=Lab.objects.filter(**public_owners("members")).distinct().count(),
            department_count=public_departments().count(),
            announcement_count=public.count(),
            **kwargs,
        )


class OpportunityList(ListView):
    template_name = "opportunities/list.html"
    paginate_by = 12

    def get_queryset(self):
        self.search = SearchForm(self.request.GET)
        results = Opportunity.objects.public().with_byline()
        if not self.search.is_valid():
            return results.none()
        data = self.search.cleaned_data
        if data["q"]:
            results = results.filter(
                Q(title__icontains=data["q"]) | Q(requirements__icontains=data["q"]) |
                Q(lab__name__icontains=data["q"]) | Q(owner__advisor_profile__name__icontains=data["q"])
            )
        if data["direction"]:
            results = results.filter(direction__icontains=data["direction"])
        if data["state"] == "open":
            results = results.open()
        elif data["state"] == "ended":
            results = results.exclude(Opportunity.open_condition())
        return results

    def get_context_data(self, **kwargs):
        return super().get_context_data(search=self.search, **kwargs)


class OpportunityDetail(DetailView):
    template_name = "opportunities/detail.html"
    queryset = Opportunity.objects.public().with_byline()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form_fields = self.object.form_fields.all()
        context["form_fields"] = form_fields
        context["has_application_form"] = form_fields.exists()
        context["existing_application"] = None
        context["remaining"] = self.object.slots - occupied(self.object)
        user = self.request.user
        if user.is_authenticated and user.is_active and user.role == User.Role.STUDENT:
            existing = active_for(user, self.object).first()
            context["existing_application"] = existing
            if not existing or existing.status == Application.Status.DRAFT:
                context["match_id"] = confirmed_match_id(user.pk)
        return context


def locked_advisor(request):
    user = User.objects.select_for_update().get(pk=request.user.pk)
    if not user.is_active or user.role != User.Role.ADVISOR or user.is_platform_admin:
        raise PermissionDenied
    return user


@require_safe
@advisor_required
def workspace(request):
    owned = Opportunity.objects.filter(owner=request.user)
    applications = visible_to(request.user)
    events = ApplicationEvent.objects.filter(
        recipient=request.user, application__in=applications, actor_id=F("application__student_id"),
    ).exclude(to_status=Application.Status.DRAFT).select_related(
        "application__opportunity", "actor",
    ).order_by("-created_at", "-pk")[:5]
    archived = list(owned.filter(status=Opportunity.Status.ARCHIVED).order_by("-updated_at", "-pk")[:3])
    reasons = dict(AuditEvent.objects.filter(
        action=AuditEvent.Action.OPPORTUNITY_TAKEDOWN, target__in=[f"opportunity:{o.pk}" for o in archived],
    ).values_list("target", "changes"))
    for item in archived:
        item.reason = reasons.get(f"opportunity:{item.pk}", {}).get("reason", "")
    profile = getattr(request.user, "advisor_profile", None)
    return render(request, "opportunities/manage.html", {
        "profile": profile,
        "avatar_form": AvatarForm(initial={"avatar_id": profile.avatar_id or "auto"}) if profile else None,
        "automatic_avatar": default_avatar(profile) if profile else None,
        "notices": events, "archived": archived,
        "pending_count": applications.filter(status=Application.Status.SUBMITTED).count(),
        "page_obj": Paginator(with_capacity(owned)
                              .select_related("lab").order_by("-updated_at", "-pk"), 20)
            .get_page(request.GET.get("page")),
    })


@require_safe
@advisor_required
def preview(request, pk):
    item = get_object_or_404(Opportunity.objects.filter(owner=request.user).with_byline(), pk=pk)
    form_fields = item.form_fields.all()
    return render(request, "opportunities/detail.html", {
        "object": item, "preview": True, "form_fields": form_fields,
        "has_application_form": form_fields.exists(),
    })


@require_safe
@advisor_required
def form_field_list(request, pk):
    item = get_object_or_404(Opportunity.objects.filter(owner=request.user), pk=pk)
    fields = list(item.form_fields.all())
    return render(request, "opportunities/form_fields.html", {
        "item": item,
        "fields": fields,
        "order": ",".join(str(f.pk) for f in fields),
        "can_edit": item.status in [Opportunity.Status.DRAFT, Opportunity.Status.CLOSED],
    })


@require_http_methods(["GET", "POST"])
@advisor_required
def form_field_create(request, pk):
    is_post = request.method == "POST"
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects
        item = get_object_or_404(items.filter(owner=owner), pk=pk)
        if item.status not in [Opportunity.Status.DRAFT, Opportunity.Status.CLOSED]:
            messages.error(request, "公告发布期间不能修改申请表单。请先关闭招生。")
            return redirect("opportunity_form_fields", pk=item.pk)
        if item.form_fields.count() >= 20:
            messages.error(request, "每条公告最多配置 20 个申请字段。")
            return redirect("opportunity_form_fields", pk=item.pk)
        form = FormFieldForm(request.POST if is_post else None, instance=FormField(opportunity=item))
        if is_post and form.is_valid():
            field = form.save(commit=False)
            field.position = item.form_fields.count()
            field.save()
            messages.success(request, "申请字段已添加。")
            return redirect("opportunity_form_fields", pk=item.pk)
    return render(request, "form.html", {
        "form": form, "title": f"添加申请字段 · {item.title}", "submit_label": "添加字段",
        "description": "字段类型和选项会在学生打开申请页面时由服务器动态生成。",
    })


@require_http_methods(["GET", "POST"])
@advisor_required
def form_field_edit(request, pk, field_pk):
    is_post = request.method == "POST"
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects
        item = get_object_or_404(items.filter(owner=owner), pk=pk)
        if item.status not in [Opportunity.Status.DRAFT, Opportunity.Status.CLOSED]:
            messages.error(request, "公告发布期间不能修改申请表单。请先关闭招生。")
            return redirect("opportunity_form_fields", pk=item.pk)
        fields = FormField.objects.select_for_update() if is_post else FormField.objects
        field = get_object_or_404(fields.filter(opportunity=item), pk=field_pk)
        form = FormFieldForm(request.POST or None, instance=field)
        if is_post and form.is_valid():
            form.save()
            messages.success(request, "申请字段已更新。")
            return redirect("opportunity_form_fields", pk=item.pk)
    return render(request, "form.html", {
        "form": form, "title": f"编辑申请字段 · {item.title}", "submit_label": "保存修改",
    })


@require_http_methods(["GET", "POST"])
@advisor_required
def form_field_delete(request, pk, field_pk):
    is_post = request.method == "POST"
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects
        item = get_object_or_404(items.filter(owner=owner), pk=pk)
        if item.status not in [Opportunity.Status.DRAFT, Opportunity.Status.CLOSED]:
            messages.error(request, "公告发布期间不能修改申请表单。请先关闭招生。")
            return redirect("opportunity_form_fields", pk=item.pk)
        fields = FormField.objects.select_for_update() if is_post else FormField.objects
        field = get_object_or_404(fields.filter(opportunity=item), pk=field_pk)
        if is_post:
            if field.answers.exists():
                messages.error(request, "该字段已有学生提交的答案，不能删除，以免破坏申请记录。")
                return redirect("opportunity_form_fields", pk=item.pk)
            field.delete()
            save_order(item, list(item.form_fields.all()))
            messages.success(request, "申请字段已删除。")
            return redirect("opportunity_form_fields", pk=item.pk)
    return render(request, "opportunities/form_field_delete.html", {"item": item, "field": field})


def save_order(item, fields):
    # Caller holds the opportunity lock. Move out of the target range before
    # renumbering because MySQL checks uniqueness after each individual row.
    if any(field.position != index for index, field in enumerate(fields)):
        item.form_fields.update(position=F("position") + 20)
        for index, field in enumerate(fields):
            field.position = index
        FormField.objects.bulk_update(fields, ["position"])


@require_POST
@advisor_required
@transaction.atomic
def reorder_fields(request, pk):
    owner = locked_advisor(request)
    item = get_object_or_404(Opportunity.objects.select_for_update(), pk=pk, owner=owner)
    if item.status not in (Opportunity.Status.DRAFT, Opportunity.Status.CLOSED):
        messages.error(request, "当前公告的申请表单已锁定，不能调整顺序。")
        return redirect("opportunity_form_fields", pk=pk)
    fields = list(item.form_fields.select_for_update())
    ids = [str(field.pk) for field in fields]
    move, _, source = request.POST.get("move", "").partition(":")
    if request.POST.get("order") != ",".join(ids) or source not in ids:
        messages.error(request, "字段列表已变化，请核对后重新排序。")
    else:
        start = ids.index(source)
        target = request.POST.get("target")
        if move == "drop" and target in ids:
            end = ids.index(target)
        elif move in ("up", "down"):
            end = start + (1 if move == "down" else -1)
        else:
            end = -1
        if 0 <= end < len(fields):
            fields.insert(end, fields.pop(start))
            save_order(item, fields)
            messages.success(request, f"字段已移至第 {end + 1} 项。")
            return redirect(reverse("opportunity_form_fields", args=[pk], fragment=f"field-{source}"))
        else:
            messages.error(request, "请选择有效的目标位置。")
    return redirect("opportunity_form_fields", pk=pk)


@require_http_methods(["GET", "POST"])
@advisor_required
def create_opportunity(request):
    is_post = request.method == "POST"
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        lab = owner.lab
        if lab is None:
            messages.info(request, "请先完成实验室主页，再创建公告。")
            return redirect("lab_edit")
        item = Opportunity(owner=owner, lab=lab)
        form = OpportunityForm(request.POST if request.method == "POST" else None, instance=item)
        if request.method == "POST" and form.is_valid():
            item = form.save()
            messages.success(request, "草稿已保存，可以预览后发布。")
            return redirect("opportunity_preview", pk=item.pk)
    return render(request, "form.html", {"form": form, "title": "新建招生公告", "submit_label": "保存草稿"})


@require_http_methods(["GET", "POST"])
@advisor_required
def edit_opportunity(request, pk):
    is_post = request.method == "POST"
    items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects.all()
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        item = get_object_or_404(items.filter(owner=owner), pk=pk)
        if item.status == Opportunity.Status.ARCHIVED:
            raise PermissionDenied("已下架公告不可修改。")
        old_slots = item.slots
        form = OpportunityForm(request.POST if request.method == "POST" else None, instance=item)
        if request.method == "POST" and form.is_valid():
            form.save()
            if old_slots != item.slots:
                AuditEvent.objects.create(
                    actor=owner, action=AuditEvent.Action.SLOT_CHANGED, target=f"opportunity:{pk}",
                    changes={"before": old_slots, "after": item.slots},
                )
            messages.success(request, "公告已保存。")
            return redirect("opportunity_preview", pk=pk)
    return render(request, "form.html", {"form": form, "title": "编辑公告", "submit_label": "保存"})


@require_POST
@advisor_required
def transition(request, pk, action):
    with transaction.atomic():
        owner = locked_advisor(request)
        item = get_object_or_404(Opportunity.objects.select_for_update().filter(owner=owner), pk=pk)
        before = item.status
        now = timezone.now()
        if action == "publish" and before in [Opportunity.Status.DRAFT, Opportunity.Status.CLOSED]:
            if item.lab_id != owner.lab_id:
                raise PermissionDenied
            if item.deadline <= now:
                messages.error(request, "发布前请将截止时间设置为未来。")
                return redirect("opportunity_edit", pk=item.pk)
            if not AdvisorProfile.objects.filter(owner=owner).exists():
                messages.error(request, "发布前请先完成导师主页。")
                return redirect("advisor_edit")
            item.status = Opportunity.Status.PUBLISHED
            item.published_at = item.published_at or now
        elif action == "close" and before == Opportunity.Status.PUBLISHED:
            item.status = Opportunity.Status.CLOSED
        else:
            raise PermissionDenied("该公告当前无法执行此操作。")
        item.save(update_fields=["status", "published_at", "updated_at"])
        AuditEvent.objects.create(actor=owner, action="opportunity_status", target=f"opportunity:{pk}",
                                  changes={"before": before, "after": item.status})
    messages.success(request, "公告状态已更新。")
    return redirect("workspace")


@require_safe
@platform_admin_required
def moderation(request):
    items = Opportunity.objects.filter(status__in=[Opportunity.Status.PUBLISHED, Opportunity.Status.CLOSED,
                                                   Opportunity.Status.ARCHIVED]).with_byline()
    return render(request, "opportunities/manage.html", {
        "page_obj": Paginator(with_capacity(items).order_by("-published_at", "-pk"), 20)
            .get_page(request.GET.get("page")),
        "moderator": True,
    })


@require_http_methods(["GET", "POST"])
@advisor_required
def delete_opportunity(request, pk):
    is_post = request.method == "POST"
    items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects.all()
    with transaction.atomic() if is_post else nullcontext():
        owner = locked_advisor(request) if is_post else request.user
        item = get_object_or_404(items.filter(owner=owner), pk=pk)
        if is_post:
            if item.applications.exists():
                messages.error(request, "该公告已有学生申请记录，不能删除。你可以关闭招生以停止接收新申请。")
                return redirect("opportunity_preview", pk=item.pk)
            AuditEvent.objects.create(
                actor=owner, action=AuditEvent.Action.OPPORTUNITY_DELETED, target=f"opportunity:{pk}",
                changes={"status": item.status},
            )
            item.delete()
            messages.success(request, "公告已删除。")
            return redirect("workspace")
    return render(request, "opportunities/delete.html", {"item": item})


@require_http_methods(["GET", "POST"])
@platform_admin_required
def takedown(request, pk):
    is_post = request.method == "POST"
    items = Opportunity.objects.select_for_update() if is_post else Opportunity.objects.all()
    with transaction.atomic() if is_post else nullcontext():
        item = get_object_or_404(items.select_related("lab").filter(
            status__in=[Opportunity.Status.PUBLISHED, Opportunity.Status.CLOSED],
        ), pk=pk)
        form = TakedownForm(request.POST if request.method == "POST" else None)
        pending = item.applications.filter(status="accepted").count()
        if request.method == "POST" and form.is_valid():
            before = item.status
            item.status = Opportunity.Status.ARCHIVED
            item.save(update_fields=["status", "updated_at"])
            AuditEvent.objects.create(actor=request.user, action="opportunity_takedown", target=f"opportunity:{pk}",
                                      changes={"before": before, "after": item.status, "reason": form.cleaned_data["reason"]})
            messages.success(request, "公告已从公开页面下架。")
            return redirect("moderation")
    return render(request, "form.html", {
        "title": f"下架公告 · {item.title}", "form": form, "submit_label": "确认下架",
        "description": "下架后公告将从公开页面移除，导师无法自行重新发布。" + (
            f"仍有 {pending} 份拟接收。下架后将无法确认，请联系师生处理预占名额。" if pending else ""
        ),
        "review_item": item,
    })
