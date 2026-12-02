from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render

from calculator.permissions import can_edit_task

from .forms import (
    SpecificationForm,
    SpecificationItemForm,
    TransferSpecificationForm,
)
from . import repositories
from .documents import build_specification_document
from .models import Specification, SpecificationItem
from .services import (
    TransferredSpecificationError,
    can_manage_specification,
    delete_specification,
    delete_specification_item,
    get_manageable_specification,
    save_specification,
    save_specification_item,
    transfer_specification,
)


def _manageable_specification_or_404(user, pk):
    try:
        return get_manageable_specification(user, pk)
    except Specification.DoesNotExist as error:
        raise Http404 from error


@login_required
def specification_list(request):
    return render(
        request,
        'specifications/specification_list.html',
        {'specifications': repositories.list_specifications(user=request.user)},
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
        'specifications/delete_confirmation.html',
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
        'specifications/delete_confirmation.html',
        {'object': item},
    )


@login_required
def specification_transfer(request, pk):
    specification = _manageable_specification_or_404(request.user, pk)
    form = TransferSpecificationForm(
        request.POST or None,
        user=request.user,
        specification=specification,
    )
    if request.method == 'POST' and form.is_valid():
        task = form.cleaned_data['task']
        transferred = transfer_specification(
            specification,
            task,
            form.cleaned_data['development_stage'],
            request.user,
        )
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
    response['Content-Disposition'] = (
        f'attachment; filename="specification-{specification.pk}.docx"'
    )
    return response
