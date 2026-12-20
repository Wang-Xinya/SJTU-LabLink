from contextlib import nullcontext

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from django.views.generic import DetailView, ListView, TemplateView

from accounts.access import advisor_required, platform_admin_required
from accounts.models import AuditEvent, User
from labs.models import AdvisorProfile, Lab
from .forms import OpportunityForm, SearchForm, TakedownForm
from .models import Opportunity


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(announcements=Opportunity.objects.public().open().with_byline()[:6], **kwargs)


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


def locked_advisor(request):
    user = User.objects.select_for_update().get(pk=request.user.pk)
    if not user.is_active or user.role != User.Role.ADVISOR or user.is_platform_admin:
        raise PermissionDenied
    return user


@require_safe
@advisor_required
def workspace(request):
    return render(request, "opportunities/manage.html", {
        "page_obj": Paginator(Opportunity.objects.filter(owner=request.user).select_related("lab").order_by("-updated_at", "-pk"), 20)
            .get_page(request.GET.get("page")),
    })


@require_safe
@advisor_required
def preview(request, pk):
    item = get_object_or_404(Opportunity.objects.filter(owner=request.user).with_byline(), pk=pk)
    return render(request, "opportunities/detail.html", {"object": item, "preview": True})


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
        form = OpportunityForm(request.POST if request.method == "POST" else None, instance=item)
        if request.method == "POST" and form.is_valid():
            form.save()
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
        "page_obj": Paginator(items, 20).get_page(request.GET.get("page")),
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
        "description": "下架后公告将从公开页面移除，导师无法自行重新发布。",
        "review_item": item,
    })
