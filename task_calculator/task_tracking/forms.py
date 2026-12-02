from decimal import Decimal

from django import forms

from calculator.models import Task

from .workflow import ALLOWED_STATUS_TRANSITIONS


class TaskStatusForm(forms.Form):
    status = forms.ChoiceField(
        label='Новый статус',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    comment = forms.CharField(
        label='Комментарий',
        required=False,
        widget=forms.Textarea(
            attrs={'rows': 2, 'class': 'form-control'}
        ),
    )

    def __init__(self, *args, task, **kwargs):
        super().__init__(*args, **kwargs)
        allowed_statuses = ALLOWED_STATUS_TRANSITIONS.get(task.status, set())
        self.fields['status'].choices = [
            (status, label)
            for status, label in Task.Status.choices
            if status in allowed_statuses
        ]


class TimeEntryForm(forms.Form):
    duration = forms.DecimalField(
        label='Время, ч',
        min_value=Decimal('0.01'),
        max_digits=8,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={'min': '0.01', 'step': '0.01', 'placeholder': '1.50'}
        ),
    )
    note = forms.CharField(
        label='Комментарий',
        required=False,
        widget=forms.TextInput(
            attrs={'placeholder': 'Кратко опишите выполненную работу'}
        ),
    )


class TaskDetailStatusForm(forms.Form):
    status = forms.ChoiceField(
        label='Статус этапа',
        choices=Task.Status.choices,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    comment = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={'class': 'form-control form-control-sm',
                   'placeholder': 'Комментарий'}
        ),
    )


class TimeEntryCorrectionForm(forms.Form):
    duration = forms.DecimalField(
        label='Исправленное время, ч',
        min_value=Decimal('0.01'),
        max_digits=8,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={'min': '0.01', 'step': '0.01'}
        ),
    )
    note = forms.CharField(
        label='Комментарий',
        required=False,
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
    )
