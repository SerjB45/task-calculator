from django.db.models import Count, Max, Prefetch

from .models import Specification, SpecificationItem, SpecificationSection


def list_specifications(*, user, filters=None):
    specifications = Specification.objects.select_related(
        'task',
        'created_by',
    ).annotate(item_count=Count('items'))
    if not (user.is_manager or user.is_superuser):
        specifications = specifications.filter(created_by=user)
    filters = filters or {}
    if filters.get('q'):
        specifications = specifications.filter(
            title__icontains=filters['q'],
        )
    if filters.get('customer'):
        specifications = specifications.filter(
            task__customer__icontains=filters['customer'],
        )
    if filters.get('assigned_to'):
        specifications = specifications.filter(
            task__assigned_to=filters['assigned_to'],
        )
    if filters.get('status'):
        specifications = specifications.filter(
            task__status=filters['status'],
        )
    return specifications


def get_specification(specification_id):
    return Specification.objects.select_related(
        'task',
        'created_by',
        'task__methodology',
    ).prefetch_related(
        Prefetch(
            'items',
            queryset=SpecificationItem.objects.select_related(
                'task_detail',
                'task_detail__name_stage_task',
            ),
        )
    ).prefetch_related(
        'sections',
    ).get(pk=specification_id)


def get_specification_for_task_creation(specification_id):
    return Specification.objects.select_for_update().get(
        pk=specification_id,
    )


def get_specification_item(item_id):
    return SpecificationItem.objects.select_related(
        'specification',
        'task_detail',
        'task_detail__task',
    ).get(pk=item_id)


def get_specification_section(section_id):
    return SpecificationSection.objects.select_related(
        'specification',
    ).get(pk=section_id)


def next_section_position(specification):
    return (
        specification.sections.aggregate(max_position=Max('position'))[
            'max_position'
        ]
        or 0
    ) + 1


def has_transferred_items(specification):
    return specification.items.filter(task_detail__isnull=False).exists()


def list_items_for_transfer(specification):
    return list(
        specification.items.select_related('task_detail').order_by(
            'position',
            'pk',
        )
    )


def has_task_detail(item):
    return item.task_detail_id is not None
