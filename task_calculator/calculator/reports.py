from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


REPORT_TITLE_ROW = 1
REPORT_HEADER_ROW = 9


def build_task_workload_report(task, details):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = 'Сводный отчет'
    worksheet.sheet_view.showGridLines = False

    def write_text(row, column, value):
        cell = worksheet.cell(row=row, column=column, value=str(value))
        cell.data_type = 's'
        return cell

    worksheet.merge_cells(
        start_row=REPORT_TITLE_ROW,
        start_column=1,
        end_row=REPORT_TITLE_ROW,
        end_column=3,
    )
    title_cell = worksheet.cell(row=REPORT_TITLE_ROW, column=1)
    title_cell.value = 'Сводный отчет по трудозатратам'
    title_cell.data_type = 's'
    title_cell.font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
    title_cell.fill = PatternFill('solid', fgColor='243B6B')
    title_cell.alignment = Alignment(vertical='center')
    worksheet.row_dimensions[REPORT_TITLE_ROW].height = 30

    metadata = (
        ('Задача', task.title),
        ('Заказчик', task.customer or '—'),
        ('Методика', str(task.methodology) if task.methodology else '—'),
        ('Создана', task.created_at.strftime('%d.%m.%Y %H:%M')),
        ('Тип данных', 'Оцененное время по этапам'),
    )
    for row_number, (label, value) in enumerate(metadata, start=3):
        label_cell = write_text(row_number, 1, label)
        label_cell.font = Font(bold=True)
        worksheet.merge_cells(
            start_row=row_number,
            start_column=2,
            end_row=row_number,
            end_column=3,
        )
        value_cell = write_text(row_number, 2, value)
        value_cell.alignment = Alignment(wrap_text=True, vertical='top')

    for column, header in enumerate(
        ('Общий этап', 'Краткое описание этапа', 'Время, ч'),
        start=1,
    ):
        cell = write_text(REPORT_HEADER_ROW, column, header)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='3559D8')
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    worksheet.row_dimensions[REPORT_HEADER_ROW].height = 30

    total_time = Decimal('0')
    for row_number, detail in enumerate(
        details,
        start=REPORT_HEADER_ROW + 1,
    ):
        write_text(row_number, 1, detail.name_stage_task)
        write_text(row_number, 2, detail.stage)
        if detail.estimated_time is None:
            write_text(row_number, 3, '—')
        else:
            hours = Decimal(detail.estimated_time)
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
            ).alignment = Alignment(vertical='top', wrap_text=True)

    total_row = REPORT_HEADER_ROW + len(details) + 1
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
    worksheet.freeze_panes = f'A{REPORT_HEADER_ROW + 1}'
    worksheet.auto_filter.ref = (
        f'A{REPORT_HEADER_ROW}:C{REPORT_HEADER_ROW + len(details)}'
        if details
        else f'A{REPORT_HEADER_ROW}:C{REPORT_HEADER_ROW}'
    )
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.page_setup.orientation = 'landscape'
    worksheet.print_title_rows = f'1:{REPORT_HEADER_ROW}'

    for row_number in range(REPORT_HEADER_ROW + 1, total_row):
        worksheet.row_dimensions[row_number].height = 30

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
