from calculator.models import Task


ALLOWED_STATUS_TRANSITIONS = {
    status: {
        candidate
        for candidate, _ in Task.Status.choices
        if candidate != status
    }
    for status, _ in Task.Status.choices
}
