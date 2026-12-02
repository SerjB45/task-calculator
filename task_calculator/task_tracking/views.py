from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import redirect, render

from calculator import repositories as calculator_repositories
from calculator.models import Task, TaskDetail
from calculator.permissions import can_edit_task

from . import repositories
from .forms import (
    TaskDetailStatusForm,
    TaskStatusForm,
    TimeEntryCorrectionForm,
    TimeEntryForm,
)
from .models import TimeEntry
from .services import (
    change_task_detail_status,
    change_task_status,
    correct_time_entry,
    delete_time_entry,
    log_time,
)


def _can_log_time(user, detail):
    return (
        can_edit_task(user, detail.task)
        or detail.assigned_to_id == user.pk
        or (
            detail.assigned_to_id is None
            and detail.task.assigned_to_id == user.pk
        )
    )


@login_required
def change_status(request, task_id):
    if request.method != 'POST':
        raise PermissionDenied
    try:
        task = calculator_repositories.get_task_for_editing(task_id)
    except Task.DoesNotExist as error:
        raise Http404 from error
    form = TaskStatusForm(request.POST, task=task)
    if form.is_valid():
        try:
            _, changed = change_task_status(
                task_id,
                form.cleaned_data['status'],
                request.user,
                form.cleaned_data['comment'],
            )
        except PermissionDenied:
            raise
        except Task.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            if changed:
                messages.success(request, 'Статус задачи обновлен.')
            else:
                messages.info(request, 'Этот статус уже установлен.')
    else:
        messages.error(request, 'Выберите корректный статус задачи.')
    return redirect('task_details', pk=task_id)


@login_required
def status_history(request, task_id):
    try:
        task = calculator_repositories.get_task_details_page(task_id)
    except Task.DoesNotExist as error:
        raise Http404 from error
    if not (
        can_edit_task(request.user, task)
        or task.details.filter(assigned_to=request.user).exists()
    ):
        raise PermissionDenied
    return render(
        request,
        'task_tracking/status_history.html',
        {
            'task': task,
            'history': repositories.get_status_history(task_id),
            'stage_history': repositories.get_task_detail_status_history(
                task_id,
            ),
        },
    )


@login_required
def add_time_entry(request, task_detail_id):
    if request.method not in ('GET', 'POST'):
        raise PermissionDenied
    try:
        detail = calculator_repositories.get_task_detail(task_detail_id)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error
    can_log = _can_log_time(request.user, detail)
    can_view = (
        can_log
        or detail.time_entries.filter(
            logged_by_id=request.user.pk,
        ).exists()
    )
    if not can_view:
        raise PermissionDenied

    if request.method == 'POST' and not can_log:
        raise PermissionDenied

    form = TimeEntryForm(request.POST or None)
    if request.method == 'GET':
        return render(
            request,
            'task_tracking/time_entry_list.html',
            {
                'detail': detail,
                'entries': repositories.list_detail_time_entries(detail.pk),
                'form': form,
                'can_edit_task': can_edit_task(request.user, detail.task),
                'can_log_time': can_log,
            },
        )

    if form.is_valid():
        try:
            log_time(
                detail.pk,
                form.cleaned_data['duration'],
                form.cleaned_data['note'],
                request.user,
            )
        except PermissionDenied:
            raise
        except TaskDetail.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, 'Затраченное время зафиксировано.')
    else:
        messages.error(
            request,
            'Укажите корректное время больше нуля: '
            + '; '.join(
                error
                for errors in form.errors.values()
                for error in errors
            ),
        )
    if form.is_valid():
        return redirect('add_time_entry', task_detail_id=detail.pk)
    return render(
        request,
        'task_tracking/time_entry_list.html',
        {
            'detail': detail,
            'entries': repositories.list_detail_time_entries(detail.pk),
            'form': form,
            'can_edit_task': can_edit_task(request.user, detail.task),
            'can_log_time': can_log,
        },
    )


@login_required
def change_detail_status(request, task_detail_id):
    if request.method != 'POST':
        raise PermissionDenied
    try:
        detail = calculator_repositories.get_task_detail(task_detail_id)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error
    form = TaskDetailStatusForm(request.POST)
    if form.is_valid():
        try:
            _, changed = change_task_detail_status(
                detail.pk,
                form.cleaned_data['status'],
                request.user,
                form.cleaned_data['comment'],
            )
        except PermissionDenied:
            raise
        except TaskDetail.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            if changed:
                messages.success(request, 'Статус этапа обновлен.')
            else:
                messages.info(request, 'Этот статус уже установлен.')
    else:
        messages.error(request, 'Выберите корректный статус этапа.')
    return redirect('task_details', pk=detail.task_id)


def _can_correct_time_entry(user, entry):
    return (
        can_edit_task(user, entry.task_detail.task)
        or entry.logged_by_id == user.pk
    )


@login_required
def edit_time_entry(request, entry_id):
    try:
        entry = repositories.get_time_entry(entry_id)
    except TimeEntry.DoesNotExist as error:
        raise Http404 from error
    if not _can_correct_time_entry(request.user, entry):
        raise PermissionDenied
    form = TimeEntryCorrectionForm(
        request.POST or None,
        initial={'duration': entry.duration, 'note': entry.note},
    )
    if request.method == 'POST' and form.is_valid():
        try:
            correct_time_entry(
                entry.pk,
                form.cleaned_data['duration'],
                form.cleaned_data['note'],
                request.user,
            )
        except PermissionDenied:
            raise
        except TimeEntry.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            form.add_error(None, error.message)
        else:
            messages.success(request, 'Запись времени исправлена.')
            return redirect(
                'add_time_entry',
                task_detail_id=entry.task_detail_id,
            )
    return render(
        request,
        'task_tracking/time_entry_form.html',
        {'form': form, 'entry': entry},
    )


@login_required
def remove_time_entry(request, entry_id):
    if request.method != 'POST':
        raise PermissionDenied
    try:
        entry = repositories.get_time_entry(entry_id)
    except TimeEntry.DoesNotExist as error:
        raise Http404 from error
    if not _can_correct_time_entry(request.user, entry):
        raise PermissionDenied
    can_log = _can_log_time(request.user, entry.task_detail)
    task_detail_id = entry.task_detail_id
    task_id = entry.task_detail.task_id
    try:
        delete_time_entry(entry.pk, request.user)
    except PermissionDenied:
        raise
    except TimeEntry.DoesNotExist as error:
        raise Http404 from error
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, 'Запись времени удалена.')
    if can_log:
        return redirect('add_time_entry', task_detail_id=task_detail_id)
    return redirect('task_details', pk=task_id)
