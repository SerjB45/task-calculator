from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from calculator.models import Task
from calculator.permissions import can_edit_task
from calculator.repositories import (
    recompute_task_total,
    save_task,
    save_task_detail,
)

from . import repositories
from .workflow import ALLOWED_STATUS_TRANSITIONS


def _is_task_detail_assignee(user, detail):
    return (
        detail.assigned_to_id == user.pk
        or (
            detail.assigned_to_id is None
            and detail.task.assigned_to_id == user.pk
        )
    )


@transaction.atomic
def change_task_status(task_id, new_status, actor, comment=''):
    task = repositories.get_task_for_status_change(task_id)
    if not can_edit_task(actor, task):
        raise PermissionDenied
    if new_status not in dict(task.Status.choices):
        raise ValidationError('Выбран неизвестный статус задачи.')
    if new_status == task.status:
        return task, False
    if new_status not in ALLOWED_STATUS_TRANSITIONS.get(task.status, set()):
        raise ValidationError(
            f'Нельзя изменить статус «{task.get_status_display()}» '
            f'на «{dict(task.Status.choices)[new_status]}».'
        )

    old_status = task.status
    task.status = new_status
    task.updated_by = actor
    if new_status == Task.Status.IN_PROGRESS and task.started_at is None:
        task.started_at = timezone.now()
    if new_status == Task.Status.COMPLETED:
        task.completed_at = timezone.now()
    elif old_status == Task.Status.COMPLETED:
        task.completed_at = None
    save_task(task)
    repositories.create_status_history(
        task=task,
        previous_status=old_status,
        new_status=new_status,
        actor=actor,
        comment=comment,
    )
    return task, True


@transaction.atomic
def log_time(task_detail_id, duration, note, actor):
    detail = repositories.get_task_detail_for_time_entry(task_detail_id)
    if not (
        can_edit_task(actor, detail.task)
        or _is_task_detail_assignee(actor, detail)
    ):
        raise PermissionDenied
    duration = Decimal(duration)
    if duration <= 0:
        raise ValidationError('Время должно быть больше нуля.')

    entry = repositories.create_time_entry(
        task_detail=detail,
        duration=duration,
        note=note,
        actor=actor,
    )
    detail.time_spent = float(
        Decimal(str(detail.time_spent)) + duration
    )
    detail.updated_by = actor
    save_task_detail(detail)
    recompute_task_total(detail.task_id, actor)
    return entry


@transaction.atomic
def change_task_detail_status(
    task_detail_id,
    new_status,
    actor,
    comment='',
):
    detail = repositories.get_task_detail_for_status_change(task_detail_id)
    if not (
        can_edit_task(actor, detail.task)
        or _is_task_detail_assignee(actor, detail)
    ):
        raise PermissionDenied
    valid_statuses = dict(Task.Status.choices)
    if new_status not in valid_statuses:
        raise ValidationError('Выбран неизвестный статус этапа.')
    if new_status == detail.status:
        return detail, False

    old_status = detail.status
    detail.status = new_status
    detail.updated_by = actor
    repositories.save_task_detail(detail)
    repositories.create_task_detail_status_history(
        task_detail=detail,
        previous_status=old_status,
        new_status=new_status,
        actor=actor,
        comment=comment,
    )
    return detail, True


@transaction.atomic
def correct_time_entry(entry_id, duration, note, actor):
    entry = repositories.get_time_entry_for_update(entry_id)
    detail = entry.task_detail
    if not (
        can_edit_task(actor, detail.task)
        or entry.logged_by_id == actor.pk
    ):
        raise PermissionDenied
    duration = Decimal(duration)
    if duration <= 0:
        raise ValidationError('Время должно быть больше нуля.')

    updated_total = (
        Decimal(str(detail.time_spent)) - entry.duration + duration
    )
    if updated_total < 0:
        raise ValidationError(
            'Исправление не может уменьшить время этапа ниже нуля.'
        )

    entry.duration = duration
    entry.note = note
    entry.updated_by = actor
    repositories.save_time_entry(entry)
    detail.time_spent = float(updated_total)
    detail.updated_by = actor
    save_task_detail(detail)
    recompute_task_total(detail.task_id, actor)
    return entry


@transaction.atomic
def delete_time_entry(entry_id, actor):
    entry = repositories.get_time_entry_for_update(entry_id)
    detail = entry.task_detail
    if not (
        can_edit_task(actor, detail.task)
        or entry.logged_by_id == actor.pk
    ):
        raise PermissionDenied

    updated_total = Decimal(str(detail.time_spent)) - entry.duration
    if updated_total < 0:
        raise ValidationError(
            'Удаление этой записи уменьшит время этапа ниже нуля.'
        )
    task_id = detail.task_id
    detail.time_spent = float(updated_total)
    detail.updated_by = actor
    save_task_detail(detail)
    repositories.delete_time_entry(entry)
    recompute_task_total(task_id, actor)
