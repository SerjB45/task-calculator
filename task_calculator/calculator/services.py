from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import PermissionDenied
from django.db import transaction

from common.constants import (
    COORDINATION_RESULT_LARGE,
    COORDINATION_RESULT_MEDIUM,
    COORDINATION_RESULT_SMALL,
    COORDINATION_THRESHOLD_HIGH,
    COORDINATION_THRESHOLD_LOW,
    ESTIMATE_PRECISION,
    ORDER_OFFSET,
    PERCENT_DIVISOR,
    PERT_DIVISOR,
    PERT_WEIGHT_MOST_LIKELY,
    SOURCE_PRIORITY_MANUAL,
    SOURCE_PRIORITY_METHODOLOGY,
    SOURCE_PRIORITY_SPECIFICATION,
)
from . import repositories
from .models import TaskDetail, TaskDetailOrder
from .permissions import can_edit_task
from methodologies.models import InfoByRate


def get_detail_permissions(user, task, detail):
    """Вычисляет права доступа пользователя к подэтапу задачи."""
    can_work = (
        can_edit_task(user, task)
        or detail.assigned_to_id == user.pk
        or (
            detail.assigned_to_id is None
            and task.assigned_to_id == user.pk
        )
    )
    can_view_time = (
        can_work
        or detail.time_entries.filter(
            logged_by_id=user.pk,
        ).exists()
    )
    return {
        'can_work_on_detail': can_work,
        'can_log_time': can_work,
        'can_view_time_entries': can_view_time,
    }


@transaction.atomic
def create_task_with_methodology(task, actor):
    task.created_by = actor
    task.updated_by = actor
    repositories.save_task(task)

    estimates = repositories.get_methodology_estimates(
        task.methodology_id,
    )
    details = repositories.create_task_details([
        TaskDetail(
            task=task,
            assigned_to=task.assigned_to,
            stage=estimate.stage,
            time_spent=0,
            name_stage_task=estimate.name_stage_info,
            created_by=actor,
            updated_by=actor,
        )
        for estimate in estimates
    ])
    repositories.create_task_detail_orders([
        TaskDetailOrder(
            task=task,
            task_detail=detail,
            number=index,
            source=TaskDetailOrder.Source.METHODOLOGY,
        )
        for index, detail in enumerate(details, start=1)
    ])
    recalculate_task_detail_order(task.pk)
    return task


@transaction.atomic
def create_task_detail(
    *,
    task,
    actor,
    order_source=TaskDetailOrder.Source.MANUAL,
    order_source_position=None,
    **fields,
):
    if not fields.get('assigned_to'):
        fields['assigned_to'] = task.assigned_to
    fields.setdefault('time_spent', 0)
    detail = TaskDetail(
        task=task,
        created_by=actor,
        updated_by=actor,
        **fields,
    )
    repositories.save_task_detail(detail)
    save_task_detail_order(
        detail,
        source=order_source,
        source_position=order_source_position,
    )
    recalculate_task_detail_order(task.pk)
    repositories.recompute_task_total(task.pk, actor)
    return detail


@transaction.atomic
def update_task_detail(
    detail,
    actor,
    *,
    order_source=None,
    order_source_position=None,
):
    persisted_task_id = repositories.get_persisted_task_id(detail.pk)
    previous_task_id = persisted_task_id or detail.task_id
    detail.updated_by = actor
    repositories.save_task_detail(detail)
    save_task_detail_order(
        detail,
        source=order_source,
        source_position=order_source_position,
    )
    recalculate_task_detail_order(previous_task_id)
    if detail.task_id != previous_task_id:
        recalculate_task_detail_order(detail.task_id)
    repositories.recompute_task_total(previous_task_id, actor)
    if detail.task_id != previous_task_id:
        repositories.recompute_task_total(detail.task_id, actor)
    return detail


@transaction.atomic
def delete_task_detail(detail, actor):
    task_id = detail.task_id
    detail.updated_by = actor
    repositories.remove_task_detail(detail)
    recalculate_task_detail_order(task_id)
    repositories.recompute_task_total(task_id, actor)


def save_task_detail_order(
    detail,
    *,
    source=None,
    source_position=None,
):
    order = repositories.get_task_detail_order(detail.pk)
    if order is None:
        order = TaskDetailOrder(
            task_detail=detail,
            task_id=detail.task_id,
            number=repositories.next_task_detail_order_number(
                detail.task_id,
            ),
        )
    elif order.task_id != detail.task_id:
        order.number = repositories.next_task_detail_order_number()
    order.task_id = detail.task_id
    if source is not None:
        order.source = source
        order.source_position = source_position
    repositories.save_task_detail_order(order)
    return order


