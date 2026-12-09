from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render

from common.attachments import attachment_content_disposition
from calculator.permissions import can_edit_task

from .forms import (
    CreateTaskFromSpecificationForm,
    SpecificationForm,
    SpecificationItemForm,
    SpecificationListFilterForm,
    SpecificationSectionForm,
    TransferSpecificationForm,
)
from . import repositories
from .documents import build_specification_document
from .models import Specification, SpecificationItem, SpecificationSection
from .services import (
    RequiredSpecificationSectionError,
    SpecificationTaskAlreadyExistsError,
    can_manage_specification,
    create_task_from_specification,
    delete_specification,
    delete_specification_item,
    delete_specification_section,
    get_manageable_specification,
    save_specification,
    save_specification_item,
    save_specification_section,
    transfer_specification,
)


def _manageable_specification_or_404(user, pk):
    try:
        return get_manageable_specification(user, pk)
    except Specification.DoesNotExist as error:
        raise Http404 from error


@login_required
def specification_list(request):
    filter_form = SpecificationListFilterForm(request.GET or None)
    filters = filter_form.cleaned_data if filter_form.is_valid() else {}
    return render(
        request,
        'specifications/specification_list.html',
        {
            'specifications': repositories.list_specifications(
                user=request.user,
                filters=filters,
            ),
            'filter_form': filter_form,
        },
    )


@login_required
def specification_create(request):
    form = SpecificationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        specification = form.save(commit=False)
        save_specification(specification, request.user, is_new=True)
        messages.success(request, 'Спецификация создана.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/specification_form.html',
        {'form': form},
    )


@login_required
def specification_detail(request, pk):
    try:
        specification = repositories.get_specification(pk)
    except Specification.DoesNotExist as error:
        raise Http404 from error
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    return render(
        request,
        'specifications/specification_detail.html',
        {'specification': specification},
    )


