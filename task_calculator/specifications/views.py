from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from calculator.models import TaskDetail
from calculator.permissions import can_edit_task

from .forms import (
    SpecificationForm,
    SpecificationItemForm,
    TransferSpecificationForm,
    synchronize_specification_item,
)
from .models import Specification, SpecificationItem


def can_manage_specification(user, specification):
    return (
        user.is_superuser
        or user.is_manager
        or specification.created_by_id == user.id
    )


def get_manageable_specification(user, pk):
    specification = get_object_or_404(
        Specification.objects.select_related('task', 'created_by'),
        pk=pk,
    )
    if not can_manage_specification(user, specification):
        raise PermissionDenied
    return specification


@login_required
def specification_list(request):
    specifications = Specification.objects.select_related(
        'task', 'created_by'
    ).annotate(item_count=Count('items'))
    if not (request.user.is_manager or request.user.is_superuser):
        specifications = specifications.filter(created_by=request.user)
    return render(
        request,
        'specifications/specification_list.html',
        {'specifications': specifications},
    )


@login_required
def specification_create(request):
    form = SpecificationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        specification = form.save(commit=False)
        specification.created_by = request.user
        specification.updated_by = request.user
        specification.save()
        messages.success(request, 'Спецификация создана.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/specification_form.html',
        {'form': form},
    )


@login_required
def specification_detail(request, pk):
    specification = get_object_or_404(
        Specification.objects.select_related(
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
        ),
        pk=pk,
    )
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    return render(
        request,
        'specifications/specification_detail.html',
        {'specification': specification},
    )


