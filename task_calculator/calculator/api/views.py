from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render

from ..forms import (
    TaskAssignmentForm,
    TaskDetailForm,
    TaskForm,
)
from .. import repositories
from ..models import Task, TaskDetail
from ..permissions import can_edit_task
from ..reports import build_task_workload_report
from ..services import (
    assign_task as assign_task_service,
    claim_task as claim_task_service,
    create_task_detail,
    create_task_with_methodology,
    delete_task as delete_task_service,
    delete_task_detail,
    get_editable_task,
    update_task as update_task_service,
    update_task_detail,
)


def get_task_for_edit(user, pk):
    try:
        return get_editable_task(user, pk)
    except Task.DoesNotExist as error:
        raise Http404 from error


@login_required
def create_task(request):
    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            new_object = create_task_with_methodology(
                form.save(commit=False),
                request.user,
            )
            return redirect('task_details', pk=new_object.id)
    else:
        form = TaskForm()
    return render(
        request,
        'calculator/create_task.html',
        {'form': form},
    )


@login_required
def add_detail(request, pk):
    task = get_task_for_edit(request.user, pk)
    if request.method == 'POST':
        form = TaskDetailForm(request.POST)
        if form.is_valid():
            create_task_detail(
                task=task,
                actor=request.user,
                **form.cleaned_data,
            )
            return redirect('task_details', pk=task.pk)
    else:
        form = TaskDetailForm()
    return render(
        request,
        'calculator/add_detail.html',
        {'form': form, 'task': task},
    )


@login_required
def task_details(request, pk):
    try:
        task = repositories.get_task_details_page(pk)
    except Task.DoesNotExist as error:
        raise Http404 from error
    details = task.details.all()
    return render(
        request,
        'calculator/task_details.html',
        {
            'task': task,
            'details': details,
            'can_edit_task': can_edit_task(request.user, task),
            'assignment_form': TaskAssignmentForm(
                initial={'assigned_to': task.assigned_to_id}
            ) if request.user.is_manager or request.user.is_superuser else None,
        },
    )


@login_required
def export_task_report(request, pk):
    try:
        task = repositories.get_task_for_report(pk)
    except Task.DoesNotExist as error:
        raise Http404 from error
    report = build_task_workload_report(task, list(task.details.all()))

    response = HttpResponse(
        report,
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        ),
    )
    response['Content-Disposition'] = (
        f'attachment; filename="task-{task.pk}-workload-report.xlsx"'
    )
    return response


@login_required
def index(request):
    return render(
        request,
        'calculator/index.html',
        {'tasks': repositories.task_list()},
    )


@login_required
def delete_task(request, pk):
    task = get_task_for_edit(request.user, pk)

    if request.method == 'POST':
        delete_task_service(task)
        return redirect('index')
    return render(
        request,
        'shared/delete_confirmation.html',
        {'object': task},
    )


@login_required
def edit_task(request, pk):
    task = get_task_for_edit(request.user, pk)

    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            update_task_service(form.save(commit=False), request.user)
            return redirect('task_details', pk=task.id)
    else:
        form = TaskForm(instance=task)
    return render(
        request,
        'calculator/edit_task.html',
        {'form': form, 'task': task},
    )


@login_required
def delete_detail(request, pk):
    try:
        detail = repositories.get_task_detail(pk)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error
    task_id = detail.task_id

    get_task_for_edit(request.user, task_id)

    if request.method == 'POST':
        delete_task_detail(detail, request.user)
        return redirect('task_details', pk=task_id)
    return render(
        request,
        'shared/delete_confirmation.html',
        {'object': detail},
    )


@login_required
def edit_detail(request, pk):
    try:
        detail = repositories.get_task_detail(pk)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error

    get_task_for_edit(request.user, detail.task_id)

    if request.method == 'POST':
        form = TaskDetailForm(request.POST, instance=detail)
        if form.is_valid():
            update_task_detail(form.save(commit=False), request.user)
            return redirect('task_details', pk=detail.task.id)
    else:
        form = TaskDetailForm(instance=detail)
    return render(
        request,
        'calculator/edit_detail.html',
        {'form': form, 'detail': detail},
    )


@login_required
def assign_task(request, pk):
    if request.method != 'POST':
        raise PermissionDenied
    if not (request.user.is_manager or request.user.is_superuser):
        raise PermissionDenied

    try:
        task = repositories.get_task_for_assignment(pk)
    except Task.DoesNotExist as error:
        raise Http404 from error
    form = TaskAssignmentForm(request.POST)
    if form.is_valid():
        assign_task_service(
            task,
            form.cleaned_data['assigned_to'],
            request.user,
        )
        messages.success(request, 'Исполнитель задачи обновлен.')
        return redirect('task_details', pk=task.pk)
    messages.error(request, 'Выберите действующего пользователя.')
    return redirect('task_details', pk=task.pk)


@login_required
def claim_task(request, pk):
    if request.method != 'POST':
        raise PermissionDenied
    try:
        task = repositories.get_task_for_assignment(pk)
    except Task.DoesNotExist as error:
        raise Http404 from error
    claimed = claim_task_service(task.pk, request.user)
    if claimed:
        messages.success(request, 'Вы назначены исполнителем задачи.')
    elif task.assigned_to_id == request.user.id:
        messages.info(request, 'Вы уже назначены исполнителем этой задачи.')
    else:
        messages.warning(
            request,
            'Задача уже назначена другому исполнителю.',
        )
    return redirect('task_details', pk=task.pk)
