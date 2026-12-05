from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from calculator.services import (
    create_task_detail,
    create_task_with_methodology,
    update_task_detail,
)
from calculator.models import TaskDetailOrder

from . import repositories
from .models import SpecificationSection


class TransferredSpecificationError(Exception):
    pass


class SpecificationTaskAlreadyExistsError(Exception):
    pass


class RequiredSpecificationSectionError(Exception):
    pass


def can_manage_specification(user, specification):
    return (
        user.is_superuser
        or user.is_manager
        or specification.created_by_id == user.id
    )


def get_manageable_specification(user, specification_id):
    specification = repositories.get_specification(specification_id)
    if not can_manage_specification(user, specification):
        raise PermissionDenied
    return specification


@transaction.atomic
def save_specification(specification, actor, *, is_new=False):
    if is_new:
        specification.created_by = actor
    specification.updated_by = actor
    specification.save()


@transaction.atomic
def save_specification_section(section, actor, *, is_new=False):
    if is_new:
        section.created_by = actor
    section.updated_by = actor
    section.save()
    return section


def delete_specification_section(section):
    if section.section_type == SpecificationSection.SectionType.TECH_STACK:
        raise RequiredSpecificationSectionError
    section.delete()


@transaction.atomic
def save_specification_item(item, actor, *, is_new=False):
    if is_new:
        item.created_by = actor
    item.updated_by = actor
    item.save()
    if item.task_detail_id:
        item.task_detail.stage = item.title
        item.task_detail.description = item.description
        update_task_detail(
            item.task_detail,
            actor,
            order_source=TaskDetailOrder.Source.SPECIFICATION,
            order_source_position=item.position,
        )
    return item


def delete_specification(specification):
    if repositories.has_transferred_items(specification):
        raise TransferredSpecificationError
    specification.delete()


def delete_specification_item(item):
    if item.task_detail_id:
        raise TransferredSpecificationError
    item.delete()


@transaction.atomic
def create_task_from_specification(
    specification_id,
    task,
    development_stage,
    actor,
):
    specification = repositories.get_specification_for_task_creation(
        specification_id,
    )
    if specification.task_id or specification.transferred_at:
        raise SpecificationTaskAlreadyExistsError

    task = create_task_with_methodology(task, actor)
    if specification.items.exists():
        transfer_specification(
            specification,
            task,
            development_stage,
            actor,
        )
    else:
        specification.task = task
        specification.transferred_at = timezone.now()
        specification.updated_by = actor
        specification.save()
    return task


@transaction.atomic
def transfer_specification(specification, task, development_stage, actor):
    if (
        specification.task_id
        and specification.task_id != task.pk
    ) or (
        specification.task_id is None
        and specification.transferred_at is not None
    ):
        raise SpecificationTaskAlreadyExistsError

    items = repositories.list_items_for_transfer(specification)
    if not items:
        return False

    for item in items:
        if item.task_detail_id:
            detail = item.task_detail
            detail.task = task
            detail.name_stage_task = development_stage
            detail.stage = item.title
            detail.description = item.description
            update_task_detail(
                detail,
                actor,
                order_source=TaskDetailOrder.Source.SPECIFICATION,
                order_source_position=item.position,
            )
        else:
            detail = create_task_detail(
                task=task,
                stage=item.title,
                description=item.description,
                name_stage_task=development_stage,
                estimated_time=None,
                time_spent=0,
                actor=actor,
                order_source=TaskDetailOrder.Source.SPECIFICATION,
                order_source_position=item.position,
            )
            item.task_detail = detail
            item.updated_by = actor
            item.save(
                update_fields=('task_detail', 'updated_by', 'updated_at'),
            )

    specification.task = task
    specification.transferred_at = timezone.now()
    specification.updated_by = actor
    specification.save()
    return True