@login_required
def specification_edit(request, pk):
    specification = get_manageable_specification(request.user, pk)
    form = SpecificationForm(
        request.POST or None,
        instance=specification,
    )
    if request.method == 'POST' and form.is_valid():
        specification = form.save(commit=False)
        specification.updated_by = request.user
        specification.save()
        messages.success(request, 'Спецификация обновлена.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/specification_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_delete(request, pk):
    specification = get_manageable_specification(request.user, pk)
    if specification.items.filter(task_detail__isnull=False).exists():
        messages.error(
            request,
            'Нельзя удалить спецификацию после переноса пунктов '
            'в калькулятор.',
        )
        return redirect('specification_detail', pk=specification.pk)
    if request.method == 'POST':
        specification.delete()
        messages.success(request, 'Спецификация удалена.')
        return redirect('specification_list')
    return render(
        request,
        'specifications/delete_confirmation.html',
        {'object': specification},
    )


@login_required
def specification_item_create(request, pk):
    specification = get_manageable_specification(request.user, pk)
    form = SpecificationItemForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.specification = specification
        item.created_by = request.user
        item.updated_by = request.user
        item.save()
        messages.success(request, 'Пункт добавлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/item_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_item_edit(request, pk):
    item = get_object_or_404(
        SpecificationItem.objects.select_related('specification'),
        pk=pk,
    )
    specification = item.specification
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    if item.task_detail_id and not can_edit_task(
        request.user,
        item.task_detail.task,
    ):
        raise PermissionDenied
    form = SpecificationItemForm(request.POST or None, instance=item)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.updated_by = request.user
        item.save()
        if item.task_detail_id:
            synchronize_specification_item(item, request.user)
        messages.success(request, 'Пункт обновлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/item_form.html',
        {'form': form, 'specification': specification, 'item': item},
    )


@login_required
def specification_item_delete(request, pk):
    item = get_object_or_404(
        SpecificationItem.objects.select_related('specification'),
        pk=pk,
    )
    specification = item.specification
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    if item.task_detail_id:
        messages.error(
            request,
            'Нельзя удалить перенесенный пункт. Удалите или отвяжите его '
            'в карточке задачи сначала.',
        )
        return redirect('specification_detail', pk=specification.pk)
    if request.method == 'POST':
        item.delete()
        messages.success(request, 'Пункт удален.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/delete_confirmation.html',
        {'object': item},
    )


@login_required
def specification_transfer(request, pk):
    specification = get_manageable_specification(request.user, pk)
    form = TransferSpecificationForm(
        request.POST or None,
        user=request.user,
        specification=specification,
    )
    if request.method == 'POST' and form.is_valid():
        items = list(specification.items.all())
        if not items:
            messages.error(
                request,
                'Добавьте хотя бы один пункт перед переносом.',
            )
            return redirect('specification_detail', pk=specification.pk)

        with transaction.atomic():
            task = form.cleaned_data['task']
            development_stage = form.cleaned_data['development_stage']
            for item in items:
                if item.task_detail_id:
                    detail = item.task_detail
                    detail.task = task
                    detail.name_stage_task = development_stage
                    detail.stage = item.title
                    detail.description = item.description
                    detail.updated_by = request.user
                    detail.save()
                else:
                    detail = TaskDetail.objects.create(
                        task=task,
                        stage=item.title,
                        description=item.description,
                        name_stage_task=development_stage,
                        estimated_time=None,
                        time_spent=0,
                        created_by=request.user,
                        updated_by=request.user,
                    )
                    item.task_detail = detail
                    item.updated_by = request.user
                    item.save(update_fields=(
                        'task_detail',
                        'updated_by',
                        'updated_at',
                    ))
            specification.task = task
            specification.transferred_at = timezone.now()
            specification.updated_by = request.user
            specification.save(update_fields=(
                'task',
                'transferred_at',
                'updated_by',
                'updated_at',
            ))

        messages.success(
            request,
            'Пункты спецификации перенесены в задачу. Укажите плановые '
            'трудозатраты в карточке этапов.',
        )
        return redirect('task_details', pk=specification.task_id)
    return render(
        request,
        'specifications/transfer_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_export_docx(request, pk):
    specification = get_manageable_specification(request.user, pk)
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)

    normal_style = document.styles['Normal']
    normal_style.font.name = 'Arial'
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = RGBColor(40, 48, 62)
    document.core_properties.title = specification.title
    document.core_properties.subject = 'Спецификация на разработку'
    document.core_properties.author = str(
        specification.created_by or 'Не указан'
    )
    document.core_properties.keywords = 'спецификация, техническое задание'
    for style_name in ('Heading 1', 'Heading 2'):
        style = document.styles[style_name]
        style.font.name = 'Arial'
        style.font.color.rgb = RGBColor(36, 59, 107)

    header = section.header.paragraphs[0]
    header.text = 'СПЕЦИФИКАЦИЯ НА РАЗРАБОТКУ'
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.runs[0].font.size = Pt(8)
    header.runs[0].font.color.rgb = RGBColor(101, 112, 135)

    title = document.add_heading('Техническое задание', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle = document.add_paragraph(specification.title)
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.runs[0].bold = True
    subtitle.runs[0].font.size = Pt(16)

    metadata = document.add_table(rows=0, cols=2)
    metadata.style = 'Light Shading Accent 1'
    metadata_rows = (
        ('Номер документа', f'SP-{specification.pk:04d}'),
        ('Дата формирования', timezone.localtime().strftime('%d.%m.%Y')),
        ('Заказчик / задача', (
            specification.task.customer or specification.task.title
            if specification.task else 'Не указано'
        )),
        ('Методика оценки', (
            str(specification.task.methodology)
            if specification.task and specification.task.methodology
            else 'Будет определена в калькуляторе'
        )),
        ('Автор', str(specification.created_by or 'Не указан')),
    )
    for label, value in metadata_rows:
        cells = metadata.add_row().cells
        cells[0].text = label
        cells[1].text = value
        cells[0].width = Inches(2)
        cells[1].width = Inches(4.8)
        cells[0].paragraphs[0].runs[0].bold = True

    document.add_heading('1. Общие сведения', level=1)
    document.add_paragraph(specification.description)
    document.add_paragraph(
        'Документ описывает требуемые изменения и служит основой для '
        'детализации и оценки работ в калькуляторе трудозатрат.'
    )

    document.add_heading('2. Требования к разработке', level=1)
    items = list(specification.items.all())
    if items:
        for index, item in enumerate(items, start=1):
            document.add_heading(
                f'2.{index}. {item.title}',
                level=2,
            )
            document.add_paragraph(item.description)
    else:
        document.add_paragraph(
            'Пункты требований не добавлены.',
            style='Intense Quote',
        )

    document.add_heading('3. Оценка трудозатрат', level=1)
    if specification.task_id:
        details = list(
            specification.items.select_related('task_detail').filter(
                task_detail__isnull=False
            )
        )
        if details:
            estimate_table = document.add_table(rows=1, cols=2)
            estimate_table.style = 'Light Shading Accent 1'
            estimate_table.rows[0].cells[0].text = 'Пункт'
            estimate_table.rows[0].cells[1].text = 'Плановая оценка, ч'
            total = 0
            for item in details:
                cells = estimate_table.add_row().cells
                cells[0].text = item.title
                value = item.task_detail.estimated_time
                cells[1].text = (
                    f'{value:.2f}' if value is not None else 'Не оценено'
                )
                if value is not None:
                    total += value
            cells = estimate_table.add_row().cells
            cells[0].text = 'Итого'
            cells[1].text = f'{total:.2f}'
        else:
            document.add_paragraph(
                'Пункты еще не перенесены в калькулятор.'
            )
    else:
        document.add_paragraph(
            'Оценка будет заполнена после переноса пунктов в калькулятор.'
        )

    document.add_heading('4. Согласование', level=1)
    approvals = document.add_table(rows=2, cols=2)
    approvals.style = 'Table Grid'
    approvals.cell(0, 0).text = 'Роль'
    approvals.cell(0, 1).text = 'ФИО / подпись / дата'
    approvals.cell(1, 0).text = 'Заказчик'
    approvals.cell(1, 1).text = '\n'
    approvals.add_row().cells[0].text = 'Исполнитель'
    approvals.rows[-1].cells[1].text = '\n'

    footer = section.footer.paragraphs[0]
    footer.text = (
        f'Документ SP-{specification.pk:04d} · '
        'Сформирован системой учета трудозатрат'
    )
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.runs[0].font.size = Pt(8)

    output = BytesIO()
    document.save(output)
    response = HttpResponse(
        output.getvalue(),
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document'
        ),
    )
    response['Content-Disposition'] = (
        f'attachment; filename="specification-{specification.pk}.docx"'
    )
    return response
