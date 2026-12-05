from django.db import models

from common.models import AuditedModel


class Specification(AuditedModel):
    title = models.CharField(
        max_length=255,
        verbose_name='Название спецификации',
    )
    description = models.TextField(
        verbose_name='Назначение и общее описание',
    )
    task = models.ForeignKey(
        'calculator.Task',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specifications',
        verbose_name='Задача калькулятора',
    )
    transferred_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата переноса в калькулятор',
    )

    class Meta:
        ordering = ('-updated_at', '-id')
        verbose_name = 'Спецификация'
        verbose_name_plural = 'Спецификации'

    def __str__(self):
        return self.title


class SpecificationItem(AuditedModel):
    specification = models.ForeignKey(
        Specification,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Спецификация',
    )
    title = models.CharField(
        max_length=255,
        verbose_name='Пункт спецификации',
    )
    description = models.TextField(
        verbose_name='Описание пункта',
    )
    position = models.PositiveIntegerField(
        default=1,
        verbose_name='Порядок',
    )
    task_detail = models.OneToOneField(
        'calculator.TaskDetail',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specification_item',
        verbose_name='Этап в калькуляторе',
    )

    class Meta:
        ordering = ('position', 'id')
        verbose_name = 'Пункт спецификации'
        verbose_name_plural = 'Пункты спецификации'

    def __str__(self):
        return self.title


class SpecificationSection(AuditedModel):
    class SectionType(models.TextChoices):
        TECH_STACK = 'tech_stack', 'Технологический стек'
        CUSTOM = 'custom', 'Пользовательский раздел'

    specification = models.ForeignKey(
        Specification,
        on_delete=models.CASCADE,
        related_name='sections',
        verbose_name='Спецификация',
    )
    section_type = models.CharField(
        max_length=20,
        choices=SectionType.choices,
        default=SectionType.CUSTOM,
        verbose_name='Тип раздела',
    )
    title = models.CharField(
        max_length=255,
        verbose_name='Заголовок раздела',
    )
    content = models.TextField(
        blank=True,
        verbose_name='Содержимое раздела',
    )
    position = models.PositiveIntegerField(
        default=1,
        verbose_name='Порядок',
    )

    class Meta:
        ordering = ('position', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('specification', 'section_type'),
                condition=models.Q(section_type='tech_stack'),
                name='unique_specification_tech_stack_section',
            ),
        ]
        verbose_name = 'Раздел спецификации'
        verbose_name_plural = 'Разделы спецификации'

    def __str__(self):
        return self.title
