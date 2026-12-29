from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import DatabaseError, IntegrityError
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.access import advisor_required, platform_admin_required
from accounts.models import AuditEvent, User
from opportunities.models import Opportunity

from . import services
from .attachments import saved_pdf
from .forms import DynamicApplicationForm, AuditFilter, InboxFilter
from .models import Application, ApplicationEvent, ApplicationPDF

FORM_POST_LIMIT = 30
FORM_POST_WINDOW = 60


def _too_many_submissions(user):
    key = f"lablink:application-form:{user.pk}"
    if cache.add(key, 1, FORM_POST_WINDOW):
        return False
    try:
        return cache.incr(key) > FORM_POST_LIMIT
    except ValueError:  # The fixed window expired between add and incr.
        cache.add(key, 1, FORM_POST_WINDOW)
        return False


def workflow_errors(view):
    @wraps(view)
    def wrapped(request, pk):
        applying = request.resolver_match.url_name == "apply_to_opportunity"
        try:
            if pk > 2**63 - 1:
                raise Http404
            return view(request, pk)
        except (Http404, PermissionDenied):
            AuditEvent.objects.create(
                actor=request.user, action=AuditEvent.Action.APPLICATION_DENIED,
                target=f"{'opportunity' if applying else 'application'}:{pk}"[:64],
                changes={"method": request.method},
            )
            raise
        except services.Conflict as exc:
            message, status = str(exc), 409
        except IntegrityError:
            message, status = "记录有冲突，请刷新后重试。", 409
        except DatabaseError:
            message, status = "暂时无法保存，请稍后重新查看申请。", 503
        return render(request, "applications/error.html", {
            "message": message, "pk": pk, "applying": applying,
        }, status=status)
    return wrapped


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
@workflow_errors
def apply_to_opportunity(request, pk):
    if request.user.role != User.Role.STUDENT or request.user.is_platform_admin or not request.user.is_active:
        raise PermissionDenied
    if request.method == "POST" and _too_many_submissions(request.user):
        response = render(request, "applications/error.html", {
            "pk": pk, "applying": True, "message": "保存或提交过于频繁，请稍后再试。",
        }, status=429)
        response["Retry-After"] = str(FORM_POST_WINDOW)
        return response
    item = get_object_or_404(Opportunity.objects.public().open().with_byline(), pk=pk)
    if request.method == "POST":
        app, form, changed = services.save_form(request.user, pk, request.POST, request.FILES)
        if form is None:
            if changed:
                messages.success(request, "草稿已保存。" if not app.submitted_at else "申请已成功提交。")
            else:
                messages.info(request, "你已经提交过该公告的有效申请。")
            return redirect("application_detail", pk=app.pk)
    else:
        app = services.active_for(request.user, item).first()
        if app and app.status != Application.Status.DRAFT:
            return redirect("application_detail", pk=app.pk)
        services.require_unmatched(request.user.pk)
        if not app and services.occupied(item) >= item.slots:
            raise services.Conflict(services.FULL)
        fields = list(item.form_fields.all())
        if not fields:
            messages.info(request, "该公告暂未配置申请表单，暂时无法提交申请。")
            return redirect("opportunity_detail", pk=pk)
        initial = {f"field_{a.form_field_id}": a.answer_text for a in app.answers.all()} if app else {}
        form = DynamicApplicationForm(fields, initial=initial, saved=saved_pdf(app))
    return render(request, "applications/apply.html", {
        "opportunity": item, "form": form, "draft": app,
    })


@require_safe
@login_required
@never_cache
@workflow_errors
def download_pdf(request, pk):
    attachment = get_object_or_404(
        ApplicationPDF.objects.filter(answer__application__in=services.visible_to(request.user)),
        answer__application_id=pk, answer__field_type_snapshot="pdf",
    )
    response = HttpResponse(attachment.content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="application-{pk}.pdf"'
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _inbox(request, advisor):
    items = services.visible_to(request.user).select_related(
        "student", "opportunity__lab", "opportunity__owner__advisor_profile",
    ).order_by("-updated_at", "-pk")
    notices = ApplicationEvent.objects.filter(
        recipient=request.user, application__in=items,
    ).select_related("application__opportunity", "actor").order_by("-pk")[:5]
    filters = InboxFilter(request.GET, advisor=advisor)
    selected = None
    if filters.is_valid():
        data = filters.cleaned_data
        if data["status"]:
            items = items.filter(status=data["status"])
        if data["q"]:
            query = Q(opportunity__title__icontains=data["q"])
            if advisor:
                query |= Q(student__username__icontains=data["q"])
            items = items.filter(query)
        if data["opportunity"]:
            if advisor:
                selected = get_object_or_404(
                    services.with_capacity(Opportunity.objects.filter(owner=request.user)),
                    pk=data["opportunity"],
                )
            items = items.filter(opportunity_id=data["opportunity"])
    else:
        items = items.none()
    return render(request, "applications/list.html", {
        "page_obj": Paginator(items, 15).get_page(request.GET.get("page")),
        "advisor": advisor, "filters": filters, "selected": selected, "notices": notices,
    })


@require_safe
@login_required
@never_cache
def my_applications(request):
    if request.user.role != User.Role.STUDENT:
        raise PermissionDenied
    return _inbox(request, False)


@require_safe
@advisor_required
def review_applications(request):
    return _inbox(request, True)


@require_safe
@login_required
@never_cache
@workflow_errors
def application_detail(request, pk):
    app = get_object_or_404(
        services.visible_to(request.user).select_related("student", "opportunity__lab")
        .prefetch_related("answers"), pk=pk,
    )
    advisor = request.user.role == User.Role.ADVISOR
    events = app.events.select_related("actor")
    if advisor:
        events = events.exclude(to_status=Application.Status.DRAFT)
    actions = [
        (name, rule, services.blocked_reason(app, name))
        for name, rule in services.RULES.items()
        if app.status == rule.source and request.user.role in rule.roles
    ]
    return render(request, "applications/detail.html", {
        "application": app, "advisor": advisor, "events": events, "actions": actions,
        "match_id": services.confirmed_match_id(app.student_id) if app.status == Application.Status.DRAFT else None,
        "available": app.opportunity.slots - services.occupied(app.opportunity),
    })


@require_POST
@login_required
@never_cache
@workflow_errors
def application_transition(request, pk):
    action = request.POST.get("action")
    app = services.transition(request.user, pk, action, request.POST.get("version"), request.POST.get("reason", ""))
    messages.success(request, f"操作成功，申请状态已更新为「{app.get_status_display()}」。")
    response = redirect("application_detail", pk=pk)
    response.status_code = 303
    return response


@require_safe
@platform_admin_required
def application_audit(request):
    events = ApplicationEvent.objects.select_related(
        "actor", "application__student", "application__opportunity",
    ).order_by("-created_at", "-pk")
    filters = AuditFilter(request.GET)
    if filters.is_valid():
        data = filters.cleaned_data
        if data["application"]:
            events = events.filter(application_id=data["application"])
        if data["actor"]:
            events = events.filter(actor__username__icontains=data["actor"])
        if data["status"]:
            events = events.filter(to_status=data["status"])
        if data["opportunity"]:
            events = events.filter(application__opportunity_id=data["opportunity"])
    else:
        events = events.none()
    return render(request, "applications/audit.html", {
        "page_obj": Paginator(events, 25).get_page(request.GET.get("page")), "filters": filters,
    })
