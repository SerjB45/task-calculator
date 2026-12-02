from django.db.models import Prefetch

from .models import TaskDetailStatusHistory, TaskStatusHistory, TimeEntry


def get_task_for_status_change(task_id):
    from calculator.models import Task

    return Task.objects.select_for_update().get(pk=task_id)


def create_status_history(*, task, previous_status, new_status, actor, comment):
    return TaskStatusHistory.objects.create(
        task=task,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=actor,
        comment=comment,
    )


def get_task_detail_for_status_change(task_detail_id):
    from calculator.models import TaskDetail

    return TaskDetail.objects.select_for_update(of=('self',)).select_related(
        'task',
        'assigned_to',
    ).get(pk=task_detail_id)


def create_task_detail_status_history(
    *,
    task_detail,
    previous_status,
    new_status,
    actor,
    comment,
):
    return TaskDetailStatusHistory.objects.create(
        task_detail=task_detail,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=actor,
        comment=comment,
    )


def get_task_detail_status_history(task_id):
    return TaskDetailStatusHistory.objects.select_related(
        'changed_by',
        'task_detail',
    ).filter(task_detail__task_id=task_id)


def get_status_history(task_id):
    return TaskStatusHistory.objects.select_related(
        'changed_by',
    ).filter(task_id=task_id)


def get_task_detail_for_time_entry(task_detail_id):
    from calculator.models import TaskDetail

    return TaskDetail.objects.select_for_update(of=('self',)).select_related(
        'task',
        'assigned_to',
    ).get(pk=task_detail_id)


def create_time_entry(*, task_detail, duration, note, actor):
    return TimeEntry.objects.create(
        task_detail=task_detail,
        duration=duration,
        note=note,
        logged_by=actor,
    )


def get_time_entry_for_update(entry_id):
    return TimeEntry.objects.select_for_update().select_related(
        'task_detail',
        'task_detail__task',
    ).get(pk=entry_id)


def get_time_entry(entry_id):
    return TimeEntry.objects.select_related(
        'task_detail',
        'task_detail__task',
    ).get(pk=entry_id)


def list_detail_time_entries(task_detail_id):
    return TimeEntry.objects.select_related(
        'logged_by',
        'updated_by',
    ).filter(task_detail_id=task_detail_id)


def get_task_detail_status_history_count(task_id):
    return TaskDetailStatusHistory.objects.filter(
        task_detail__task_id=task_id,
    ).count()


def prefetch_time_entries(details):
    """Добавляет prefetch time_entries к querysourсe деталей задачи."""
    if not details:
        return details
    time_entries = TimeEntry.objects.select_related(
        'logged_by',
    ).order_by('-logged_at', '-pk')
    return details.prefetch_related(
        Prefetch('time_entries', queryset=time_entries),
    )
