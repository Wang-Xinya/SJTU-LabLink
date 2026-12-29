"""Application writes. Always lock accounts, then the opportunity, then the application."""
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.models import User
from opportunities.models import FormField, Opportunity

from .attachments import saved_pdf, validate_upload
from .forms import DynamicApplicationForm
from .models import Application, ApplicationAnswer, ApplicationEvent, ApplicationPDF

Status = Application.Status
STUDENT, ADVISOR = User.Role.STUDENT, User.Role.ADVISOR
STALE = "申请已更新，请刷新后核对最新状态。"
FULL = "名额已满，请等待名额释放。"


class Conflict(Exception):
    """Safe message for a stale form or an unmet business condition."""


@dataclass(frozen=True)
class Rule:
    source: str
    target: str
    roles: tuple
    label: str
    reason: bool = False


# Draft editing and submission additionally require dynamic form validation.
RULES = {
    "discard": Rule(Status.DRAFT, Status.CANCELLED, (STUDENT,), "作废草稿"),
    "withdraw": Rule(Status.SUBMITTED, Status.WITHDRAWN, (STUDENT,), "撤回申请"),
    "start_review": Rule(Status.SUBMITTED, Status.UNDER_REVIEW, (ADVISOR,), "开始审核"),
    "accept": Rule(Status.UNDER_REVIEW, Status.ACCEPTED, (ADVISOR,), "通过并预占名额"),
    "reject": Rule(Status.UNDER_REVIEW, Status.REJECTED, (ADVISOR,), "拒绝申请", True),
    "confirm": Rule(Status.ACCEPTED, Status.CONFIRMED, (STUDENT,), "确认双选"),
    "cancel_offer": Rule(Status.ACCEPTED, Status.CANCELLED, (STUDENT, ADVISOR), "取消拟接收", True),
    "cancel_match": Rule(Status.CONFIRMED, Status.CANCELLED, (STUDENT, ADVISOR), "取消双选", True),
}


def visible_to(user):
    if not user.is_active or user.is_platform_admin:
        raise PermissionDenied
    if user.role == STUDENT:
        return Application.objects.filter(student=user)
    if user.role == ADVISOR:
        # Never expose drafts, including discarded ones.
        return Application.objects.filter(opportunity__owner=user, submitted_at__isnull=False).exclude(
            status=Status.DRAFT,
        )
    raise PermissionDenied


def with_capacity(items):
    return items.annotate(
        reserved=Count("applications", filter=Q(applications__status=Status.ACCEPTED)),
        confirmed=Count("applications", filter=Q(applications__status=Status.CONFIRMED)),
    )


def occupied(item):
    return item.applications.filter(status__in=Application.OCCUPIED_STATUSES).count()


def active_for(student, item):
    return Application.objects.filter(
        student=student, opportunity=item, status__in=Application.ACTIVE_STATUSES,
    )


def confirmed_match_id(student_id):
    # A match stays in effect even after its announcement closes.
    return Application.objects.filter(
        student_id=student_id, status=Status.CONFIRMED,
    ).values_list("pk", flat=True).first()


def require_unmatched(student_id):
    if confirmed_match_id(student_id) is not None:
        raise Conflict("你已确认双选，暂时无法填写或提交其他申请。取消当前双选后可重新申请")


def _record(app, actor, before, note):
    recipient_id = None
    if app.submitted_at:
        recipient_id = app.opportunity.owner_id if actor.pk == app.student_id else app.student_id
    ApplicationEvent.objects.create(
        application=app, actor=actor, from_status=before, to_status=app.status,
        note=note, recipient_id=recipient_id,
    )


def blocked_reason(app, action):
    """Shared by the detail page and the locked write path."""
    item = app.opportunity
    if action in ("accept", "cancel_match") and not item.is_open:
        return "仅在公告已发布且未截止时可操作。"
    if action == "accept" and occupied(item) >= item.slots:
        return FULL
    if action == "confirm":
        if item.status == Opportunity.Status.ARCHIVED:
            return "公告已下架，无法确认。"
        if confirmed_match_id(app.student_id) is not None:
            return "你已确认其他机会，每人只能确认一个机会。"
        if occupied(item) > item.slots:
            return "名额记录异常，请联系管理员。"
    return ""


