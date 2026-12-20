from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import AdvisorRegistration, AuditEvent, User
from labs.models import Lab
from opportunities.models import Opportunity
from test_lablink import LabLinkFixture, PASSWORD


class RegistrationAndSharingTests(LabLinkFixture, TestCase):
    def setUp(self):
        cache.clear()

    def registration_data(self, mode="existing", **overrides):
        data = {
            "username": "applicant", "password1": PASSWORD, "password2": PASSWORD,
            "mode": mode, "lab": self.lab.pk if mode == "existing" else "",
            "profile-name": "联合导师", "profile-department": "电子信息",
            "profile-direction": "视觉", "profile-bio": "<script>draft</script>",
            "profile-public_email": "public@example.com",
        }
        if mode == "new":
            data.update({
                "new_lab-name": "新建实验室", "new_lab-department": "电子信息",
                "new_lab-direction": "视觉", "new_lab-description": "实验室简介",
            })
        return {**data, **overrides}

    def submit(self, mode="existing", **data):
        response = self.client.post(reverse("register_advisor"), self.registration_data(mode, **data))
        self.assertRedirects(response, reverse("register_advisor") + "?submitted=1")
        return AdvisorRegistration.objects.get(username=data.get("username", "applicant"), status="pending")

    def review(self, application, decision="approve"):
        self.client.force_login(self.admin)
        url = reverse("advisor_review", args=[application.pk])
        self.assertRedirects(self.client.post(url, {"decision": decision}), reverse("advisor_registrations"))
        application.refresh_from_db()
        return url

    def test_student_registers_immediately_from_role_choice(self):
        response = self.client.get(reverse("register"))
        self.assertContains(response, reverse("register_advisor"))
        response = self.client.post(reverse("register"), {
            "username": "new_student", "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("login"))
        self.assertEqual(User.objects.get(username="new_student").role, User.Role.STUDENT)
        self.assertFalse(AdvisorRegistration.objects.exists())

    def test_advisor_submission_returns_to_registration_with_success_notice_and_no_recruiting_field(self):
        response = self.client.post(reverse("register_advisor"), self.registration_data("new"))
        self.assertRedirects(response, reverse("register_advisor") + "?submitted=1")
        response = self.client.get(response.url)
        self.assertContains(response, "导师注册申请已成功提交")
        self.assertContains(response, "等待管理员审核")
        self.assertNotContains(response, "正在招生")
        self.assertEqual(AdvisorRegistration.objects.filter(status="pending").count(), 1)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("advisor_registrations")), "applicant")

    def test_admin_cannot_bypass_advisor_registration_review(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("account_edit", args=[self.student.pk]), {
            "role": "advisor", "is_active": "on",
        })
        self.assertContains(response, "导师账号须通过导师注册审核创建。")
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, User.Role.STUDENT)

    def test_existing_lab_membership_requires_approval_and_is_shared(self):
        application = self.submit()
        self.assertTrue(application.password_hash.startswith("pbkdf2_sha256$"))
        self.assertFalse(User.objects.filter(username="applicant").exists())
        self.assertNotContains(self.client.get(reverse("advisor_list")), "联合导师")
        self.assertContains(self.client.post(reverse("login"), {
            "username": "applicant", "password": PASSWORD,
        }), "登录失败")
        self.client.force_login(self.student)
        url = reverse("advisor_review", args=[application.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {"decision": "approve"}).status_code, 403)
        self.client.force_login(self.admin)
        review = self.client.get(url)
        self.assertNotContains(review, "招生状态")
        self.assertNotContains(review, "正在招生")
        self.assertContains(review, "&lt;script&gt;")
        self.assertNotContains(review, application.password_hash)
        self.assertNotContains(review, PASSWORD)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        self.assertEqual(strict.post(url, {"decision": "approve"}).status_code, 403)
        self.review(application)
        self.assertEqual(application.status, AdvisorRegistration.Status.APPROVED)
        self.assertEqual(application.password_hash, "")
        advisor = User.objects.get(username="applicant")
        self.assertEqual(advisor.lab_id, self.lab.pk)
        self.assertEqual(advisor.role, User.Role.ADVISOR)
        self.assertTrue(advisor.check_password(PASSWORD))
        self.assertRedirects(self.client.post(url, {"decision": "approve"}), reverse("advisor_registrations"))
        self.assertEqual(AuditEvent.objects.filter(action="advisor_approved").count(), 1)
        public_lab = reverse("lab_detail", args=[self.lab.pk])
        overview = self.client.get(public_lab)
        self.assertContains(overview, "联合导师")
        self.assertContains(overview, "陈导师")
        self.assertEqual([lab.pk for lab in self.client.get(reverse("lab_list")).context["object_list"]].count(self.lab.pk), 1)

        self.client.logout()
        self.assertRedirects(self.client.post(reverse("login"), {
            "username": "applicant", "password": PASSWORD,
        }), reverse("home"))
        self.assertContains(self.client.get(reverse("home")), 'aria-label="当前登录用户名">applicant')
        update = {
            "name": "共享实验室", "department": "电子信息", "direction": "视觉", "description": "更新",
            "id": self.other_lab.pk, "lab": self.other_lab.pk,
        }
        self.assertRedirects(self.client.post(reverse("lab_edit"), update), public_lab)
        self.other_lab.refresh_from_db()
        self.assertEqual(self.other_lab.name, "另一个实验室")
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("lab_edit")), "共享实验室")
        self.client.force_login(self.admin)
        self.client.post(reverse("account_edit", args=[self.owner.pk]), {"role": "advisor"})
        overview = self.client.get(public_lab)
        self.assertContains(overview, "联合导师")
        self.assertNotContains(overview, "陈导师")

    def test_new_lab_and_user_appear_only_after_approval(self):
        response = self.client.get(reverse("register_advisor"))
        self.assertContains(response, "现有实验室")
        self.assertContains(response, "创建实验室")
        application = self.submit("new")
        self.assertIsNone(application.lab_id)
        self.assertNotIn("is_recruiting", application.new_lab_data)
        application.new_lab_data["is_recruiting"] = False
        application.save(update_fields=["new_lab_data"])
        self.client.force_login(self.admin)
        review = self.client.get(reverse("advisor_review", args=[application.pk]))
        self.assertNotContains(review, "招生状态")
        self.assertNotContains(review, "暂不招生")
        self.assertFalse(Lab.objects.filter(name="新建实验室").exists())
        self.assertFalse(User.objects.filter(username="applicant").exists())
        self.review(application)
        advisor = User.objects.get(username="applicant")
        self.assertEqual(advisor.lab.name, "新建实验室")
        self.assertEqual(advisor.advisor_profile.name, "联合导师")
        self.assertContains(self.client.get(reverse("lab_detail", args=[advisor.lab_id])), "联合导师")

    def test_rejection_removes_hash_and_releases_username(self):
        application = self.submit("new")
        self.review(application, "reject")
        self.assertEqual(application.status, AdvisorRegistration.Status.REJECTED)
        self.assertEqual(application.password_hash, "")
        self.assertFalse(User.objects.filter(username="applicant").exists())
        self.assertFalse(Lab.objects.filter(name="新建实验室").exists())
        self.client.logout()
        self.assertNotEqual(self.submit("new").pk, application.pk)

    def test_registration_requires_profile_and_valid_lab_and_reserves_username(self):
        post = reverse("register_advisor")
        invalid = self.client.post(post, self.registration_data(**{"profile-name": "", "lab": ""}))
        self.assertIn("name", invalid.context["profile_form"].errors)
        self.assertIn("lab", invalid.context["lab_selection"].errors)
        invalid = self.client.post(post, self.registration_data("new", **{"new_lab-name": ""}))
        self.assertIn("name", invalid.context["lab_form"].errors)
        self.assertFalse(AdvisorRegistration.objects.exists())
        self.submit()
        duplicate = self.client.post(reverse("register"), {
            "username": "APPLICANT", "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertIn("username", duplicate.context["form"].errors)
        self.assertFalse(User.objects.filter(username__iexact="applicant").exists())

    def test_byline_search_and_owner_deletion(self):
        self.assertContains(self.client.get(reverse("opportunity_list"), {"q": "陈导师"}), self.item.title)
        response = self.client.get(reverse("opportunity_detail", args=[self.item.pk]))
        self.assertLess(response.content.index("陈导师".encode()), response.content.index(self.lab.name.encode()))
        url = reverse("opportunity_delete", args=[self.item.pk])
        self.other.lab = self.lab
        self.other.save(update_fields=["lab"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(url).status_code, 403)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertContains(strict.get(url), "确认删除")
        self.assertTrue(Opportunity.objects.filter(pk=self.item.pk).exists())
        self.assertEqual(strict.post(url).status_code, 403)
        self.assertRedirects(strict.post(url, {
            "csrfmiddlewaretoken": strict.cookies["csrftoken"].value,
        }), reverse("workspace"))
        self.assertFalse(Opportunity.objects.filter(pk=self.item.pk).exists())
        self.assertEqual(self.client.get(reverse("opportunity_detail", args=[self.item.pk])).status_code, 404)
        self.assertTrue(AuditEvent.objects.filter(action="opportunity_deleted", actor=self.owner).exists())
