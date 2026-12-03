from django.contrib.auth.models import AbstractUser
from django.db import models

from common.models import AuditedModel


class MyUser(AbstractUser):
    is_manager = models.BooleanField(default=False, verbose_name='Менеджер')

    def __str__(self):
        return self.username


class TypeStages(AuditedModel):
    numb = models.IntegerField(verbose_name='Номер стадии', unique=True)
    name_stage = models.CharField(
        max_length=50,
        verbose_name='Наименование стадии',
    )

    class Meta:
        db_table = 'calculator_typestages'
        ordering = ('numb',)
        verbose_name = 'Стадия'
        verbose_name_plural = 'Стадии'

    def __str__(self):
        return self.name_stage


class Task(AuditedModel):
    class Status(models.TextChoices):
        NEW = 'new', 'Новая'
        IN_PROGRESS = 'in_progress', 'В работе'
        BLOCKED = 'blocked', 'Заблокирована'
        COMPLETED = 'completed', 'Завершена'

    title = models.CharField(max_length=255, verbose_name='Название задачи')
    total_time = models.FloatField(default=0, verbose_name='Итоговое время')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        verbose_name='Статус',
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата начала работы',
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата завершения',
    )
    assigned_to = models.ForeignKey(
        'calculator.MyUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
        verbose_name='Назначенный исполнитель',
    )
    methodology = models.ForeignKey(
        'methodologies.Methodology',
        on_delete=models.PROTECT,
        related_name='tasks',
        null=True,
        blank=True,
        verbose_name='Методика',
    )
    customer = models.CharField(
        max_length=100,
        verbose_name='Заказчик',
        blank=True,
        null=True,
    )

    class Meta:
        db_table = 'calculator_task'
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи'
    
    def __str__(self):
        return self.title


class TaskDetail(AuditedModel):
    status = models.CharField(
        max_length=20,
        choices=Task.Status.choices,
        default=Task.Status.NEW,
        verbose_name='Статус этапа',
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='details',
        verbose_name='Связанная задача',
    )
    assigned_to = models.ForeignKey(
        'calculator.MyUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_task_details',
        verbose_name='Исполнитель подэтапа',
    )
    stage = models.CharField(max_length=255, verbose_name='Этап разработки')
    description = models.TextField(blank=True, verbose_name='Описание')
    estimated_time = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Плановая оценка, ч',
    )
    estimate_inputs = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Параметры расчета оценки',
    )
    time_spent = models.FloatField(
        verbose_name='Время, потраченное на этот этап',
    )
    name_stage_task = models.ForeignKey(
        TypeStages,
        on_delete=models.DO_NOTHING,
        related_name='task_details',
        verbose_name='Стадия',
        default=1,
    )

    class Meta:
        db_table = 'calculator_taskdetail'
        verbose_name = 'Детализация задачи'
        verbose_name_plural = 'Детализация задач'

    def __str__(self):
        return f'{self.stage}: {self.time_spent}'


class TaskDetailOrder(models.Model):
    class Source(models.TextChoices):
        SPECIFICATION = 'specification', 'Спецификация'
        MANUAL = 'manual', 'Создан вручную'
        METHODOLOGY = 'methodology', 'Методика'

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='detail_orders',
        verbose_name='Задача',
    )
    task_detail = models.OneToOneField(
        TaskDetail,
        on_delete=models.CASCADE,
        related_name='task_order',
        verbose_name='Этап задачи',
    )
    number = models.PositiveIntegerField(verbose_name='№')
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.MANUAL,
        verbose_name='Источник этапа',
    )
    source_position = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Порядок в источнике',
    )

    class Meta:
        db_table = 'calculator_taskdetailorder'
        ordering = ('number',)
        constraints = [
            models.UniqueConstraint(
                fields=('task', 'number'),
                name='unique_task_detail_order_number',
            ),
        ]
        verbose_name = 'Порядок этапа задачи'
        verbose_name_plural = 'Порядок этапов задачи'
