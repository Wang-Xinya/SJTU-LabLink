from datetime import timedelta

from django.contrib.auth import SESSION_KEY
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuditEvent, User
from labs.models import AdvisorProfile, Lab
from opportunities.models import Opportunity


PASSWORD = "Grapefruit-shelf-93"
NEW_PASSWORD = "Bamboo-sunset-472"


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_registration_uses_hash_and_ignores_privileged_fields(self):
        response = self.client.post(reverse("register"), {
            "username": "newstudent", "password1": PASSWORD, "password2": PASSWORD,
            "role": "admin", "is_staff": "on", "is_superuser": "on",
        })
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(username="newstudent")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertFalse(user.is_superuser or user.is_staff)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(AuditEvent.objects.filter(changes__icontains=PASSWORD).exists())

    def test_weak_password_is_rejected(self):
        response = self.client.post(reverse("register"), {
            "username": "weak", "password1": "123456", "password2": "123456",
        })
        self.assertTrue(response.context["form"].errors.get("password2"))
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_uniform_login_failure(self):
        User.objects.create_user("active", password=PASSWORD)
        User.objects.create_user("disabled", password=PASSWORD, is_active=False)
        for username, password in [("missing", PASSWORD), ("active", "incorrect"), ("disabled", PASSWORD)]:
            with self.subTest(username=username):
                response = self.client.post(reverse("login"), {"username": username, "password": password})
                self.assertContains(response, "登录失败，请检查用户名和密码。")
                self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(AuditEvent.objects.filter(action="login_failed", actor__isnull=True).count(), 3)

    def test_csrf_session_rotation_and_safe_redirect(self):
        user = User.objects.create_user("student", password=PASSWORD)
        client = Client(enforce_csrf_checks=True)
        credentials = {"username": user.username, "password": PASSWORD, "next": "https://example.com/"}
        session = client.session
        session["probe"] = True
        session.save()
        old_key = session.session_key
        self.assertEqual(client.post(reverse("login"), credentials).status_code, 403)
        self.assertEqual(AuditEvent.objects.count(), 0)
        client.get(reverse("login"))
        credentials["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(reverse("login"), credentials), reverse("home"))
        self.assertNotEqual(client.session.session_key, old_key)
        self.assertTrue(client.session["probe"])
        self.assertEqual(client.get(reverse("logout")).status_code, 405)
        self.assertEqual(client.post(reverse("logout")).status_code, 403)
        self.assertRedirects(client.post(reverse("logout"), {
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }), reverse("home"))
        self.assertNotIn(SESSION_KEY, client.session)

    def test_password_change_revokes_other_sessions(self):
        user = User.objects.create_user("student", password=PASSWORD)
        self.client.force_login(user)
        other = Client()
        other.force_login(user)
        response = self.client.post(reverse("password_change"), {
            "old_password": "wrong", "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD,
        })
        self.assertTrue(response.context["form"].errors.get("old_password"))
        response = self.client.post(reverse("password_change"), {
            "old_password": PASSWORD, "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD,
        })
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 200)
        self.assertEqual(other.get(reverse("password_change")).status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password(NEW_PASSWORD))

    def test_login_rate_limit(self):
        for _ in range(20):
            self.assertEqual(self.client.post(reverse("login"), {"username": "probe", "password": "wrong"}).status_code, 200)
        response = self.client.post(reverse("login"), {"username": "probe", "password": "wrong"})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "300")
        self.assertEqual(AuditEvent.objects.filter(action="login_limited").count(), 1)

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=True, CSRF_COOKIE_SECURE=True)
    def test_production_redirect_and_secure_cookie(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 301)
        response = self.client.get(reverse("login"), secure=True)
        self.assertTrue(response.cookies["csrftoken"]["secure"])
        self.assertEqual(response["X-Frame-Options"], "DENY")