def transition(actor, pk, action, version, reason=""):
    # Resolve references within the caller's scope before taking any write lock.
    ref = get_object_or_404(visible_to(actor).only("student_id", "opportunity_id"), pk=pk)
    with transaction.atomic():
        accounts = User.objects.select_for_update()
        student = accounts.get(pk=ref.student_id)
        actor = student if actor.pk == student.pk else accounts.get(pk=actor.pk)
        item = Opportunity.objects.select_for_update().get(pk=ref.opportunity_id)
        app = get_object_or_404(
            Application.objects.select_for_update(), pk=pk, student=student, opportunity=item,
        )
        app.opportunity = item
        if not visible_to(actor).filter(pk=app.pk).exists():
            raise Http404
        rule = RULES.get(action)
        if not rule or actor.role not in rule.roles:
            raise PermissionDenied
        if str(app.version) != str(version) or app.status != rule.source:
            raise Conflict(STALE)
        reason = reason.strip() if rule.reason else ""
        if rule.reason and (not reason or len(reason) > 300 or "\x00" in reason):
            raise Conflict("请填写 1 至 300 字的有效原因。")
        problem = blocked_reason(app, action)
        if problem:
            raise Conflict(problem)
        if action == "discard":
            app.answers.all().delete()
            app.submitted_at = None
        app.status = rule.target
        app.version += 1
        app.save(update_fields=["status", "version", "updated_at", "submitted_at"])
        _record(app, actor, rule.source, reason)
        return app


def save_form(actor, pk, data, files=None):
    content = error = None
    if files:
        field_id = FormField.objects.filter(
            opportunity_id=pk, field_type=FormField.FieldType.PDF,
        ).values_list("pk", flat=True).first()
        name = f"field_{field_id}"
        if not field_id or len(files) != 1 or len(files.getlist(name)) != 1:
            raise Conflict("附件字段与当前表单不一致，请刷新后重试。")
        try:
            content = validate_upload(files[name])
        except ValidationError as exc:
            error = exc
    return _save_form(actor, pk, data, files, content, error)


@transaction.atomic
def _save_form(actor, pk, data, files, content, error):
    """Create, edit or submit a draft. Retain C's one-step submit for new forms."""
    student = User.objects.select_for_update().get(pk=actor.pk)
    if not student.is_active or student.is_platform_admin or student.role != STUDENT:
        raise PermissionDenied
    item = get_object_or_404(Opportunity.objects.select_for_update(), pk=pk)
    if not item.is_open or not Opportunity.objects.public().filter(pk=pk).exists():
        raise Http404
    app = active_for(student, item).select_for_update().first()
    if data.get("draft_id") or data.get("version"):
        if (not app or app.status != Status.DRAFT or str(app.pk) != data.get("draft_id")
                or str(app.version) != data.get("version")):
            raise Conflict(STALE)
    elif app:
        if app.status == Status.DRAFT:
            raise Conflict(STALE)
        return app, None, False

    action = data.get("action", "submit")
    if action not in ("save_draft", "submit"):
        raise PermissionDenied
    # Confirmation and cancellation take the same student lock in transition().
    # Check here even for a form opened before the other match was confirmed.
    require_unmatched(student.pk)
    draft = action == "save_draft"
    if (not app or not draft) and occupied(item) >= item.slots:
        raise Conflict(FULL)
    fields = list(item.form_fields.all())
    if not fields:
        raise Conflict("公告未配置申请表单。")
    saved = saved_pdf(app)
    form = DynamicApplicationForm(fields, data, files=files, draft=draft, saved=saved)
    if files and form.pdf_name not in files:
        raise Conflict("附件字段已变化，请刷新后重试。")
    if error:
        form.add_error(form.pdf_name, error)
    if not form.is_valid():
        return app, form, False

    if saved and not form.cleaned_data.get("remove_pdf") and not content:
        if not form.has_pdf:
            raise Conflict("附件字段已变化，请重新查看草稿。")
        content = saved.content
    before = app.status if app else ""
    if app:
        app.version += 1
        app.answers.all().delete()
    else:
        app = Application(student=student, opportunity=item)
    app.status = Status.DRAFT if draft else Status.SUBMITTED
    app.submitted_at = None if draft else timezone.now()
    app.save()
    # Keep bytes out of the normal answer queries, audit log and displayed filename.
    if form.pdf_name:
        form.cleaned_data[form.pdf_name] = "附件.pdf" if content else ""
    ApplicationAnswer.objects.bulk_create([
        ApplicationAnswer(
            application=app, form_field=field, field_label_snapshot=field.label,
            field_type_snapshot=field.field_type, field_order_snapshot=field.position,
            answer_text=form.cleaned_data[f"field_{field.pk}"],
        ) for field in fields
    ])
    if content:
        answer = app.answers.get(field_type_snapshot=FormField.FieldType.PDF)
        ApplicationPDF.objects.create(answer=answer, content=content)
    _record(app, student, before, "学生保存草稿" if draft else "学生提交申请")
    return app, None, True
