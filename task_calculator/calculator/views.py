from decimal import Decimal
from io import BytesIO

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.views.generic import CreateView, DeleteView, UpdateView
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .forms import (
    InfoByRateForm,
    AdminUserCreationForm,
    TaskAssignmentForm,
    TaskDetailForm,
    TaskForm,
)
from .models import InfoByRate, Methodology, Task, TaskDetail
from .permissions import can_edit_task


def get_task_for_edit(user, pk):
    task = get_object_or_404(
        Task.objects.select_related('created_by', 'assigned_to'),
        pk=pk,
    )
    if not can_edit_task(user, task):
        raise PermissionDenied
    return task


@login_required
def create_task(request):
    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            form.instance.created_by = request.user
            form.instance.updated_by = request.user
            new_object = form.save()
            for stage in InfoByRate.objects.filter(
                methodology=new_object.methodology
            ):
                TaskDetail.objects.create(
                    task=new_object,
                    stage=stage.stage,
                    time_spent=0,
                    name_stage_task=stage.name_stage_info,
                    created_by=request.user,
                    updated_by=request.user,
                )
            return redirect('task_details', pk=new_object.id)
    else:
        form = TaskForm()
    return render(request, 'create_task.html', {'form': form})


@login_required
def create_user(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    if request.method == 'POST':
        form = AdminUserCreationForm(request.POST)
        if form.is_valid():
            new_user = form.save()
            messages.success(
                request,
                f'Пользователь «{new_user.username}» создан.',
            )
            return redirect('create_user')
    else:
        form = AdminUserCreationForm()

    return render(request, 'create_user.html', {'form': form})


@login_required
def add_detail(request, pk):
    task = get_task_for_edit(request.user, pk)
    if request.method == 'POST':
        form = TaskDetailForm(request.POST)
        if form.is_valid():
            detail = form.save(commit=False)
            detail.task = task
            detail.created_by = request.user
            detail.updated_by = request.user
            detail.save()
            return redirect('task_details', pk=task.pk)
    else:
        form = TaskDetailForm()
    return render(request, 'add_detail.html', {'form': form, 'task': task})


def task_details(request, pk):
    task = get_object_or_404(
        Task.objects.select_related(
            'methodology',
            'assigned_to',
            'created_by',
        ),
        pk=pk,
    )
    details = task.details.all().select_related('name_stage_task').order_by(
        'name_stage_task__numb', 'id'
    )
    return render(request, 'task_details.html',
                  {
                      'task': task,
                      'details': details,
                      'can_edit_task': can_edit_task(request.user, task),
                      'assignment_form': TaskAssignmentForm(
                          initial={'assigned_to': task.assigned_to_id}
                      ) if request.user.is_manager or request.user.is_superuser
                      else None,
                  })


def export_task_report(request, pk):
    task = get_object_or_404(
        Task.objects.select_related('methodology'),
        pk=pk,
    )
    details = list(
        task.details.select_related('name_stage_task').order_by(
            'name_stage_task__numb', 'id'
        )
    )

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = 'Сводный отчет'
    worksheet.sheet_view.showGridLines = False

    def write_text(row, column, value):
        cell = worksheet.cell(row=row, column=column, value=str(value))
        cell.data_type = 's'
        return cell

    worksheet.merge_cells('A1:C1')
    title_cell = worksheet['A1']
    title_cell.value = 'Сводный отчет по трудозатратам'
    title_cell.data_type = 's'
    title_cell.font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
    title_cell.fill = PatternFill('solid', fgColor='243B6B')
    title_cell.alignment = Alignment(vertical='center')
    worksheet.row_dimensions[1].height = 30

    metadata = (
        ('Задача', task.title),
        ('Заказчик', task.customer or '—'),
        ('Методика', str(task.methodology) if task.methodology else '—'),
        ('Создана', task.created_at.strftime('%d.%m.%Y %H:%M')),
        ('Тип данных', 'Фактически записанное время по этапам'),
    )
    for row_number, (label, value) in enumerate(metadata, start=3):
        label_cell = write_text(row_number, 1, label)
        label_cell.font = Font(bold=True)
        worksheet.merge_cells(
            start_row=row_number, start_column=2,
            end_row=row_number, end_column=3,
        )
        value_cell = write_text(row_number, 2, value)
        value_cell.alignment = Alignment(wrap_text=True, vertical='top')

    header_row = 9
    headers = ('Общий этап', 'Краткое описание этапа', 'Время, ч')
    for column, header in enumerate(headers, start=1):
        cell = write_text(header_row, column, header)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='3559D8')
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    worksheet.row_dimensions[header_row].height = 30

    total_time = Decimal('0')
    for row_number, detail in enumerate(details, start=header_row + 1):
        write_text(row_number, 1, detail.name_stage_task)
        write_text(row_number, 2, detail.stage)
        hours = Decimal(str(detail.time_spent))
        total_time += hours
        time_cell = worksheet.cell(
            row=row_number,
            column=3,
            value=float(hours),
        )
        time_cell.number_format = '0.00'
        for column in range(1, 4):
            worksheet.cell(
                row=row_number,
                column=column,
            ).alignment = Alignment(
                vertical='top',
                wrap_text=True,
            )

    total_row = header_row + len(details) + 1
    write_text(total_row, 2, 'Итого')
    total_cell = worksheet.cell(
        row=total_row,
        column=3,
        value=float(total_time),
    )
    total_cell.number_format = '0.00'
    for column in range(2, 4):
        cell = worksheet.cell(row=total_row, column=column)
        cell.font = Font(bold=True)
        cell.fill = PatternFill('solid', fgColor='E8EDFC')

    worksheet.column_dimensions['A'].width = 28
    worksheet.column_dimensions['B'].width = 64
    worksheet.column_dimensions['C'].width = 16
    worksheet.freeze_panes = f'A{header_row + 1}'
    worksheet.auto_filter.ref = (
        f'A{header_row}:C{header_row + len(details)}'
        if details else f'A{header_row}:C{header_row}'
    )
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.page_setup.orientation = 'landscape'
    worksheet.print_title_rows = f'1:{header_row}'

    for row_number in range(header_row + 1, total_row):
        worksheet.row_dimensions[row_number].height = 30

    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    response = HttpResponse(
        output.getvalue(),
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
    tasks = Task.objects.select_related(
        'created_by',
        'methodology',
        'assigned_to',
    ).all()
    context = {
        'tasks': tasks,
    }
    return render(request, 'index.html', context)


@login_required
def delete_task(request, pk):
    task = get_task_for_edit(request.user, pk)

    if request.method == 'POST':
        task.delete()
        return redirect('index')
    return render(request, 'delete_confirmation.html', {'object': task})


@login_required
def edit_task(request, pk):
    task = get_task_for_edit(request.user, pk)

    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            form.instance.updated_by = request.user
            form.save()
            return redirect('task_details', pk=task.id)
    else:
        form = TaskForm(instance=task)
    return render(request, 'edit_task.html', {'form': form, 'task': task})


@login_required
def delete_detail(request, pk):
    detail = get_object_or_404(TaskDetail, id=pk)
    task_id = detail.task.id

    get_task_for_edit(request.user, task_id)

    if request.method == 'POST':
        detail.updated_by = request.user
        detail.delete()
        return redirect('task_details', pk=task_id)
    return render(request, 'delete_confirmation.html', {'object': detail})


@login_required
def edit_detail(request, pk):
    detail = get_object_or_404(TaskDetail, id=pk)

    get_task_for_edit(request.user, detail.task_id)

    if request.method == 'POST':
        form = TaskDetailForm(request.POST, instance=detail)
        if form.is_valid():
            form.instance.updated_by = request.user
            form.save()
            return redirect('task_details', pk=detail.task.id)
    else:
        form = TaskDetailForm(instance=detail)
    return render(request, 'edit_detail.html',
                  {'form': form, 'detail': detail})


@login_required
def assign_task(request, pk):
    if request.method != 'POST':
        raise PermissionDenied
    if not (request.user.is_manager or request.user.is_superuser):
        raise PermissionDenied

    task = get_object_or_404(Task, pk=pk)
    form = TaskAssignmentForm(request.POST)
    if form.is_valid():
        task.assigned_to = form.cleaned_data['assigned_to']
        task.updated_by = request.user
        task.save(update_fields=(
            'assigned_to',
            'updated_by',
            'updated_at',
        ))
        messages.success(request, 'Исполнитель задачи обновлен.')
        return redirect('task_details', pk=task.pk)
    messages.error(request, 'Выберите действующего пользователя.')
    return redirect('task_details', pk=task.pk)


@login_required
def claim_task(request, pk):
    if request.method != 'POST':
        raise PermissionDenied
    task = get_object_or_404(Task, pk=pk)
    claimed = Task.objects.filter(
        pk=task.pk,
        assigned_to__isnull=True,
    ).update(
        assigned_to=request.user,
        updated_by=request.user,
        updated_at=timezone.now(),
    )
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


def info_by_rate(request):
    methodologies = Methodology.objects.order_by('name')
    selected_methodology_id = request.GET.get('methodology', '')
    info = InfoByRate.objects.all().select_related(
        'name_stage_info', 'methodology'
    )
    if selected_methodology_id:
        info = info.filter(methodology_id=selected_methodology_id)
    context = {
        'info': info,
        'methodologies': methodologies,
        'selected_methodology_id': selected_methodology_id,
    }
    return render(request, 'info_by_rate.html', context=context)


class ManagerRequiredMixin:
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_manager and not request.user.is_superuser:
            raise PermissionDenied(
                "У вас нет прав для доступа к этой странице.")
        return super().dispatch(request, *args, **kwargs)


class InfoByRateMixin:
    model = InfoByRate
    template_name = 'info_by_rate_form.html'
    success_url = '/info-by-rate/'

    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        return super().form_valid(form)


class InfoByRateCreateView(ManagerRequiredMixin, InfoByRateMixin, CreateView):
    form_class = InfoByRateForm


class InfoByRateDeleteView(ManagerRequiredMixin, InfoByRateMixin, DeleteView):
    template_name = 'delete_confirmation.html'


class InfoByRateUpdateView(ManagerRequiredMixin, InfoByRateMixin, UpdateView):
    form_class = InfoByRateForm