@login_required
def specification_create_task(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    if specification.task_id:
        messages.info(request, 'Для этой спецификации задача уже создана.')
        return redirect('task_details', pk=specification.task_id)
    if specification.transferred_at:
        messages.warning(
            request,
            'Для этой спецификации задача уже создавалась. '
            'Повторное создание запрещено.',
        )
        return redirect('specification_detail', pk=specification.pk)

    form = CreateTaskFromSpecificationForm(
        request.POST or None,
        initial={'title': specification.title},
        specification=specification,
    )
    if request.method == 'POST' and form.is_valid():
        task = form.save(commit=False)
        try:
            task = create_task_from_specification(
                specification.pk,
                task,
                form.cleaned_data['development_stage'],
                request.user,
            )
        except SpecificationTaskAlreadyExistsError:
            specification.refresh_from_db()
            messages.info(
                request,
                'Для этой спецификации задача уже создавалась.',
            )
            if specification.task_id:
                return redirect('task_details', pk=specification.task_id)
            return redirect('specification_detail', pk=specification.pk)
        messages.success(
            request,
            'Задача создана из спецификации, ее пункты добавлены в этапы.',
        )
        return redirect('task_details', pk=task.pk)
    return render(
        request,
        'specifications/create_task.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_edit(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    form = SpecificationForm(
        request.POST or None,
        instance=specification,
    )
    if request.method == 'POST' and form.is_valid():
        specification = form.save(commit=False)
        save_specification(specification, request.user)
        messages.success(request, 'Спецификация обновлена.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/specification_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_delete(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    if repositories.has_transferred_items(specification):
        messages.error(
            request,
            'Нельзя удалить спецификацию после переноса пунктов '
            'в калькулятор.',
        )
        return redirect('specification_detail', pk=specification.pk)
    if request.method == 'POST':
        delete_specification(specification)
        messages.success(request, 'Спецификация удалена.')
        return redirect('specification_list')
    return render(
        request,
        'shared/delete_confirmation.html',
        {'object': specification},
    )


@login_required
def specification_item_create(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    form = SpecificationItemForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.specification = specification
        save_specification_item(item, request.user, is_new=True)
        messages.success(request, 'Пункт добавлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/item_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_item_edit(request, pk):
    try:
        item = repositories.get_specification_item(pk)
    except SpecificationItem.DoesNotExist as error:
        raise Http404 from error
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
        save_specification_item(item, request.user)
        messages.success(request, 'Пункт обновлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/item_form.html',
        {'form': form, 'specification': specification, 'item': item},
    )


@login_required
def specification_item_delete(request, pk):
    try:
        item = repositories.get_specification_item(pk)
    except SpecificationItem.DoesNotExist as error:
        raise Http404 from error
    specification = item.specification
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    if repositories.has_task_detail(item):
        messages.error(
            request,
            'Нельзя удалить перенесенный пункт. Удалите или отвяжите его '
            'в карточке задачи сначала.',
        )
        return redirect('specification_detail', pk=specification.pk)
    if request.method == 'POST':
        delete_specification_item(item)
        messages.success(request, 'Пункт удален.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'shared/delete_confirmation.html',
        {'object': item},
    )


@login_required
def specification_section_create(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    form = SpecificationSectionForm(
        request.POST or None,
        initial={
            'title': '',
            'position': repositories.next_section_position(specification),
        },
    )
    if request.method == 'POST' and form.is_valid():
        section = form.save(commit=False)
        section.specification = specification
        section.section_type = SpecificationSection.SectionType.CUSTOM
        save_specification_section(section, request.user, is_new=True)
        messages.success(request, 'Раздел добавлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/section_form.html',
        {'form': form, 'specification': specification},
    )


@login_required
def specification_section_edit(request, pk):
    try:
        section = repositories.get_specification_section(pk)
    except SpecificationSection.DoesNotExist as error:
        raise Http404 from error
    specification = section.specification
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    form = SpecificationSectionForm(
        request.POST or None,
        instance=section,
    )
    if request.method == 'POST' and form.is_valid():
        section = form.save(commit=False)
        save_specification_section(section, request.user)
        messages.success(request, 'Раздел обновлен.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'specifications/section_form.html',
        {
            'form': form,
            'section': section,
            'specification': specification,
        },
    )


@login_required
def specification_section_delete(request, pk):
    try:
        section = repositories.get_specification_section(pk)
    except SpecificationSection.DoesNotExist as error:
        raise Http404 from error
    specification = section.specification
    if not can_manage_specification(request.user, specification):
        raise PermissionDenied
    if section.section_type == SpecificationSection.SectionType.TECH_STACK:
        messages.error(request, 'Раздел «Технологический стек» обязателен.')
        return redirect('specification_detail', pk=specification.pk)
    if request.method == 'POST':
        try:
            delete_specification_section(section)
        except RequiredSpecificationSectionError:
            messages.error(
                request,
                'Раздел «Технологический стек» обязателен.',
            )
            return redirect('specification_detail', pk=specification.pk)
        messages.success(request, 'Раздел удален.')
        return redirect('specification_detail', pk=specification.pk)
    return render(
        request,
        'shared/delete_confirmation.html',
        {'object': section},
    )


@login_required
def specification_transfer(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    if specification.transferred_at and not specification.task_id:
        messages.warning(
            request,
            'Для этой спецификации задача уже создавалась. '
            'Повторное связывание запрещено.',
        )
        return redirect('specification_detail', pk=specification.pk)
    form = TransferSpecificationForm(
        request.POST or None,
        user=request.user,
        specification=specification,
    )
    if request.method == 'POST' and form.is_valid():
        task = form.cleaned_data['task']
        try:
            transferred = transfer_specification(
                specification,
                task,
                form.cleaned_data['development_stage'],
                request.user,
            )
        except SpecificationTaskAlreadyExistsError:
            messages.warning(
                request,
                'Для этой спецификации уже связана другая задача.',
            )
            return redirect('specification_detail', pk=specification.pk)
        if not transferred:
            messages.error(
                request,
                'Добавьте хотя бы один пункт перед переносом.',
            )
            return redirect('specification_detail', pk=specification.pk)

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
    specification = _manageable_specification_or_404(request.user, pk)
    document = build_specification_document(specification)
    response = HttpResponse(
        document,
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document'
        ),
    )
    response['Content-Disposition'] = attachment_content_disposition(
        f'ФС {specification.pk} - {specification.title}.docx',
    )
    return response
