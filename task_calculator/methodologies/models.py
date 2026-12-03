from django.db import models

from common.models import AuditedModel


class Methodology(AuditedModel):
    name = models.CharField(
        max_length=150,
        unique=True,
        verbose_name='Наименование методики',
    )
    description = models.TextField(verbose_name='Описание методики')
    has_estimate_template = models.BooleanField(
        default=True,
        verbose_name='Создавать этапы из шаблона',
    )

    class Meta:
        db_table = 'calculator_methodology'
        verbose_name = 'Методика'
        verbose_name_plural = 'Методики'

    def __str__(self):
        return self.name


class InfoByRate(AuditedModel):
    class CalculationType(models.TextChoices):
        MANUAL = 'manual', 'Вручную'
        BASE = 'base', 'Базовая оценка реализации'
        PERCENT = 'percent', 'Процент от базовой оценки'
        MINIMUM_PERCENT = (
            'minimum_percent',
            'Процент от базы с минимальным временем',
        )
        COORDINATION = 'coordination', 'Координация по сумме работ'
        AI_MULTIPLIER = 'ai_multiplier', 'Базовая оценка с коэффициентом ИИ'
        PERT = 'pert', 'Трехточечная оценка PERT'

    stage = models.TextField(verbose_name='Этап разработки')
    rate = models.TextField(verbose_name='Оценка')
    note = models.TextField(verbose_name='Примечание')
    calculation_type = models.CharField(
        max_length=24,
        choices=CalculationType.choices,
        default=CalculationType.MANUAL,
        verbose_name='Тип автоматического расчета',
    )
    min_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Минимальный процент от базы',
    )
    max_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Максимальный процент от базы',
    )
    default_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Типовой процент от базы',
    )
    minimum_hours = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Минимальное время, ч',
    )
    default_multiplier = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Коэффициент по умолчанию',
    )
    methodology = models.ForeignKey(
        Methodology,
        on_delete=models.PROTECT,
        related_name='estimates',
        verbose_name='Методика',
    )
    name_stage_info = models.ForeignKey(
        'calculator.TypeStages',
        on_delete=models.DO_NOTHING,
        related_name='info_by_rate',
        verbose_name='Стадия',
    )

    class Meta:
        db_table = 'calculator_infobyrate'
        verbose_name = 'Информация по оценке'
        verbose_name_plural = 'Информация по оценкам'

    def __str__(self):
        return f'{self.stage}: {self.rate}'
