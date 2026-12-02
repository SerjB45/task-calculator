from django.db.models import Prefetch, Sum
from django.utils import timezone

from methodologies.models import InfoByRate
from task_tracking.models import TimeEntry

from .models import Task, TaskDetail


def task_list(filters=None):
    tasks = Task.objects.select_related(
        'created_by',
        'methodology',
        'assigned_to',
    )
    filters = filters or {}
    if filters.get('q'):
        tasks = tasks.filter(title__icontains=filters['q'])
    if filters.get('customer'):
        tasks = tasks.filter(customer__icontains=filters['customer'])
    if filters.get('assigned_to'):
        tasks = tasks.filter(assigned_to=filters['assigned_to'])
    if filters.get('status'):
        tasks = tasks.filter(status=filters['status'])
    return tasks


def get_task_for_report(task_id):
    details = TaskDetail.objects.select_related(
        'name_stage_task',
    ).order_by('name_stage_task__numb', 'id')
    return Task.objects.select_related(
        'methodology',
    ).prefetch_related(
        Prefetch('details', queryset=details),
    ).get(pk=task_id)


def get_task_for_editing(task_id):
    return Task.objects.select_related(
        'created_by',
        'assigned_to',
    ).get(pk=task_id)


def get_task_details_page(task_id, detail_filters=None):
    time_entries = TimeEntry.objects.select_related(
        'logged_by',
    ).order_by('-logged_at', '-pk')
    details = TaskDetail.objects.select_related(
        'name_stage_task',
        'assigned_to',
    ).prefetch_related(
        Prefetch('time_entries', queryset=time_entries),
    ).order_by('name_stage_task__numb', 'id')
    detail_filters = detail_filters or {}
    if detail_filters.get('assigned_to'):
        details = details.filter(assigned_to=detail_filters['assigned_to'])
    if detail_filters.get('status'):
        details = details.filter(status=detail_filters['status'])
    return Task.objects.select_related(
        'methodology',
        'assigned_to',
        'created_by',
    ).prefetch_related(
        Prefetch('details', queryset=details),
    ).get(pk=task_id)


def get_methodology_estimates(methodology_id):
    return InfoByRate.objects.select_related(
        'name_stage_info',
    ).filter(
        methodology_id=methodology_id,
        methodology__has_estimate_template=True,
    )


def get_task_detail(task_detail_id):
    return TaskDetail.objects.select_related(
        'task',
        'task__assigned_to',
        'task__created_by',
        'assigned_to',
        'name_stage_task',
        'created_by',
        'updated_by',
    ).get(pk=task_detail_id)


def get_task_for_assignment(task_id):
    return Task.objects.select_related('assigned_to').get(pk=task_id)


def get_persisted_task_id(task_detail_id):
    return TaskDetail.objects.filter(pk=task_detail_id).values_list(
        'task_id',
        flat=True,
    ).first()


def save_task(task):
    task.save()
    return task


def create_task_details(details):
    return TaskDetail.objects.bulk_create(details)


def assign_default_task_details(
    task_id,
    previous_assignee_id,
    assignee,
    actor,
):
    from django.db.models import Q

    inherited_assignee = Q(assigned_to__isnull=True)
    if previous_assignee_id:
        inherited_assignee |= Q(assigned_to_id=previous_assignee_id)
    TaskDetail.objects.filter(
        task_id=task_id,
    ).filter(inherited_assignee).update(
        assigned_to=assignee,
        updated_by=actor,
        updated_at=timezone.now(),
    )


def save_task_detail(detail):
    detail.save()
    return detail


def remove_task_detail(detail):
    detail.delete()


def delete_task(task):
    task.delete()


def recompute_task_total(task_id, actor=None):
    total = (
        TaskDetail.objects.filter(task_id=task_id).aggregate(
            total=Sum('time_spent')
        )['total']
        or 0
    )
    updates = {
        'total_time': total,
        'updated_at': timezone.now(),
    }
    if actor is not None:
        updates['updated_by_id'] = actor.pk
    Task.objects.filter(pk=task_id).update(**updates)


def claim_unassigned_task(task_id, actor):
    return Task.objects.filter(
        pk=task_id,
        assigned_to__isnull=True,
    ).update(
        assigned_to=actor,
        updated_by=actor,
        updated_at=timezone.now(),
    )
