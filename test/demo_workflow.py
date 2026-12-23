"""Replay the workflow in a freshly created MySQL demo database."""
import os
import sys
from datetime import timedelta
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", LABLINK_DEBUG="1",
                      LABLINK_ALLOWED_HOSTS="testserver")
    import django
    django.setup()
    from django.db import connection

    original = connection.settings_dict["NAME"]
    if original.lower() == "demo_lablink":
        raise RuntimeError("演示库不能与项目数据库同名。")
    # CREATE without IF NOT EXISTS deliberately fails if the name is taken.
    with connection.cursor() as cursor:
        cursor.execute("CREATE DATABASE demo_lablink CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    try:
        connection.close()
        connection.settings_dict["NAME"] = "demo_lablink"
        run_demo()
    finally:
        connection.close()
        connection.settings_dict["NAME"] = original
        with connection.cursor() as cursor:
            cursor.execute("DROP DATABASE demo_lablink")


def run_demo():
    from django.core.management import call_command
    from django.test import Client
    from django.urls import reverse
    from django.utils import timezone

    from accounts.models import User
    from applications.models import Application
    from applications.services import occupied
    from labs.models import Lab, AdvisorProfile
    from opportunities.models import Opportunity, FormField

    call_command("migrate", verbosity=0, interactive=False)
    lab = Lab.objects.create(name="智能感知实验室", department="电子信息与电气工程学院")
    teacher = User.objects.create_user("陈老师", role="advisor", lab=lab)
    AdvisorProfile.objects.create(owner=teacher, name="陈老师")
    student = User.objects.create_user("林同学")
    admin = User.objects.create_user("平台管理员", role="admin")
    item = Opportunity.objects.create(
        title="面向校园场景的视觉定位研究", owner=teacher, lab=lab, slots=1,
        status="published", published_at=timezone.now(), deadline=timezone.now() + timedelta(days=7),
    )
    field = FormField.objects.create(opportunity=item, label="项目经历", field_type="textarea")
    hours = FormField.objects.create(opportunity=item, label="每周可投入时间", field_type="text")
    clients = {user: Client(enforce_csrf_checks=True) for user in (student, teacher, admin)}
    for user, browser in clients.items():
        browser.force_login(user)

    def page(name, *args):
        result = client.get(reverse(name, args=args))
        if result.status_code != 200:
            raise RuntimeError(f"{name} HTTP {result.status_code}")
        return result.content.decode()

    def send(name, pk, **data):
        result = client.post(reverse(name, args=[pk]), data, HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        if result.status_code not in (302, 303):
            raise RuntimeError(f"{name} HTTP {result.status_code}")
        current = Application.objects.get()
        event = current.events.last()
        print(f"#{current.pk}  v{current.version}  {event.actor.username}  "
              f"{event.from_status or '新建'} → {current.status}  占用 {occupied(item)}/{item.slots}")
        return current

    client = clients[student]
    page("apply_to_opportunity", item.pk)
    answers = {f"field_{field.pk}": "完成过校园图像检索课程项目，负责采集标注与定位误差分析。",
               f"field_{hours.pk}": "每周 8 小时，周三和周五下午可到实验室。"}
    app = send("apply_to_opportunity", item.pk, action="save_draft", **answers)
    page("apply_to_opportunity", item.pk)
    app = send("apply_to_opportunity", item.pk, action="submit", draft_id=app.pk, version=app.version, **answers)
    page("my_applications")
    for user, action in [(teacher, "start_review"), (teacher, "accept"), (student, "confirm"), (student, "cancel_match")]:
        client = clients[user]
        if action == "start_review":
            page("review_applications")
        html = page("application_detail", app.pk)
        if f'value="{action}"' not in html:
            raise RuntimeError(f"缺少操作 {action}")
        app = send("application_transition", app.pk, action=action, version=app.version,
                   reason="课程安排冲突，已和导师沟通。" if action == "cancel_match" else "")
    client = clients[admin]
    audit = page("application_audit")
    if "课程安排冲突" not in audit or answers[f"field_{field.pk}"] in audit:
        raise RuntimeError("审计可见范围异常")
    print(f"管理员可查 {app.events.count()} 条事件，未显示申请答案。")


if __name__ == "__main__":
    main()
