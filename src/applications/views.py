from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.models import User
from opportunities.models import Opportunity

from .forms import DynamicApplicationForm
from .models import Application, ApplicationAnswer, ApplicationEvent


def _ensure_student(user):
    if not user.is_authenticated or not user.is_active or user.role != User.Role.STUDENT:
        raise PermissionDenied("只有正常启用的学生账号可以提交或查看申请。")


def _get_open_opportunity(pk):
    opportunity = get_object_or_404(Opportunity.objects.select_related("lab", "owner"), pk=pk)
    if not opportunity.is_open or not Opportunity.objects.public().filter(pk=pk).exists():
        raise Http404("该公告当前不接受申请。")
    return opportunity


def _existing_active_application(student, opportunity):
    return Application.objects.filter(
        student=student,
        opportunity=opportunity,
        status__in=Application.ACTIVE_STATUSES,
    ).first()


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def apply_to_opportunity(request, pk):
    """Render the advisor-defined form and create one submitted application."""
    _ensure_student(request.user)

    if request.method == "GET":
        opportunity = _get_open_opportunity(pk)
        form_fields = list(opportunity.form_fields.all())
        if not form_fields:
            messages.info(request, "该公告暂未配置申请表单，暂时无法提交申请。")
            return redirect("opportunity_detail", pk=opportunity.pk)
        existing = _existing_active_application(request.user, opportunity)
        if existing:
            return redirect("application_detail", pk=existing.pk)
        form = DynamicApplicationForm(form_fields)
        return render(request, "applications/apply.html", {
            "opportunity": opportunity,
            "form_fields": form_fields,
            "form": form,
        })

    try:
        with transaction.atomic():
            # Lock the account and opportunity before checking eligibility/duplicates.
            student = User.objects.select_for_update().get(pk=request.user.pk)
            _ensure_student(student)
            opportunity = Opportunity.objects.select_for_update().filter(pk=pk).first()
            if opportunity is None:
                raise Http404
            if not opportunity.is_open or not Opportunity.objects.public().filter(pk=pk).exists():
                raise Http404("该公告当前不接受申请。")

            form_fields = list(opportunity.form_fields.all())
            if not form_fields:
                messages.info(request, "该公告暂未配置申请表单，暂时无法提交申请。")
                return redirect("opportunity_detail", pk=opportunity.pk)

            existing = _existing_active_application(student, opportunity)
            if existing:
                messages.info(request, "你已经提交过该公告的有效申请。")
                return redirect("application_detail", pk=existing.pk)

            form = DynamicApplicationForm(form_fields, request.POST)
            if form.is_valid():
                application = Application.objects.create(
                    student=student,
                    opportunity=opportunity,
                    status=Application.Status.SUBMITTED,
                )
                answers = []
                for form_field in form_fields:
                    value = form.cleaned_data.get(f"field_{form_field.pk}", "")
                    answers.append(ApplicationAnswer(
                        application=application,
                        form_field=form_field,
                        field_label_snapshot=form_field.label,
                        field_type_snapshot=form_field.field_type,
                        field_order_snapshot=form_field.position,
                        answer_text=value,
                    ))
                ApplicationAnswer.objects.bulk_create(answers)
                ApplicationEvent.objects.create(
                    application=application,
                    actor=student,
                    from_status="",
                    to_status=Application.Status.SUBMITTED,
                    note="学生提交申请",
                )
                messages.success(request, "申请已成功提交。")
                return redirect("application_detail", pk=application.pk)
    except IntegrityError:
        # The database uniqueness constraint is the final guard against concurrent duplicates.
        existing = Application.objects.filter(
            student=request.user,
            opportunity_id=pk,
            status__in=Application.ACTIVE_STATUSES,
        ).first()
        if existing:
            messages.info(request, "你已经提交过该公告的有效申请。")
            return redirect("application_detail", pk=existing.pk)
        raise

    return render(request, "applications/apply.html", {
        "opportunity": opportunity,
        "form_fields": form_fields,
        "form": form,
    })


@require_safe
@login_required
@never_cache
def my_applications(request):
    _ensure_student(request.user)
    items = Application.objects.filter(student=request.user).select_related(
        "opportunity", "opportunity__lab", "opportunity__owner__advisor_profile",
    )
    return render(request, "applications/list.html", {
        "page_obj": Paginator(items, 15).get_page(request.GET.get("page")),
    })


@require_safe
@login_required
@never_cache
def application_detail(request, pk):
    _ensure_student(request.user)
    application = get_object_or_404(
        Application.objects.filter(student=request.user).select_related("opportunity", "opportunity__lab")
        .prefetch_related("answers"),
        pk=pk,
    )
    return render(request, "applications/detail.html", {"application": application})
