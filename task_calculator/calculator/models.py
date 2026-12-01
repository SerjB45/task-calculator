from django.contrib.auth.models import AbstractUser
from django.db import models


class MyUser(AbstractUser):
    is_manager = models.BooleanField(default=False, verbose_name='Менеджер')

    def __str__(self):
        return self.username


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
        MyUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created_records',
        verbose_name='Создал',
    )
    updated_by = models.ForeignKey(
        MyUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated_records',
        verbose_name='Изменил',
    )

    class Meta:
        abstract = True


class TypeStages(AuditedModel):
    numb = models.IntegerField(verbose_name='Номер стадии', unique=True)
    name_stage = models.CharField(max_length=50,
                                  verbose_name='Наименование стадии')

    def __str__(self):
        return self.name_stage


class Methodology(AuditedModel):
    name = models.CharField(max_length=150, unique=True,
                            verbose_name='Наименование методики')
    description = models.TextField(verbose_name='Описание методики')

    class Meta:
        verbose_name = 'Методика'
        verbose_name_plural = 'Методики'

    def __str__(self):
        return self.name


class Task(AuditedModel):
    title = models.CharField(max_length=255, verbose_name='Название задачи')
    total_time = models.FloatField(default=0, verbose_name='Итоговое время')
    assigned_to = models.ForeignKey(
        MyUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
        verbose_name='Назначенный исполнитель',
    )
    methodology = models.ForeignKey(
        Methodology,
        on_delete=models.PROTECT,
        related_name='tasks',
        null=True,
        blank=True,
        verbose_name='Методика',
    )
    customer = models.CharField(max_length=100, verbose_name='Заказчик',
                                blank=True, null=True)

    def __str__(self):
        return self.title


class TaskDetail(AuditedModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE,
                             related_name='details',
                             verbose_name='Связанная задача')
    stage = models.CharField(max_length=255, verbose_name='Этап разработки')
    description = models.TextField(
        blank=True,
        verbose_name='Описание',
    )
    estimated_time = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Плановая оценка, ч',
    )
    time_spent = models.FloatField(
        verbose_name='Время, потраченное на этот этап')
    name_stage_task = models.ForeignKey(TypeStages,
                                        on_delete=models.DO_NOTHING,
                                        related_name='task_details',
                                        verbose_name='Стадия',
                                        default=1)

    def save(self, *args, **kwargs):
        old_time = getattr(self, '_old_time', None)

        if not old_time:
            try:
                current_instance = TaskDetail.objects.get(id=self.id)
                old_time = current_instance.time_spent
            except TaskDetail.DoesNotExist:
                old_time = 0

        self.task.total_time -= old_time
        self.task.total_time += self.time_spent
        if self.updated_by_id:
            self.task.updated_by_id = self.updated_by_id
        self.task.save()
        super().save(*args, **kwargs)
        self._old_time = self.time_spent

    def delete(self, *args, **kwargs):
        self.task.total_time -= self.time_spent
        if self.updated_by_id:
            self.task.updated_by_id = self.updated_by_id
        self.task.save()
        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.stage}: {self.time_spent}"


class InfoByRate(AuditedModel):
    stage = models.TextField(verbose_name='Этап разработки')
    rate = models.TextField(verbose_name='Оценка')
    note = models.TextField(verbose_name='Примечание')
    methodology = models.ForeignKey(Methodology,
                                    on_delete=models.PROTECT,
                                    related_name='estimates',
                                    verbose_name='Методика')
    name_stage_info = models.ForeignKey(TypeStages,
                                        on_delete=models.DO_NOTHING,
                                        related_name='info_by_rate',
                                        verbose_name='Стадия')

    def __str__(self):
        return f"{self.stage}: {self.rate}"
