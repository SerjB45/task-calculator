from decimal import Decimal

from django.db.models import F, Max, Prefetch, Sum
from django.utils import timezone

from methodologies.models import InfoByRate
from task_tracking.models import TimeEntry

from .models import Task, TaskDetail, TaskDetailOrder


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
        'task_order',
    ).order_by('task_order__number', 'id')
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
        'task_order',
    ).prefetch_related(
        Prefetch('time_entries', queryset=time_entries),
    ).order_by('task_order__number', 'id')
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


def get_task_detail_calculation_rule(detail):
    return InfoByRate.objects.filter(
        methodology_id=detail.task.methodology_id,
        stage=detail.stage,
    ).first()


def get_task_detail_calculation_rules(task, details):
    rules = InfoByRate.objects.filter(
        methodology_id=task.methodology_id,
        stage__in={detail.stage for detail in details},
    ).exclude(
        calculation_type=InfoByRate.CalculationType.MANUAL,
    )
    return {rule.stage: rule for rule in rules}


def get_task_base_estimate(detail):
    base_rules = InfoByRate.objects.filter(
        methodology_id=detail.task.methodology_id,
        calculation_type__in=(
            InfoByRate.CalculationType.BASE,
            InfoByRate.CalculationType.AI_MULTIPLIER,
        ),
    ).values_list('stage', 'calculation_type')
    rules_by_stage = dict(base_rules)
    if not rules_by_stage:
        return None
    base_details = TaskDetail.objects.filter(
        task_id=detail.task_id,
        stage__in=rules_by_stage,
        estimated_time__isnull=False,
    ).exclude(pk=detail.pk).order_by('pk')
    for base_detail in base_details:
        calculation_type = rules_by_stage[base_detail.stage]
        if calculation_type == InfoByRate.CalculationType.AI_MULTIPLIER:
            base_hours = base_detail.estimate_inputs.get('base_hours')
            if base_hours is not None:
                return Decimal(base_hours)
        return base_detail.estimated_time
    return None


def get_task_estimated_total_excluding_detail(detail):
    return (
        TaskDetail.objects.filter(
            task_id=detail.task_id,
            estimated_time__isnull=False,
        ).exclude(pk=detail.pk).aggregate(
            total=Sum('estimated_time'),
        )['total']
        or 0
    )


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


def create_task_detail_orders(orders):
    return TaskDetailOrder.objects.bulk_create(orders)


def get_task_detail_order(task_detail_id):
    return TaskDetailOrder.objects.filter(
        task_detail_id=task_detail_id,
    ).first()


def save_task_detail_order(order):
    order.save()
    return order


def get_task_detail_orders(task_id):
    return TaskDetailOrder.objects.filter(
        task_detail__task_id=task_id,
    ).select_related(
        'task_detail__name_stage_task',
    )


def next_task_detail_order_number(task_id=None):
    orders = TaskDetailOrder.objects.all()
    if task_id is not None:
        orders = orders.filter(task_id=task_id)
    return (orders.aggregate(max_number=Max('number'))['max_number'] or 0) + 1


def save_task_detail_orders(orders):
    return TaskDetailOrder.objects.bulk_update(orders, ('number', 'task'))


def shift_task_detail_order_numbers(orders, offset):
    return TaskDetailOrder.objects.filter(
        pk__in=[order.pk for order in orders],
    ).update(number=F('number') + offset)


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