def recalculate_task_detail_order(task_id):
    if not task_id:
        return
    orders = list(repositories.get_task_detail_orders(task_id))
    ordered_sources = {
        TaskDetailOrder.Source.SPECIFICATION: SOURCE_PRIORITY_SPECIFICATION,
        TaskDetailOrder.Source.MANUAL: SOURCE_PRIORITY_MANUAL,
        TaskDetailOrder.Source.METHODOLOGY: SOURCE_PRIORITY_METHODOLOGY,
    }
    orders.sort(
        key=lambda order: (
            order.task_detail.name_stage_task.numb,
            ordered_sources[order.source],
            (
                order.source_position or 0
                if order.source == TaskDetailOrder.Source.SPECIFICATION
                else 0
            ),
            order.task_detail.created_at,
            order.task_detail_id,
        )
    )
    if not orders:
        return
    repositories.shift_task_detail_order_numbers(
        orders,
        max(order.number for order in orders) + len(orders) + ORDER_OFFSET,
    )
    for number, order in enumerate(orders, start=1):
        order.number = number
        order.task_id = task_id
    repositories.save_task_detail_orders(orders)


def assign_task(task, assignee, actor):
    previous_assignee_id = task.assigned_to_id
    task.assigned_to = assignee
    task.updated_by = actor
    repositories.save_task(task)
    repositories.assign_default_task_details(
        task.pk,
        previous_assignee_id,
        assignee,
        actor,
    )


def claim_task(task_id, actor):
    claimed = repositories.claim_unassigned_task(task_id, actor)
    if claimed:
        repositories.assign_default_task_details(
            task_id,
            None,
            actor,
            actor,
        )
    return claimed


def get_editable_task(user, task_id):
    task = repositories.get_task_for_editing(task_id)
    if not can_edit_task(user, task):
        raise PermissionDenied
    return task


def get_task_details_page(task_id, filters=None):
    """Возвращает задачу с подэтапами для отображения."""
    return repositories.get_task_details_page(task_id, filters or {})


def get_task_detail_by_id(detail_id):
    """Возвращает подэтап по ID."""
    return repositories.get_task_detail(detail_id)


def get_task_status_history_count(task_id):
    """Возвращает общее количество записей истории статусов задачи и подэтапов."""
    from task_tracking import repositories as tracking_repos

    task = repositories.get_task_for_editing(task_id)
    task_history_count = task.status_history.count()
    detail_history_count = tracking_repos.get_task_detail_status_history_count(
        task_id,
    )
    return task_history_count + detail_history_count


def update_task(task, actor):
    task.updated_by = actor
    return repositories.save_task(task)


def calculate_stage_estimate(calculation_rule, values, other_total=0):
    calculation_type = calculation_rule.calculation_type
    if calculation_type in {
        InfoByRate.CalculationType.BASE,
        InfoByRate.CalculationType.MANUAL,
    }:
        result = values.get('estimated_time')
        if result is None:
            raise ValueError('Укажите плановую оценку этапа.')
    elif calculation_type in {
        InfoByRate.CalculationType.PERCENT,
        InfoByRate.CalculationType.MINIMUM_PERCENT,
    }:
        result = values['base_hours'] * values['percent'] / PERCENT_DIVISOR
        if calculation_type == InfoByRate.CalculationType.MINIMUM_PERCENT:
            result = max(result, calculation_rule.minimum_hours)
    elif calculation_type == InfoByRate.CalculationType.AI_MULTIPLIER:
        result = values['base_hours'] * values['ai_multiplier']
    elif calculation_type == InfoByRate.CalculationType.PERT:
        result = (
            values['optimistic_hours']
            + PERT_WEIGHT_MOST_LIKELY * values['most_likely_hours']
            + values['pessimistic_hours']
        ) / PERT_DIVISOR
    elif calculation_type == InfoByRate.CalculationType.COORDINATION:
        other_total = Decimal(str(other_total))
        if other_total <= COORDINATION_THRESHOLD_LOW:
            result = COORDINATION_RESULT_SMALL
        elif other_total <= COORDINATION_THRESHOLD_HIGH:
            result = COORDINATION_RESULT_MEDIUM
        else:
            result = COORDINATION_RESULT_LARGE
    else:
        raise ValueError('Для этапа не настроен автоматический расчет.')

    return result.quantize(ESTIMATE_PRECISION, rounding=ROUND_HALF_UP)


@transaction.atomic
def save_stage_estimate(detail, estimated_time, values, actor):
    detail.estimated_time = estimated_time
    detail.estimate_inputs = {
        key: str(value)
        for key, value in values.items()
        if key != 'estimated_time' and value is not None
    }
    detail.updated_by = actor
    repositories.save_task_detail(detail)
    return detail


def delete_task(task):
    repositories.delete_task(task)


def update_task_with_status_change(task, new_status, actor, comment=''):
    """Обновляет задачу и при изменении статуса вызывает change_task_status."""
    from task_tracking.services import change_task_status

    original_status = task.status
    updated_task = update_task(task, actor)
    if new_status != original_status:
        change_task_status(
            task.pk,
            new_status,
            actor,
            comment,
        )
    return updated_task


def update_task_detail_with_status_change(detail, new_status, actor):
    """Обновляет подэтап и при изменении статуса вызывает change_task_detail_status."""
    from task_tracking.services import change_task_detail_status

    original_status = detail.status
    updated_detail = update_task_detail(detail, actor)
    if new_status != original_status:
        change_task_detail_status(
            detail.pk,
            new_status,
            actor,
        )
    return updated_detail
