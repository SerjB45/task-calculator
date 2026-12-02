from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import PermissionDenied
from django.db import transaction

from . import repositories
from .models import TaskDetail, TaskDetailOrder
from .permissions import can_edit_task
from methodologies.models import InfoByRate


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
        TaskDetailOrder.Source.SPECIFICATION: 0,
        TaskDetailOrder.Source.MANUAL: 1,
        TaskDetailOrder.Source.METHODOLOGY: 2,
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
        max(order.number for order in orders) + len(orders) + 1,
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
        result = values['base_hours'] * values['percent'] / Decimal('100')
        if calculation_type == InfoByRate.CalculationType.MINIMUM_PERCENT:
            result = max(result, calculation_rule.minimum_hours)
    elif calculation_type == InfoByRate.CalculationType.AI_MULTIPLIER:
        result = values['base_hours'] * values['ai_multiplier']
    elif calculation_type == InfoByRate.CalculationType.PERT:
        result = (
            values['optimistic_hours']
            + Decimal('4') * values['most_likely_hours']
            + values['pessimistic_hours']
        ) / Decimal('6')
    elif calculation_type == InfoByRate.CalculationType.COORDINATION:
        other_total = Decimal(str(other_total))
        if other_total <= Decimal('8'):
            result = Decimal('0.5')
        elif other_total <= Decimal('20'):
            result = Decimal('1')
        else:
            result = Decimal('2')
    else:
        raise ValueError('Для этапа не настроен автоматический расчет.')

    return result.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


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
