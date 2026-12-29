from .models import AdvisorProfile, Lab, public_owners


def public_departments():
    """学院导航与首页统计都使用公开导师和实验室的院系并集。"""
    advisors = AdvisorProfile.objects.filter(**public_owners()).values_list("department", flat=True)
    labs = Lab.objects.filter(**public_owners("members")).values_list("department", flat=True)
    return advisors.exclude(department="").union(labs.exclude(department="")).order_by("department")
