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
    stage = models.TextField(verbose_name='Этап разработки')
    rate = models.TextField(verbose_name='Оценка')
    note = models.TextField(verbose_name='Примечание')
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

    def __str__(self):
        return f'{self.stage}: {self.rate}'
