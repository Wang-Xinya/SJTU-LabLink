from django import template

from applications.models import Application

register = template.Library()
Status = Application.Status


@register.inclusion_tag("applications/progress.html")
def application_progress(application, events):
    """Show the standard path while active, and only visible history after termination."""
    current = Status(application.status)
    path = [Status.SUBMITTED, Status.UNDER_REVIEW, Status.ACCEPTED, Status.CONFIRMED]
    if current == Status.DRAFT:
        path.insert(0, Status.DRAFT)
    elif current not in path:
        # Draft saves can repeat. The view has already filtered events by role.
        path = list(dict.fromkeys(Status(event.to_status) for event in events if event.to_status != current))
        path.append(current)

    position = path.index(current)
    steps = []
    for index, status in enumerate(path):
        phase = "done" if index < position else "future" if index > position else "current"
        steps.append((status, phase))
    return {"steps": steps}
