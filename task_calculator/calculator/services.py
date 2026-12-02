from django.core.exceptions import PermissionDenied
from django.db import transaction

from . import repositories
from .models import TaskDetail
from .permissions import can_edit_task


@transaction.atomic
def create_task_with_methodology(task, actor):
    task.created_by = actor
    task.updated_by = actor
    repositories.save_task(task)

    estimates = repositories.get_methodology_estimates(
        task.methodology_id,
    )
    repositories.create_task_details([
        TaskDetail(
            task=task,
            stage=estimate.stage,
            time_spent=0,
            name_stage_task=estimate.name_stage_info,
            created_by=actor,
            updated_by=actor,
        )
        for estimate in estimates
    ])
    return task


@transaction.atomic
def create_task_detail(*, task, actor, **fields):
    detail = TaskDetail(
        task=task,
        created_by=actor,
        updated_by=actor,
        **fields,
    )
    repositories.save_task_detail(detail)
    repositories.recompute_task_total(task.pk, actor)
    return detail


@transaction.atomic
def update_task_detail(detail, actor):
    persisted_task_id = repositories.get_persisted_task_id(detail.pk)
    previous_task_id = persisted_task_id or detail.task_id
    detail.updated_by = actor
    repositories.save_task_detail(detail)
    repositories.recompute_task_total(previous_task_id, actor)
    if detail.task_id != previous_task_id:
        repositories.recompute_task_total(detail.task_id, actor)
    return detail


@transaction.atomic
def delete_task_detail(detail, actor):
    task_id = detail.task_id
    detail.updated_by = actor
    repositories.remove_task_detail(detail)
    repositories.recompute_task_total(task_id, actor)


def assign_task(task, assignee, actor):
    task.assigned_to = assignee
    task.updated_by = actor
    repositories.save_task(task)


def claim_task(task_id, actor):
    return repositories.claim_unassigned_task(task_id, actor)


def get_editable_task(user, task_id):
    task = repositories.get_task_for_editing(task_id)
    if not can_edit_task(user, task):
        raise PermissionDenied
    return task


def update_task(task, actor):
    task.updated_by = actor
    return repositories.save_task(task)


def delete_task(task):
    repositories.delete_task(task)
