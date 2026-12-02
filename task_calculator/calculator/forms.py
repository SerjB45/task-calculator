from django import forms
from django.forms import ModelForm
from decimal import Decimal

from methodologies.models import Methodology
from users.models import MyUser

from .models import Task, TaskDetail


class TaskForm(ModelForm):
    methodology = forms.ModelChoiceField(
        queryset=Methodology.objects.none(),
        label='Методика',
        required=True,
        help_text=(
            'Свободная методика создает задачу без готовых этапов; '
            'собственную декомпозицию можно добавить после создания.'
        ),
    )

    class Meta:
        model = Task
        fields = ['title', 'customer', 'methodology']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['methodology'].queryset = Methodology.objects.order_by(
            'name'
        )


class TaskListFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label='Название задачи',
        widget=forms.TextInput(attrs={'placeholder': 'Поиск по названию'}),
    )
    customer = forms.CharField(
        required=False,
        label='Заказчик',
        widget=forms.TextInput(attrs={'placeholder': 'Фильтр по заказчику'}),
    )
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель',
        empty_label='Все исполнители',
    )
    status = forms.ChoiceField(
        choices=(('', 'Все статусы'), *Task.Status.choices),
        required=False,
        label='Статус',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True,
        ).order_by('username')


class TaskDetailFilterForm(forms.Form):
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель этапа',
        empty_label='Все исполнители',
    )
    status = forms.ChoiceField(
        choices=(('', 'Все статусы'), *Task.Status.choices),
        required=False,
        label='Статус этапа',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True,
        ).order_by('username')


class TaskEditForm(TaskForm):
    status = forms.ChoiceField(
        choices=Task.Status.choices,
        label='Статус задачи',
        required=False,
    )
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель задачи',
        empty_label='Не назначен',
    )
    status_comment = forms.CharField(
        required=False,
        label='Комментарий к изменению статуса',
        widget=forms.Textarea(attrs={'rows': 2}),
    )

    def __init__(self, *args, can_assign=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].initial = self.instance.status
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True
        ).order_by('username')
        self.fields['assigned_to'].initial = self.instance.assigned_to_id
        if not can_assign:
            del self.fields['assigned_to']

    def clean_status(self):
        return self.cleaned_data.get('status') or self.instance.status


class TaskAssignmentForm(forms.Form):
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель задачи',
        empty_label='Не назначен',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True
        ).order_by('username')


class TaskDetailForm(ModelForm):
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель подэтапа',
        empty_label='Исполнитель задачи',
    )

    class Meta:
        model = TaskDetail
        fields = [
            'stage',
            'description',
            'name_stage_task',
            'assigned_to',
            'estimated_time',
            'status',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True
        ).order_by('username')
        self.fields['status'].required = False

    def clean_status(self):
        return self.cleaned_data.get('status') or self.instance.status


class StageEstimateForm(forms.Form):
    estimated_time = forms.DecimalField(
        label='Плановая оценка, ч',
        required=False,
        min_value=Decimal('0'),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )
    base_hours = forms.DecimalField(
        label='Базовая оценка реализации B, ч',
        required=False,
        min_value=Decimal('0.01'),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
    )
    percent = forms.DecimalField(
        label='Процент от базовой оценки',
        required=False,
        min_value=Decimal('0'),
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )
    optimistic_hours = forms.DecimalField(
        label='O — оптимистичная оценка, ч',
        required=False,
        min_value=Decimal('0'),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )
    most_likely_hours = forms.DecimalField(
        label='M — наиболее вероятная оценка, ч',
        required=False,
        min_value=Decimal('0'),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )
    pessimistic_hours = forms.DecimalField(
        label='P — пессимистичная оценка, ч',
        required=False,
        min_value=Decimal('0'),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )
    ai_multiplier = forms.DecimalField(
        label='Коэффициент k_AI',
        required=False,
        min_value=Decimal('0'),
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
    )

    def __init__(
        self,
        *args,
        calculation_rule,
        base_hours=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.calculation_rule = calculation_rule
        if not self.is_bound and base_hours is not None:
            self.fields['base_hours'].initial = base_hours
        if (
            not self.is_bound
            and calculation_rule.default_percent is not None
        ):
            self.fields['percent'].initial = calculation_rule.default_percent
        if (
            not self.is_bound
            and calculation_rule.default_multiplier is not None
        ):
            self.fields['ai_multiplier'].initial = (
                calculation_rule.default_multiplier
            )

        calculation_type = calculation_rule.calculation_type
        if calculation_type not in {
            'percent',
            'minimum_percent',
            'ai_multiplier',
        }:
            self.fields.pop('base_hours')
        if calculation_type not in {'percent', 'minimum_percent'}:
            self.fields.pop('percent')
        if calculation_type != 'pert':
            for name in (
                'optimistic_hours',
                'most_likely_hours',
                'pessimistic_hours',
            ):
                self.fields.pop(name)
        if calculation_type != 'ai_multiplier':
            self.fields.pop('ai_multiplier')

        if calculation_type == 'base':
            self.fields['estimated_time'].required = True
        if calculation_type == 'manual':
            self.fields['estimated_time'].required = True

    def clean(self):
        cleaned_data = super().clean()
        calculation_type = self.calculation_rule.calculation_type
        if calculation_type in {'percent', 'minimum_percent'}:
            base_hours = cleaned_data.get('base_hours')
            percent = cleaned_data.get('percent')
            if base_hours is None:
                self.add_error('base_hours', 'Укажите базовую оценку B.')
            if percent is None:
                self.add_error('percent', 'Укажите процент от базовой оценки.')
            elif not (
                self.calculation_rule.min_percent
                <= percent
                <= self.calculation_rule.max_percent
            ):
                self.add_error(
                    'percent',
                    'Значение должно быть в диапазоне '
                    f'{self.calculation_rule.min_percent}–'
                    f'{self.calculation_rule.max_percent}%.',
                )
        elif calculation_type == 'ai_multiplier':
            if cleaned_data.get('base_hours') is None:
                self.add_error('base_hours', 'Укажите базовую оценку B.')
            if cleaned_data.get('ai_multiplier') is None:
                self.add_error('ai_multiplier', 'Укажите коэффициент k_AI.')
        elif calculation_type == 'pert':
            values = (
                cleaned_data.get('optimistic_hours'),
                cleaned_data.get('most_likely_hours'),
                cleaned_data.get('pessimistic_hours'),
            )
            if any(value is None for value in values):
                for field_name in (
                    'optimistic_hours',
                    'most_likely_hours',
                    'pessimistic_hours',
                ):
                    if cleaned_data.get(field_name) is None:
                        self.add_error(field_name, 'Заполните оценку.')
            elif not values[0] <= values[1] <= values[2]:
                self.add_error(
                    'most_likely_hours',
                    'Должно выполняться O ≤ M ≤ P.',
                )
        return cleaned_data