class LabLinkFixture:
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user("student")
        cls.admin = User.objects.create_superuser("operator", password=PASSWORD)
        cls.owner = User.objects.create_user("owner", role=User.Role.ADVISOR)
        cls.other = User.objects.create_user("another", role=User.Role.ADVISOR)
        cls.profile = AdvisorProfile.objects.create(
            owner=cls.owner, name="陈导师", department="电子信息", direction="人工智能", bio="公开简介",
        )
        cls.lab = Lab.objects.create(
            name="智能实验室", department="电子信息", direction="人工智能", description="公开简介",
        )
        cls.other_lab = Lab.objects.create(
            name="另一个实验室", department="软件", direction="系统", description="公开简介",
        )
        cls.owner.lab = cls.lab
        cls.owner.save(update_fields=["lab"])
        cls.other.lab = cls.other_lab
        cls.other.save(update_fields=["lab"])
        now = timezone.now()
        cls.item = Opportunity.objects.create(
            owner=cls.owner, lab=cls.lab, title="视觉研究助手", direction="人工智能",
            slots=3, requirements="研究 Python。<script>alert(1)</script>", deadline=now + timedelta(days=2),
            status=Opportunity.Status.PUBLISHED, published_at=now,
        )
        cls.draft = Opportunity.objects.create(
            owner=cls.owner, lab=cls.lab, title="私有草稿", direction="人工智能",
            slots=2, requirements="公开前保密", deadline=now + timedelta(days=2),
        )


