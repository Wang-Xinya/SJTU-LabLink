"""D · application state, authorization, audit and seat invariants."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError, connection, connections, transaction
from django.http import Http404
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import AdvisorRegistration, AuditEvent, User
from applications import services
from applications.models import Application, ApplicationEvent
from opportunities.models import FormField, Opportunity
from test_applications import ApplicationFixture


class WorkflowTests(ApplicationFixture, TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.create_user("admin", role=User.Role.ADMIN)
        cls.field = FormField.objects.create(opportunity=cls.opportunity, label="经历", field_type="text")
        cls.apply_url = reverse("apply_to_opportunity", args=[cls.opportunity.pk])
        cls.data = {f"field_{cls.field.pk}": "申请材料仅授权可见"}

    def make(self, state="submitted", **kwargs):
        return Application.objects.create(
            student=kwargs.get("student", self.student), opportunity=kwargs.get("item", self.opportunity),
            status=state,
        )

    def post(self, user, app, action, code=303, reason="", **extra):
        self.client.force_login(user)
        response = self.client.post(reverse("application_transition", args=[app.pk]), {
            "action": action, "version": app.version, "reason": reason, **extra,
        })
        self.assertEqual(response.status_code, code)
        app.refresh_from_db()
        return response

    def test_submit_review_offer_confirm_cancel_and_notifications(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, self.data)
        app = Application.objects.get()
        self.client.force_login(self.advisor)
        inbox = self.client.get(reverse("review_applications"), {"opportunity": self.opportunity.pk})
        self.assertContains(inbox, self.student.username)
        self.assertContains(self.client.get(reverse("application_detail", args=[app.pk])), "申请材料仅授权可见")
        self.post(self.advisor, app, "start_review")
        self.post(self.advisor, app, "accept")
        self.assertEqual(services.occupied(self.opportunity), 1)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("my_applications")), "站内通知")
        self.assertContains(self.client.get(reverse("application_detail", args=[app.pk])), "确认双选")
        self.post(self.student, app, "confirm")
        self.assertEqual(services.occupied(self.opportunity), 1)
        self.post(self.advisor, app, "cancel_match", reason="双方已沟通")
        self.assertEqual((app.version, app.status, services.occupied(self.opportunity)), (5, "cancelled", 0))
        events = list(app.events.all())
        self.assertEqual([e.slot_delta for e in events], [0, 0, 1, 0, -1])
        self.assertEqual([e.recipient for e in events],
                         [self.advisor, self.student, self.student, self.advisor, self.student])
        self.assertEqual([e.from_status for e in events], ["", "submitted", "under_review", "accepted", "confirmed"])

    def test_draft_partial_save_version_and_final_validation(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, {"action": "save_draft"})
        app = Application.objects.get()
        self.assertIsNone(app.submitted_at)
        data = {"draft_id": app.pk, "version": 1}
        self.assertEqual(self.client.post(self.apply_url, data).status_code, 200)
        self.client.post(self.apply_url, {**data, **self.data, "action": "save_draft"})
        self.assertContains(self.client.get(self.apply_url), "申请材料仅授权可见")
        self.assertEqual(self.client.post(self.apply_url, {**data, **self.data}).status_code, 409)
        self.assertEqual(self.client.post(self.apply_url, self.data).status_code, 409)
        self.client.post(self.apply_url, {**data, **self.data, "version": 2})
        app.refresh_from_db()
        self.assertIsNotNone(app.submitted_at)
        self.assertEqual((app.version, app.status, app.answers.count()), (3, "submitted", 1))
        self.assertEqual(list(app.events.values_list("to_status", flat=True)), ["draft", "draft", "submitted"])

    def test_discard_hides_draft_and_reapply_gets_new_id(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, {**self.data, "action": "save_draft"})
        app = Application.objects.get()
        detail = reverse("application_detail", args=[app.pk])
        self.client.force_login(self.advisor)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.post(self.student, app, "discard")
        self.assertFalse(app.answers.exists())
        self.assertFalse(app.events.filter(recipient__isnull=False).exists())
        self.client.force_login(self.advisor)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.apply_url, {**self.data, "draft_id": app.pk, "version": 1}).status_code, 409)
        self.client.post(self.apply_url, self.data)
        self.assertNotEqual(Application.objects.get(status="submitted").pk, app.pk)

    def test_submission_limit_is_per_account(self):
        self.client.force_login(self.student)
        with patch("applications.views.FORM_POST_LIMIT", 1):
            self.assertEqual(self.client.post(self.apply_url, {}).status_code, 200)
            response = self.client.post(self.apply_url, self.data)
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response["Retry-After"], "60")
            self.client.force_login(self.other_student)
            self.assertEqual(self.client.post(self.apply_url, self.data).status_code, 302)
        self.assertEqual(Application.objects.get().student, self.other_student)

    def test_withdraw_then_reapply_preserves_original_record(self):
        app = self.make()
        self.post(self.student, app, "withdraw")
        self.assertEqual(app.status, "withdrawn")
        self.client.post(self.apply_url, self.data)
        self.assertEqual(Application.objects.count(), 2)
        self.assertEqual(app.events.get().to_status, "withdrawn")

    def test_draft_submit_rechecks_remaining_seats(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, {**self.data, "action": "save_draft"})
        draft = Application.objects.get()
        Opportunity.objects.filter(pk=self.opportunity.pk).update(slots=1)
        self.make("accepted", student=self.other_student)
        response = self.client.post(self.apply_url, {**self.data, "draft_id": draft.pk, "version": 1})
        self.assertEqual(response.status_code, 409)
        draft.refresh_from_db()
        self.assertEqual((draft.status, draft.version), ("draft", 1))

    def test_eight_state_whitelist(self):
        # Independent matrix. Roll back each cell, including successful transitions.
        expected = {
            ("draft", "discard"): "cancelled", ("submitted", "withdraw"): "withdrawn",
            ("submitted", "start_review"): "under_review", ("under_review", "accept"): "accepted",
            ("under_review", "reject"): "rejected", ("accepted", "confirm"): "confirmed",
            ("accepted", "cancel_offer"): "cancelled", ("confirmed", "cancel_match"): "cancelled",
        }
        app = self.make()
        for state in Application.Status.values:
            Application.objects.filter(pk=app.pk).update(status=state)
            for action in services.RULES:
                with self.subTest(state=state, action=action), transaction.atomic():
                    actor = self.advisor if action in ("start_review", "accept", "reject") else self.student
                    target = expected.get((state, action))
                    if target:
                        result = services.transition(actor, app.pk, action, 1, "测试原因")
                        self.assertEqual(result.status, target)
                        self.assertEqual(result.events.count(), 1)
                    else:
                        with self.assertRaises((services.Conflict, Http404)):
                            services.transition(actor, app.pk, action, 1, "测试原因")
                        self.assertFalse(app.events.exists())
                    transaction.set_rollback(True)

    def test_only_owner_or_applicant_and_no_admin_override(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, self.data)
        app = Application.objects.get()
        for user, code in [(self.other_student, 404), (self.other_advisor, 404), (self.admin, 403)]:
            self.post(user, app, "start_review", code)
            resp = self.client.get(reverse("application_detail", args=[app.pk]))
            self.assertNotContains(resp, "申请材料仅授权可见", status_code=code)
        self.assertEqual(AuditEvent.objects.filter(action="application_denied").count(), 6)
        self.assertEqual((app.version, app.events.count()), (1, 1))
        self.client.force_login(self.other_advisor)
        self.assertNotContains(self.client.get(reverse("review_applications")), self.student.username)
        self.assertEqual(self.client.get(reverse("review_applications"), {"opportunity": self.opportunity.pk}).status_code, 404)

    def test_forged_action_role_and_target_are_not_trusted(self):
        app = self.make()
        self.post(self.student, app, "start_review", 403, role="advisor", status="accepted")
        self.post(self.advisor, app, "withdraw", 403)
        self.post(self.advisor, app, "set_status", 403)
        self.post(self.advisor, app, "start_review", status="confirmed", student=self.other_student.pk)
        self.assertEqual((app.status, app.student), ("under_review", self.student))
        self.post(self.student, app, "withdraw", 409)

    def test_inactive_or_reassigned_actor_is_rechecked(self):
        app = self.make()
        User.objects.filter(pk=self.advisor.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            services.transition(self.advisor, app.pk, "start_review", 1)
        self.assertFalse(app.events.exists())

    def test_csrf_get_and_version_guards(self):
        app = self.make()
        url = reverse("application_transition", args=[app.pk])
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.advisor)
        self.assertEqual(strict.get(url).status_code, 405)
        self.assertEqual(strict.post(url, {"action": "start_review", "version": 1}).status_code, 403)
        self.post(self.advisor, app, "start_review", 409, version="")
        self.post(self.advisor, app, "start_review")
        self.post(self.advisor, app, "accept", 409, version=1)
        self.assertEqual((app.version, app.events.count(), app.status), (2, 1, "under_review"))

    def test_reasons_required_trimmed_and_escaped(self):
        app = self.make("under_review")
        for reason in ["  ", "长" * 301]:
            self.post(self.advisor, app, "reject", 409, reason)
        self.post(self.advisor, app, "reject", reason=" <script>bad</script> ")
        self.assertEqual(app.events.get().note, "<script>bad</script>")
        self.client.force_login(self.student)
        detail = self.client.get(reverse("application_detail", args=[app.pk]))
        self.assertContains(detail, "&lt;script&gt;bad&lt;/script&gt;")
        self.assertNotContains(detail, "<script>bad</script>")

    def test_cancel_once_then_reapply(self):
        app = self.make("accepted")
        self.post(self.student, app, "cancel_offer", 409)
        self.post(self.advisor, app, "cancel_offer", reason="已沟通")
        self.post(self.student, app, "cancel_offer", 409, "再次取消", version=1)
        self.assertEqual(app.events.count(), 1)
        self.assertEqual(services.occupied(self.opportunity), 0)
        self.client.post(self.apply_url, self.data)
        self.assertEqual(Application.objects.count(), 2)

    def test_expiry_and_closure_allow_existing_offer_only(self):
        app = self.make("accepted")
        second = self.make("under_review", student=self.other_student)
        self.opportunity.deadline = timezone.now() - timedelta(seconds=1)
        self.opportunity.save()
        self.post(self.advisor, second, "accept", 409)
        self.post(self.student, app, "confirm")
        self.post(self.student, app, "cancel_match", 409, "取消")
        self.opportunity.status = "closed"
        self.opportunity.save()
        self.post(self.advisor, app, "cancel_match", 409, "取消")
        self.post(self.advisor, second, "reject", reason="已截止")

    def test_archived_offer_cannot_confirm_but_can_release(self):
        app = self.make("accepted")
        self.client.force_login(self.admin)
        url = reverse("opportunity_takedown", args=[self.opportunity.pk])
        self.assertContains(self.client.get(url), "仍有 1 份拟接收")
        self.assertEqual(self.client.post(url, {"reason": "内容需核实"}).status_code, 302)
        self.post(self.student, app, "confirm", 409)
        self.post(self.student, app, "cancel_offer", reason="公告已下架")
        self.assertEqual(services.occupied(self.opportunity), 0)

    def test_last_seat_prevents_new_forms_and_offers(self):
        Opportunity.objects.filter(pk=self.opportunity.pk).update(slots=1)
        self.make("accepted")
        self.client.force_login(self.other_student)
        for action in ["save_draft", "submit"]:
            self.assertEqual(self.client.post(self.apply_url, {**self.data, "action": action}).status_code, 409)
        app = self.make("under_review", student=self.other_student)
        self.post(self.advisor, app, "accept", 409)
        self.assertEqual((app.status, app.version), ("under_review", 1))

    def test_capacity_edit_checks_both_states_and_logs_changes(self):
        self.make("accepted")
        self.make("confirmed", student=self.other_student)
        self.client.force_login(self.advisor)
        url = reverse("opportunity_edit", args=[self.opportunity.pk])
        data = {"title": "课题", "direction": "方向", "requirements": "说明",
                "deadline": timezone.localtime(self.opportunity.deadline).strftime("%Y-%m-%dT%H:%M")}
        self.assertContains(self.client.post(url, {**data, "slots": 1}), "已有 2 席")
        self.assertEqual(self.client.post(url, {**data, "slots": 2}).status_code, 302)
        self.assertEqual(AuditEvent.objects.get(action="slot_changed").changes, {"before": 3, "after": 2})
        self.assertContains(self.client.get(reverse("workspace")), "1 / 1 / 2")

    def test_unique_confirmation_and_active_pair_in_database(self):
        self.make("confirmed")
        for item in [self.opportunity, self.other_opportunity]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.make("submitted" if item == self.opportunity else "confirmed", item=item)

    def test_mysql_uses_innodb_and_read_committed(self):
        self.assertEqual(connection.vendor, "mysql")
        with connection.cursor() as cursor:
            cursor.execute("SELECT @@transaction_isolation, @@character_set_connection")
            self.assertEqual(cursor.fetchone(), ("READ-COMMITTED", "utf8mb4"))
            cursor.execute(
                "SELECT engine FROM information_schema.tables WHERE table_schema=DATABASE() "
                "AND table_name IN ('applications_application', 'opportunities_opportunity', "
                "'applications_applicationevent', 'accounts_user')"
            )
            self.assertEqual([row[0] for row in cursor], ["InnoDB"] * 4)

    def test_mysql_pending_name_unique_until_review(self):
        registration = AdvisorRegistration.objects.create(username="ReviewMe", profile_data={})
        with self.assertRaises(IntegrityError), transaction.atomic():
            AdvisorRegistration.objects.create(username="reviewme", profile_data={})
        registration.status = "rejected"
        registration.save(update_fields=["status"])
        AdvisorRegistration.objects.create(username="reviewme", profile_data={})

    def test_mysql_retains_multiple_terminal_rows_and_one_active(self):
        for state in ("cancelled", "withdrawn", "rejected", "cancelled"):
            self.make(state)
        active = self.make("draft")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make("submitted")
        active.refresh_from_db()
        self.assertEqual((active.active_key, active.confirmed_key), (1, None))
        self.assertEqual(Application.objects.filter(active_key__isnull=True).count(), 4)

    def test_event_failure_rolls_back_status_seat_notice_and_version(self):
        app = self.make("under_review")
        with patch.object(ApplicationEvent.objects, "create", side_effect=DatabaseError("private database details")):
            response = self.post(self.advisor, app, "accept", 503)
        self.assertNotContains(response, "private database details", status_code=503)
        self.assertEqual((app.status, app.version, app.events.count()), ("under_review", 1, 0))
        self.assertEqual(services.occupied(self.opportunity), 0)

    def test_audit_search_read_only_and_no_answers(self):
        self.client.force_login(self.student)
        self.client.post(self.apply_url, self.data)
        app = Application.objects.get()
        self.post(self.advisor, app, "start_review")
        self.post(self.advisor, app, "reject", reason="方向不一致")
        url = reverse("application_audit")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        result = self.client.get(url, {"application": app.pk, "actor": self.advisor.username, "status": "rejected"})
        self.assertContains(result, "审核中 → 未通过")
        self.assertContains(result, "方向不一致")
        self.assertNotContains(result, "申请材料仅授权可见")
        self.assertEqual(result.context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertIn("no-store", result["Cache-Control"])


class RaceTests(ApplicationFixture, TransactionTestCase):
    """Two authenticated clients, two connections, one synchronized POST each."""

    def setUp(self):
        self.setUpTestData()
        self.opportunity.slots = 1
        self.opportunity.save()

    def race(self, *requests, success=303):
        gate = Barrier(2, timeout=10)
        clients = []
        for user, url, data in requests:
            client = Client()
            client.force_login(user)
            clients.append((client, url, data))

        def send(spec):
            client, url, data = spec
            try:
                gate.wait()
                return client.post(url, data).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(send, clients)), [success, 409])

    def action(self, user, app, name):
        return user, reverse("application_transition", args=[app.pk]), {
            "action": name, "version": app.version, "reason": "双方协商",
        }

    def test_last_seat(self):
        apps = [Application.objects.create(student=user, opportunity=self.opportunity, status="under_review")
                for user in (self.student, self.other_student)]
        self.race(*(self.action(self.advisor, app, "accept") for app in apps))
        self.assertEqual(services.occupied(self.opportunity), 1)
        self.assertEqual(Application.objects.filter(status="under_review", version=1).count(), 1)
        self.assertEqual(ApplicationEvent.objects.get().slot_delta, 1)

    def test_same_student_two_offers(self):
        apps = [Application.objects.create(student=self.student, opportunity=item, status="accepted")
                for item in (self.opportunity, self.other_opportunity)]
        self.race(*(self.action(self.student, app, "confirm") for app in apps))
        self.assertEqual(Application.objects.filter(status="confirmed").count(), 1)
        self.assertEqual(Application.objects.filter(status="accepted").count(), 1)
        self.assertEqual(ApplicationEvent.objects.get().slot_delta, 0)

    def test_cancel_versus_confirm(self):
        app = Application.objects.create(student=self.student, opportunity=self.opportunity, status="accepted")
        self.race(self.action(self.advisor, app, "cancel_offer"), self.action(self.student, app, "confirm"))
        app.refresh_from_db()
        self.assertEqual(app.version, 2)
        self.assertEqual(services.occupied(self.opportunity), 1 + app.events.get().slot_delta)

    def test_double_cancel(self):
        app = Application.objects.create(student=self.student, opportunity=self.opportunity, status="confirmed")
        self.race(*(self.action(user, app, "cancel_match") for user in (self.student, self.advisor)))
        self.assertEqual(app.events.get().slot_delta, -1)
        self.assertEqual(services.occupied(self.opportunity), 0)

    def test_new_draft_after_discard(self):
        FormField.objects.create(opportunity=self.opportunity, label="经历", field_type="text")
        url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        data = {"action": "save_draft"}
        old, _, _ = services.save_form(self.student, self.opportunity.pk, data)
        services.transition(self.student, old.pk, "discard", 1)
        self.race(*[(self.student, url, data)] * 2, success=302)
        old.refresh_from_db()
        self.assertEqual(old.status, "cancelled")
        self.assertNotEqual(old.pk, Application.objects.get(status="draft").pk)
        self.assertEqual(services.occupied(self.opportunity), 0)
