from django.conf import settings
from django.db import models

from calculator.models import Task


class TaskStatusHistory(models.Model):
    task = models.ForeignKey(
        'calculator.Task',
        on_delete=models.CASCADE,
        related_name='status_history',
        verbose_name='Задача',
    )
    previous_status = models.CharField(
        max_length=20,
        choices=Task.Status.choices,
        verbose_name='Предыдущий статус',
    )
    new_status = models.CharField(
        max_length=20,
        choices=Task.Status.choices,
        verbose_name='Новый статус',
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='task_status_changes',
        verbose_name='Изменил',
    )
    changed_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата изменения',
    )
    comment = models.TextField(blank=True, verbose_name='Комментарий')

    class Meta:
        ordering = ('-changed_at', '-pk')
        verbose_name = 'Изменение статуса задачи'
        verbose_name_plural = 'История статусов'

    def __str__(self):
        return f'{self.task}: {self.get_new_status_display()}'


class TimeEntry(models.Model):
    task_detail = models.ForeignKey(
        'calculator.TaskDetail',
        on_delete=models.CASCADE,
        related_name='time_entries',
        verbose_name='Подэтап',
    )
    duration = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name='Затраченное время, ч',
    )
    note = models.TextField(blank=True, verbose_name='Комментарий')
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='time_entries',
        verbose_name='Зафиксировал',
    )
    logged_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата фиксации',
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='corrected_time_entries',
        verbose_name='Последний раз изменил',
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        null=True,
        blank=True,
        verbose_name='Дата последнего изменения',
    )

    class Meta:
        ordering = ('-logged_at', '-pk')
        verbose_name = 'Запись трудозатрат'
        verbose_name_plural = 'Записи трудозатрат'

    def __str__(self):
        return f'{self.duration} ч. — {self.task_detail}'


class TaskDetailStatusHistory(models.Model):
    task_detail = models.ForeignKey(
        'calculator.TaskDetail',
        on_delete=models.CASCADE,
        related_name='status_history',
        verbose_name='Этап задачи',
    )
    previous_status = models.CharField(
        max_length=20,
        choices=Task.Status.choices,
        verbose_name='Предыдущий статус',
    )
    new_status = models.CharField(
        max_length=20,
        choices=Task.Status.choices,
        verbose_name='Новый статус',
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='task_detail_status_changes',
        verbose_name='Изменил',
    )
    changed_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата изменения',
    )
    comment = models.TextField(blank=True, verbose_name='Комментарий')

    class Meta:
        ordering = ('-changed_at', '-pk')
        verbose_name = 'Изменение статуса этапа'
        verbose_name_plural = 'История статусов этапов'
