from django.conf import settings
from django.db import models


class AuditedModel(models.Model):
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата изменения',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created_records',
        verbose_name='Создал',
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated_records',
        verbose_name='Изменил',
    )

    class Meta:
        abstract = True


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
