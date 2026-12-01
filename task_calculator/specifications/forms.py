from django import forms
from django.db.models import Q
from django.forms import ModelForm

from calculator.models import Task, TypeStages

from .models import Specification, SpecificationItem


class SpecificationForm(ModelForm):
    class Meta:
        model = Specification
        fields = ('title', 'description')


class SpecificationItemForm(ModelForm):
    class Meta:
        model = SpecificationItem
        fields = ('title', 'description', 'position')


class TransferSpecificationForm(forms.Form):
    task = forms.ModelChoiceField(
        queryset=Task.objects.none(),
        label='Задача калькулятора',
    )
    development_stage = forms.ModelChoiceField(
        queryset=TypeStages.objects.none(),
        label='Стадия разработки',
    )

    def __init__(self, *args, user, specification, **kwargs):
        super().__init__(*args, **kwargs)
        tasks = Task.objects.select_related('methodology').order_by('title')
        if not (user.is_manager or user.is_superuser):
            tasks = tasks.filter(
                Q(created_by=user) | Q(assigned_to=user)
            ).distinct()
        if specification.task_id:
            tasks = tasks.filter(pk=specification.task_id)
        self.fields['task'].queryset = tasks
        development_stages = TypeStages.objects.order_by('numb')
        self.fields['development_stage'].queryset = (
            development_stages.filter(
                pk__in=[
                    stage.pk
                    for stage in development_stages
                    if 'разработ' in stage.name_stage.casefold()
                ]
            )
        )
        self.fields['task'].initial = specification.task_id
        if specification.task_id:
            previous_detail = specification.items.filter(
                task_detail__isnull=False
            ).select_related('task_detail').first()
            if previous_detail:
                self.fields['development_stage'].initial = (
                    previous_detail.task_detail.name_stage_task_id
                )
        if not self.fields['development_stage'].queryset.exists():
            self.fields['development_stage'].help_text = (
                'Сначала добавьте стадию с названием «Разработка» '
                'в справочнике стадий.'
            )
        if not self.fields['task'].queryset.exists():
            self.fields['task'].help_text = (
                'Нет доступных задач. Создайте задачу или обратитесь '
                'к менеджеру.'
            )

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('task'):
            self.add_error('task', 'Выберите задачу для переноса.')
        if not cleaned_data.get('development_stage'):
            self.add_error(
                'development_stage',
                'Для переноса нужна настроенная стадия разработки.',
            )
        return cleaned_data


def synchronize_specification_item(item, user):
    detail = item.task_detail
    detail.stage = item.title
    detail.description = item.description
    detail.updated_by = user
    detail.save()
