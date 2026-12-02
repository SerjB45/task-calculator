from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render

from ..forms import (
    TaskAssignmentForm,
    TaskDetailForm,
    TaskDetailFilterForm,
    StageEstimateForm,
    TaskEditForm,
    TaskForm,
    TaskListFilterForm,
)
from .. import repositories
from ..models import Task, TaskDetail
from ..permissions import can_edit_task
from ..reports import build_task_workload_report
from ..services import (
    assign_task as assign_task_service,
    claim_task as claim_task_service,
    calculate_stage_estimate,
    create_task_detail,
    create_task_with_methodology,
    delete_task as delete_task_service,
    delete_task_detail,
    get_editable_task,
    update_task as update_task_service,
    update_task_detail,
    save_stage_estimate,
)
from task_tracking import repositories as task_tracking_repositories
from task_tracking.services import (
    change_task_detail_status,
    change_task_status,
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
    detail_filter_form = TaskDetailFilterForm(request.GET or None)
    detail_filters = (
        detail_filter_form.cleaned_data
        if detail_filter_form.is_valid()
        else {}
    )
    try:
        task = repositories.get_task_details_page(pk, detail_filters)
    except Task.DoesNotExist as error:
        raise Http404 from error
    details = list(task.details.all())
    calculation_rules = repositories.get_task_detail_calculation_rules(
        task,
        details,
    )
    for detail in details:
        detail.calculation_rule = calculation_rules.get(detail.stage)
        detail.can_work_on_detail = (
            can_edit_task(request.user, task)
            or detail.assigned_to_id == request.user.pk
            or (
                detail.assigned_to_id is None
                and task.assigned_to_id == request.user.pk
            )
        )
        detail.can_view_time_entries = (
            detail.can_work_on_detail
            or any(
                entry.logged_by_id == request.user.pk
                for entry in detail.time_entries.all()
            )
        )
    return render(
        request,
        'calculator/task_details.html',
        {
            'task': task,
            'details': details,
            'detail_filter_form': detail_filter_form,
            'can_edit_task': can_edit_task(request.user, task),
            'can_view_status_history': (
                can_edit_task(request.user, task)
                or task.details.filter(
                    assigned_to_id=request.user.pk,
                ).exists()
            ),
            'status_history_count': (
                task.status_history.count()
                + task_tracking_repositories.get_task_detail_status_history(
                    task.pk,
                ).count()
            ),
        },
    )


@login_required
def detail_details(request, pk):
    try:
        detail = repositories.get_task_detail(pk)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error
    return render(
        request,
        'calculator/detail_details.html',
        {
            'detail': detail,
            'can_edit_task': can_edit_task(request.user, detail.task),
            'can_log_time': (
                can_edit_task(request.user, detail.task)
                or detail.assigned_to_id == request.user.pk
                or (
                    detail.assigned_to_id is None
                    and detail.task.assigned_to_id == request.user.pk
                )
            ),
            'can_view_time_entries': (
                can_edit_task(request.user, detail.task)
                or detail.assigned_to_id == request.user.pk
                or (
                    detail.assigned_to_id is None
                    and detail.task.assigned_to_id == request.user.pk
                )
                or detail.time_entries.filter(
                    logged_by_id=request.user.pk,
                ).exists()
            ),
        },
    )


@login_required
def calculate_detail_estimate(request, pk):
    if request.method not in ('GET', 'POST'):
        raise PermissionDenied
    try:
        detail = repositories.get_task_detail(pk)
    except TaskDetail.DoesNotExist as error:
        raise Http404 from error
    if not can_edit_task(request.user, detail.task):
        raise PermissionDenied
    calculation_rule = repositories.get_task_detail_calculation_rule(detail)
    if (
        calculation_rule is None
        or calculation_rule.calculation_type
        == calculation_rule.CalculationType.MANUAL
    ):
        messages.info(
            request,
            'Для этого этапа нет автоматического правила; '
            'укажите оценку вручную.',
        )
        return redirect('edit_detail', pk=detail.pk)

    base_hours = repositories.get_task_base_estimate(detail)
    form = StageEstimateForm(
        request.POST or None,
        calculation_rule=calculation_rule,
        base_hours=base_hours,
        initial={
            'estimated_time': detail.estimated_time,
            **detail.estimate_inputs,
        },
    )
    calculated = False
    if request.method == 'POST' and form.is_valid():
        action = request.POST.get('action')
        if action == 'calculate':
            try:
                estimate = calculate_stage_estimate(
                    calculation_rule,
                    form.cleaned_data,
                    repositories.get_task_estimated_total_excluding_detail(
                        detail,
                    ),
                )
            except ValueError as error:
                form.add_error(None, str(error))
            else:
                posted_data = request.POST.copy()
                posted_data['estimated_time'] = str(estimate)
                form = StageEstimateForm(
                    posted_data,
                    calculation_rule=calculation_rule,
                    base_hours=base_hours,
                )
                calculated = True
        elif action == 'save':
            estimated_time = form.cleaned_data.get('estimated_time')
            if estimated_time is None:
                form.add_error(
                    'estimated_time',
                    'Укажите или рассчитайте плановую оценку.',
                )
            else:
                save_stage_estimate(
                    detail,
                    estimated_time,
                    form.cleaned_data,
                    request.user,
                )
                messages.success(
                    request,
                    'Плановая оценка этапа сохранена.',
                )
                return redirect('task_details', pk=detail.task_id)
        else:
            form.add_error(None, 'Неизвестное действие.')

    return render(
        request,
        'calculator/calculate_detail_estimate.html',
        {
            'detail': detail,
            'form': form,
            'calculation_rule': calculation_rule,
            'base_hours_from_task': base_hours,
            'calculated': calculated,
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
    filter_form = TaskListFilterForm(request.GET or None)
    filters = filter_form.cleaned_data if filter_form.is_valid() else {}
    return render(
        request,
        'calculator/index.html',
        {
            'tasks': repositories.task_list(filters),
            'filter_form': filter_form,
        },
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
@transaction.atomic
def edit_task(request, pk):
    task = get_task_for_edit(request.user, pk)
    can_assign = request.user.is_manager or request.user.is_superuser

    if request.method == 'POST':
        form = TaskEditForm(
            request.POST,
            instance=task,
            can_assign=can_assign,
        )
        if form.is_valid():
            new_status = form.cleaned_data['status']
            status_comment = form.cleaned_data['status_comment']
            updated_task = form.save(commit=False)
            updated_task.status = task.status
            update_task_service(updated_task, request.user)
            if (
                can_assign
                and form.cleaned_data['assigned_to']
                != task.assigned_to
            ):
                assign_task_service(
                    updated_task,
                    form.cleaned_data['assigned_to'],
                    request.user,
                )
            if new_status != task.status:
                change_task_status(
                    task.pk,
                    new_status,
                    request.user,
                    status_comment,
                )
            return redirect('task_details', pk=task.id)
    else:
        form = TaskEditForm(instance=task, can_assign=can_assign)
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
    original_status = detail.status

    if request.method == 'POST':
        form = TaskDetailForm(request.POST, instance=detail)
        if form.is_valid():
            new_status = form.cleaned_data['status']
            updated_detail = form.save(commit=False)
            updated_detail.status = original_status
            update_task_detail(updated_detail, request.user)
            if new_status != original_status:
                change_task_detail_status(
                    detail.pk,
                    new_status,
                    request.user,
                )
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
