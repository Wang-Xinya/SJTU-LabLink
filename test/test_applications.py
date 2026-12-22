from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from applications.models import Application, ApplicationAnswer, ApplicationEvent
from labs.models import AdvisorProfile, Lab
from opportunities.models import FormField, Opportunity


PASSWORD = "Grapefruit-shelf-93"


class ApplicationFixture:
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user("student_apply", password=PASSWORD)
        cls.other_student = User.objects.create_user("student_other", password=PASSWORD)
        cls.advisor = User.objects.create_user("advisor_apply", password=PASSWORD, role=User.Role.ADVISOR)
        cls.other_advisor = User.objects.create_user("advisor_other", password=PASSWORD, role=User.Role.ADVISOR)
        cls.lab = Lab.objects.create(
            name="智能实验室", department="电子信息", direction="人工智能", description="实验室简介",
        )
        cls.other_lab = Lab.objects.create(
            name="系统实验室", department="软件学院", direction="系统", description="另一个实验室",
        )
        cls.advisor.lab = cls.lab
        cls.advisor.save(update_fields=["lab"])
        cls.other_advisor.lab = cls.other_lab
        cls.other_advisor.save(update_fields=["lab"])
        AdvisorProfile.objects.create(
            owner=cls.advisor, name="陈导师", department="电子信息", direction="人工智能", bio="导师简介",
        )
        AdvisorProfile.objects.create(
            owner=cls.other_advisor, name="李导师", department="软件学院", direction="系统", bio="导师简介",
        )
        cls.opportunity = Opportunity.objects.create(
            owner=cls.advisor, lab=cls.lab, title="视觉研究助手", direction="计算机视觉",
            slots=3, requirements="欢迎对视觉研究感兴趣的同学。",
            deadline=timezone.now() + timedelta(days=5), status=Opportunity.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        cls.other_opportunity = Opportunity.objects.create(
            owner=cls.other_advisor, lab=cls.other_lab, title="系统研究助手", direction="系统",
            slots=2, requirements="系统方向招募。", deadline=timezone.now() + timedelta(days=5),
            status=Opportunity.Status.PUBLISHED, published_at=timezone.now(),
        )

    def add_standard_fields(self):
        text = FormField.objects.create(
            opportunity=self.opportunity, label="研究经历", field_type=FormField.FieldType.TEXT,
            required=True, position=0,
        )
        textarea = FormField.objects.create(
            opportunity=self.opportunity, label="申请理由", field_type=FormField.FieldType.TEXTAREA,
            required=True, position=1,
        )
        choice = FormField.objects.create(
            opportunity=self.opportunity, label="研究方向偏好", field_type=FormField.FieldType.SINGLE_CHOICE,
            required=True, options=["计算机视觉", "自然语言处理", "机器人"], position=2,
        )
        return text, textarea, choice


class AdvisorFormFieldTests(ApplicationFixture, TestCase):
    def test_advisor_can_create_edit_and_delete_own_fields(self):
        self.opportunity.status = Opportunity.Status.DRAFT
        self.opportunity.save(update_fields=["status"])
        self.client.force_login(self.advisor)
        listing = reverse("opportunity_form_fields", args=[self.opportunity.pk])
        self.assertEqual(self.client.get(listing).status_code, 200)

        create_url = reverse("opportunity_form_field_create", args=[self.opportunity.pk])
        response = self.client.post(create_url, {
            "label": "研究经历", "field_type": "text", "required": "on", "position": "0",
            "options_text": "",
        })
        self.assertRedirects(response, listing)
        field = FormField.objects.get(opportunity=self.opportunity)
        self.assertEqual(field.label, "研究经历")

        edit_url = reverse("opportunity_form_field_edit", args=[self.opportunity.pk, field.pk])
        response = self.client.post(edit_url, {
            "label": "相关研究经历", "field_type": "textarea", "required": "on", "position": "1",
            "options_text": "",
        })
        self.assertRedirects(response, listing)
        field.refresh_from_db()
        self.assertEqual((field.label, field.field_type, field.position), ("相关研究经历", "textarea", 1))

        delete_url = reverse("opportunity_form_field_delete", args=[self.opportunity.pk, field.pk])
        self.assertEqual(self.client.post(delete_url).status_code, 302)
        self.assertFalse(FormField.objects.filter(pk=field.pk).exists())

    def test_other_advisor_cannot_manage_fields(self):
        field = FormField.objects.create(
            opportunity=self.opportunity, label="研究经历", field_type="text", position=0,
        )
        self.client.force_login(self.other_advisor)
        for url in [
            reverse("opportunity_form_fields", args=[self.opportunity.pk]),
            reverse("opportunity_form_field_edit", args=[self.opportunity.pk, field.pk]),
            reverse("opportunity_form_field_delete", args=[self.opportunity.pk, field.pk]),
        ]:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_published_form_is_read_only(self):
        self.client.force_login(self.advisor)
        url = reverse("opportunity_form_field_create", args=[self.opportunity.pk])
        response = self.client.post(url, {
            "label": "研究经历", "field_type": "text", "required": "on", "position": "0",
            "options_text": "",
        })
        self.assertRedirects(response, reverse("opportunity_form_fields", args=[self.opportunity.pk]))
        self.assertFalse(FormField.objects.filter(opportunity=self.opportunity).exists())

    def test_single_choice_requires_unique_options(self):
        self.opportunity.status = Opportunity.Status.DRAFT
        self.opportunity.save(update_fields=["status"])
        self.client.force_login(self.advisor)
        url = reverse("opportunity_form_field_create", args=[self.opportunity.pk])
        response = self.client.post(url, {
            "label": "方向", "field_type": "single_choice", "required": "on", "position": "0",
            "options_text": "人工智能\n人工智能",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FormField.objects.filter(opportunity=self.opportunity).exists())
        self.assertContains(response, "选项不能重复")

        response = self.client.post(url, {
            "label": "方向", "field_type": "single_choice", "required": "on", "position": "0",
            "options_text": "人工智能\n软件工程\n计算机视觉",
        })
        self.assertRedirects(response, reverse("opportunity_form_fields", args=[self.opportunity.pk]))
        field = FormField.objects.get(opportunity=self.opportunity)
        self.assertEqual(field.options, ["人工智能", "软件工程", "计算机视觉"])


class StudentApplicationTests(ApplicationFixture, TestCase):
    def test_student_submits_dynamic_form_and_answers_are_snapshotted(self):
        text, textarea, choice = self.add_standard_fields()
        self.client.force_login(self.student)
        url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "研究经历")
        self.assertContains(response, "申请理由")
        self.assertContains(response, "研究方向偏好")

        response = self.client.post(url, {
            f"field_{text.pk}": "参加过机器学习课程项目",
            f"field_{textarea.pk}": "希望参与视觉研究。",
            f"field_{choice.pk}": "计算机视觉",
        })
        application = Application.objects.get(student=self.student, opportunity=self.opportunity)
        self.assertRedirects(response, reverse("application_detail", args=[application.pk]))
        self.assertEqual(application.status, Application.Status.SUBMITTED)
        self.assertEqual(application.answers.count(), 3)
        answer = application.answers.get(form_field=text)
        self.assertEqual(answer.field_label_snapshot, "研究经历")
        self.assertEqual(answer.answer_text, "参加过机器学习课程项目")
        self.assertEqual(application.events.count(), 1)
        self.assertEqual(application.events.first().to_status, Application.Status.SUBMITTED)

        # Editing a field later does not rewrite the submitted answer's display label.
        text.label = "新字段名称"
        text.save(update_fields=["label"])
        self.assertContains(self.client.get(reverse("application_detail", args=[application.pk])), "研究经历")

    def test_required_fields_and_choice_whitelist_are_validated(self):
        text, textarea, choice = self.add_standard_fields()
        self.client.force_login(self.student)
        url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        response = self.client.post(url, {
            f"field_{text.pk}": "", f"field_{textarea.pk}": "已填写", f"field_{choice.pk}": "伪造选项",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Application.objects.exists())
        self.assertContains(response, "研究方向偏好")

    def test_duplicate_application_is_blocked(self):
        text, textarea, choice = self.add_standard_fields()
        self.client.force_login(self.student)
        url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        data = {
            f"field_{text.pk}": "经历", f"field_{textarea.pk}": "理由", f"field_{choice.pk}": "计算机视觉",
        }
        self.client.post(url, data)
        response = self.client.post(url, data)
        self.assertEqual(Application.objects.filter(student=self.student, opportunity=self.opportunity).count(), 1)
        self.assertEqual(response.status_code, 302)

    def test_only_students_can_apply_and_only_applicant_can_view(self):
        self.add_standard_fields()
        apply_url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        self.assertEqual(self.client.get(apply_url).status_code, 302)

        self.client.force_login(self.advisor)
        self.assertEqual(self.client.get(apply_url).status_code, 403)

        self.client.force_login(self.student)
        response = self.client.post(apply_url, {
            # Empty submission is invalid and does not create an application.
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Application.objects.exists())

        application = Application.objects.create(student=self.student, opportunity=self.opportunity)
        self.client.force_login(self.other_student)
        self.assertEqual(self.client.get(reverse("application_detail", args=[application.pk])).status_code, 404)

    def test_closed_expired_and_unpublished_opportunities_reject_applications(self):
        self.add_standard_fields()
        self.client.force_login(self.student)
        url = reverse("apply_to_opportunity", args=[self.opportunity.pk])
        for status, deadline in [
            (Opportunity.Status.CLOSED, timezone.now() + timedelta(days=2)),
            (Opportunity.Status.PUBLISHED, timezone.now() - timedelta(minutes=1)),
            (Opportunity.Status.DRAFT, timezone.now() + timedelta(days=2)),
        ]:
            with self.subTest(status=status):
                Opportunity.objects.filter(pk=self.opportunity.pk).update(status=status, deadline=deadline)
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_field_with_submitted_answer_cannot_be_deleted(self):
        self.opportunity.status = Opportunity.Status.CLOSED
        self.opportunity.save(update_fields=["status"])
        text, textarea, choice = self.add_standard_fields()
        application = Application.objects.create(student=self.student, opportunity=self.opportunity)
        ApplicationAnswer.objects.create(
            application=application, form_field=text, field_label_snapshot=text.label,
            field_type_snapshot=text.field_type, answer_text="已提交内容",
        )
        self.client.force_login(self.advisor)
        url = reverse("opportunity_form_field_delete", args=[self.opportunity.pk, text.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("opportunity_form_fields", args=[self.opportunity.pk]))
        self.assertTrue(FormField.objects.filter(pk=text.pk).exists())

    def test_opportunity_with_applications_cannot_be_deleted(self):
        Application.objects.create(student=self.student, opportunity=self.opportunity)
        self.client.force_login(self.advisor)
        url = reverse("opportunity_delete", args=[self.opportunity.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("opportunity_preview", args=[self.opportunity.pk]))
        self.assertTrue(Opportunity.objects.filter(pk=self.opportunity.pk).exists())

    def test_public_opportunity_shows_apply_entry_to_students(self):
        self.add_standard_fields()
        self.client.force_login(self.student)
        response = self.client.get(reverse("opportunity_detail", args=[self.opportunity.pk]))
        self.assertContains(response, "立即申请")
        self.assertContains(response, reverse("apply_to_opportunity", args=[self.opportunity.pk]))

    def test_student_can_see_own_application_list(self):
        application = Application.objects.create(student=self.student, opportunity=self.opportunity)
        self.client.force_login(self.student)
        response = self.client.get(reverse("my_applications"))
        self.assertContains(response, self.opportunity.title)
        self.assertContains(response, reverse("application_detail", args=[application.pk]))
