from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from django.utils import timezone


def build_specification_document(specification):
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
            document.add_heading(f'2.{index}. {item.title}', level=2)
            document.add_paragraph(item.description)
    else:
        document.add_paragraph(
            'Пункты требований не добавлены.',
            style='Intense Quote',
        )

    next_section_number = 3
    for section_content in specification.sections.all():
        document.add_heading(
            f'{next_section_number}. {section_content.title}',
            level=1,
        )
        document.add_paragraph(section_content.content or 'Не указано.')
        next_section_number += 1

    document.add_heading(
        f'{next_section_number}. Оценка трудозатрат',
        level=1,
    )
    if specification.task_id:
        transferred_items = [
            item for item in items if item.task_detail_id is not None
        ]
        if transferred_items:
            estimate_table = document.add_table(rows=1, cols=2)
            estimate_table.style = 'Light Shading Accent 1'
            estimate_table.rows[0].cells[0].text = 'Пункт'
            estimate_table.rows[0].cells[1].text = 'Плановая оценка, ч'
            total = 0
            for item in transferred_items:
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

    next_section_number += 1
    document.add_heading(
        f'{next_section_number}. Согласование',
        level=1,
    )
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
    return output.getvalue()