class LabLinkTests(LabLinkFixture, TestCase):
    def test_site_pages_and_styles(self):
        for page, args in [
            ("home", ()), ("opportunity_list", ()), ("opportunity_detail", (self.item.pk,)),
            ("advisor_list", ()), ("advisor_detail", (self.profile.pk,)), ("lab_list", ()),
            ("lab_detail", (self.lab.pk,)), ("login", ()), ("register", ()),
        ]:
            with self.subTest(page=page):
                response = self.client.get(reverse(page, args=args))
                self.assertContains(response, 'href="/static/site.css"')
                self.assertContains(response, 'lang="zh-CN"')

    def test_search_filters_and_escaping(self):
        listing = reverse("opportunity_list")
        response = self.client.get(listing, {"q": "Python", "direction": "人工智能", "state": "open"})
        self.assertContains(response, "视觉研究助手")
        self.assertNotContains(response, "私有草稿")
        self.assertNotContains(self.client.get(listing, {"direction": "硬件"}), "视觉研究助手")
        self.assertNotContains(self.client.get(listing, {"state": "ended"}), "视觉研究助手")
        self.assertTrue(self.client.get(listing, {"q": "x" * 101}).context["search"].errors)
        self.assertEqual(self.client.get(reverse("opportunity_detail", args=[self.draft.pk])).status_code, 404)
        response = self.client.get(reverse("opportunity_detail", args=[self.item.pk]))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_closed_and_expired_are_not_open(self):
        listing = reverse("opportunity_list")
        for status, deadline in [
            ("closed", timezone.now() + timedelta(days=1)),
            ("published", timezone.now() - timedelta(seconds=1)),
        ]:
            with self.subTest(status=status, deadline=deadline):
                Opportunity.objects.filter(pk=self.item.pk).update(status=status, deadline=deadline)
                self.assertNotContains(self.client.get(listing, {"state": "open"}), self.item.title)
                self.assertContains(self.client.get(listing, {"state": "ended"}), self.item.title)
                self.assertNotContains(self.client.get(reverse("home")), self.item.title)

    def test_role_permissions(self):
        pages = [
            ("workspace", ()), ("advisor_edit", ()), ("lab_edit", ()), ("account_list", ()),
            ("audit_list", ()), ("moderation", ()), ("account_edit", (self.owner.pk,)),
            ("opportunity_create", ()), ("opportunity_edit", (self.item.pk,)),
            ("opportunity_preview", (self.draft.pk,)), ("opportunity_takedown", (self.item.pk,)),
        ]
        for role, expected in [(None, 302), (self.student, 403)]:
            if role:
                self.client.force_login(role)
            for page, args in pages:
                with self.subTest(role=role, page=page):
                    self.assertEqual(self.client.get(reverse(page, args=args)).status_code, expected)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("workspace")).status_code, 403)

    def test_object_permissions_and_profile_ownership(self):
        self.client.force_login(self.other)
        for name, pk in [
            ("opportunity_preview", self.draft.pk), ("opportunity_edit", self.draft.pk),
            ("opportunity_edit", self.item.pk),
        ]:
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("opportunity_edit", args=[self.item.pk]), {"title": "changed"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("opportunity_transition", args=[self.item.pk, "close"])).status_code, 404)
        response = self.client.post(reverse("lab_edit"), {
            "name": "我的实验室", "department": "软件", "direction": "系统", "description": "更新",
            "owner": self.owner.pk, "id": self.lab.pk,
        })
        self.assertRedirects(response, reverse("lab_detail", args=[self.other_lab.pk]))
        self.lab.refresh_from_db()
        self.assertEqual(self.lab.name, "智能实验室")

    def test_draft_publish_edit_close_and_takedown(self):
        self.client.force_login(self.owner)
        draft_data = {
            "title": "新公告", "direction": "人工智能", "slots": 0, "requirements": "要求",
            "deadline": timezone.localtime(timezone.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "owner": self.other.pk, "lab": self.other_lab.pk, "status": "published",
        }
        self.assertTrue(self.client.post(reverse("opportunity_create"), draft_data).context["form"].errors.get("slots"))
        draft_data["slots"] = 2
        response = self.client.post(reverse("opportunity_create"), draft_data)
        item = Opportunity.objects.get(title="新公告")
        self.assertEqual((item.owner_id, item.lab_id, item.status), (self.owner.pk, self.lab.pk, "draft"))
        self.assertRedirects(response, reverse("opportunity_preview", args=[item.pk]))
        public = reverse("opportunity_detail", args=[item.pk])
        self.assertEqual(self.client.get(public).status_code, 404)
        publish = reverse("opportunity_transition", args=[item.pk, "publish"])
        self.assertEqual(self.client.get(publish).status_code, 405)
        self.assertRedirects(self.client.post(publish), reverse("workspace"))
        self.assertContains(self.client.get(public), "新公告")
        self.assertEqual(self.client.post(reverse("opportunity_edit", args=[item.pk]), {**draft_data, "title": "更新公告"}).status_code, 302)
        self.assertContains(self.client.get(public), "更新公告")
        self.assertRedirects(self.client.post(reverse("opportunity_transition", args=[item.pk, "close"])), reverse("workspace"))
        self.assertContains(self.client.get(public), "未开放")
        self.client.force_login(self.admin)
        route = reverse("opportunity_takedown", args=[item.pk])
        self.assertContains(self.client.get(route), "更新公告")
        self.assertContains(self.client.post(route, {"reason": " "}), "下架原因")
        item.refresh_from_db()
        self.assertEqual(item.status, "closed")
        self.assertRedirects(self.client.post(route, {"reason": "信息需要复核"}), reverse("moderation"))
        self.assertEqual(self.client.get(public).status_code, 404)
        self.assertContains(self.client.get(reverse("audit_list")), "信息需要复核")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(publish).status_code, 403)
        self.assertEqual(self.client.get(reverse("opportunity_edit", args=[item.pk])).status_code, 403)

    def test_expired_draft_cannot_publish(self):
        Opportunity.objects.filter(pk=self.draft.pk).update(deadline=timezone.now() - timedelta(seconds=1))
        self.client.force_login(self.owner)
        route = reverse("opportunity_transition", args=[self.draft.pk, "publish"])
        self.assertRedirects(self.client.post(route), reverse("opportunity_edit", args=[self.draft.pk]))
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "draft")

    def test_new_advisor_sets_up_public_pages_before_publishing(self):
        newcomer = User.objects.create_user("new_advisor", role=User.Role.ADVISOR)
        self.client.force_login(newcomer)
        self.assertRedirects(self.client.get(reverse("opportunity_create")), reverse("lab_edit"))
        common = {"department": "院系", "direction": "系统", "public_email": "example@example.com"}
        response = self.client.post(reverse("lab_edit"), {
            **common, "name": "课题组", "description": "课题组简介",
        })
        newcomer.refresh_from_db()
        lab = newcomer.lab
        self.assertRedirects(response, reverse("lab_detail", args=[lab.pk]))
        item = Opportunity.objects.create(
            owner=newcomer, lab=lab, title="课题", direction="系统", slots=2,
            requirements="要求", deadline=timezone.now() + timedelta(days=2),
        )
        route = reverse("opportunity_transition", args=[item.pk, "publish"])
        self.assertRedirects(self.client.post(route), reverse("advisor_edit"))
        response = self.client.post(reverse("advisor_edit"), {
            **common, "name": "新导师", "bio": "导师简介", "owner": self.owner.pk,
        })
        profile = AdvisorProfile.objects.get(owner=newcomer)
        self.assertRedirects(response, reverse("advisor_detail", args=[profile.pk]))
        self.assertRedirects(self.client.post(route), reverse("workspace"))
        self.assertContains(self.client.get(reverse("opportunity_detail", args=[item.pk])), "新导师")

    def test_admin_changes_role_and_status_revoking_sessions(self):
        other_client = Client()
        other_client.force_login(self.owner)
        self.client.force_login(self.admin)
        route = reverse("account_edit", args=[self.owner.pk])
        self.assertContains(self.client.get(reverse("account_list")), "owner")
        self.assertEqual(self.client.post(route, {"role": "admin", "is_active": "on"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("account_edit", args=[self.admin.pk])).status_code, 404)
        self.assertRedirects(self.client.post(route, {"role": "advisor"}), reverse("account_list"))
        public_urls = [
            reverse("advisor_detail", args=[self.profile.pk]), reverse("lab_detail", args=[self.lab.pk]),
            reverse("opportunity_detail", args=[self.item.pk]),
        ]
        for url in public_urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertRedirects(self.client.post(route, {"role": "student", "is_active": "on"}), reverse("account_list"))
        self.assertEqual(other_client.get(reverse("workspace")).status_code, 302)
        for url in public_urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertRedirects(self.client.post(route, {"role": "advisor", "is_active": "on"}), reverse("account_list"))
        for url in public_urls:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_privileged_mutations_require_csrf(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        for name, args in [
            ("advisor_edit", []), ("lab_edit", []), ("opportunity_create", []),
            ("opportunity_transition", [self.item.pk, "close"]),
        ]:
            self.assertEqual(strict.post(reverse(name, args=args)).status_code, 403)
        strict.force_login(self.admin)
        for name, pk in [("account_edit", self.owner.pk), ("opportunity_takedown", self.item.pk)]:
            self.assertEqual(strict.post(reverse(name, args=[pk])).status_code, 403)

    def test_pagination_preserves_filters(self):
        Opportunity.objects.bulk_create([
            Opportunity(
                owner=self.owner, lab=self.lab, title=f"视觉研究 {i}", direction="人工智能",
                slots=1, requirements="说明", status="published", published_at=timezone.now(),
                deadline=timezone.now() + timedelta(days=1),
            )
            for i in range(19)
        ])
        url = reverse("opportunity_list")
        filters = {"q": "视觉", "state": "open"}
        first = self.client.get(url, filters)
        self.assertContains(first, "state=open&amp;page=2")
        self.assertEqual(len(first.context["object_list"]), 12)
        second = self.client.get(url, {**filters, "page": 2})
        self.assertEqual(len(second.context["object_list"]), 8)
        self.assertFalse(set(first.context["object_list"]) & set(second.context["object_list"]))
