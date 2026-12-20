from urllib.parse import urlencode

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from labs.models import AdvisorProfile, Lab
from test_lablink import LabLinkFixture


class DirectoryTests(LabLinkFixture, TestCase):
    department = "计算机 & AI 学院"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for index in range(13):
            lab = Lab.objects.create(name=f"研究组 {index:02}", department=cls.department,
                                     direction="计算机", description="简介")
            advisor = User.objects.create_user(f"faculty{index}", role=User.Role.ADVISOR, lab=lab)
            AdvisorProfile.objects.create(owner=advisor, department=cls.department,
                                          name=f"教师 {index:02}", direction="计算机", bio="简介")

    def test_directory_navigation_and_pagination(self):
        for route in ("advisor_list", "lab_list"):
            with self.subTest(route=route):
                url = reverse(route)
                query = {"department": self.department}
                first = self.client.get(url, query)
                self.assertContains(first, urlencode(query) + "&amp;page=2")
                self.assertEqual(first.context["paginator"].count, 13)
                self.assertEqual(len(first.context["object_list"]), 12)
                second = self.client.get(url, {**query, "page": 2})
                self.assertContains(second, 'href="?' + urlencode({"department": "电子信息"}) + '"')
                self.assertContains(second, "全部学院")
                self.assertEqual(len(second.context["object_list"]), 1)
                self.assertEqual(second.context["object_list"][0].department, self.department)
                self.assertNotIn(second.context["object_list"][0], first.context["object_list"])
                self.assertContains(self.client.get(url, {"department": "不存在"}), "该学院暂无公开资料")

    def test_only_public_departments_are_listed(self):
        self.owner.is_active = False
        self.owner.save(update_fields=["is_active"])
        for route in ("advisor_list", "lab_list"):
            page = self.client.get(reverse(route))
            self.assertNotContains(page, "电子信息")
            self.assertContains(page, "软件")
            self.assertEqual(list(page.context["departments"]).count(self.department), 1)

    def test_lab_has_no_recruitment_toggle(self):
        self.assertNotIn("is_recruiting", {field.name for field in Lab._meta.fields})
        self.client.force_login(self.owner)
        for url in (reverse("lab_list"), reverse("lab_detail", args=[self.lab.pk]), reverse("lab_edit")):
            page = self.client.get(url)
            self.assertNotContains(page, "正在招生")
            self.assertNotContains(page, "暂不招生")
        self.assertTrue(self.item.is_open)
        self.assertContains(self.client.get(reverse("home")), self.item.title)
