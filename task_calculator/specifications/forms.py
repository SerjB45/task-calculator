from django import forms
from django.db.models import Q
from django.forms import ModelForm

from calculator.forms import TaskForm
from calculator.models import Task, TypeStages
from users.models import MyUser
from .models import Specification, SpecificationItem, SpecificationSection


def _development_stages():
    stages = TypeStages.objects.order_by('numb')
    return stages.filter(
        pk__in=[
            stage.pk
            for stage in stages
            if any(
                marker in stage.name_stage.casefold()
                for marker in ('разработ', 'development', 'develop')
            )
        ]
    )


class SpecificationForm(ModelForm):
    class Meta:
        model = Specification
        fields = ('title', 'description')


class SpecificationItemForm(ModelForm):
    class Meta:
        model = SpecificationItem
        fields = ('title', 'description', 'position')


class SpecificationSectionForm(ModelForm):
    class Meta:
        model = SpecificationSection
        fields = ('title', 'content', 'position')
        labels = {
            'content': 'Содержимое',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if (
            self.instance.pk
            and self.instance.section_type
            == SpecificationSection.SectionType.TECH_STACK
        ):
            self.fields['title'].disabled = True


class SpecificationListFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label='Название спецификации',
        widget=forms.TextInput(
            attrs={'placeholder': 'Поиск по названию'}
        ),
    )
    customer = forms.CharField(
        required=False,
        label='Заказчик связанной задачи',
        widget=forms.TextInput(attrs={'placeholder': 'Все заказчики'}),
    )
    assigned_to = forms.ModelChoiceField(
        queryset=MyUser.objects.none(),
        required=False,
        label='Исполнитель связанной задачи',
        empty_label='Все исполнители',
    )
    status = forms.ChoiceField(
        choices=(('', 'Все статусы'), *Task.Status.choices),
        required=False,
        label='Статус связанной задачи',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = MyUser.objects.filter(
            is_active=True,
        ).order_by('username')


class CreateTaskFromSpecificationForm(TaskForm):
    development_stage = forms.ModelChoiceField(
        queryset=TypeStages.objects.none(),
        required=False,
        label='Стадия разработки для пунктов спецификации',
    )

    def __init__(self, *args, specification, **kwargs):
        super().__init__(*args, **kwargs)
        stages = _development_stages()
        self.fields['development_stage'].queryset = stages
        if specification.items.exists():
            self.fields['development_stage'].required = True
            if not stages.exists():
                self.fields['development_stage'].help_text = (
                    'Сначала добавьте стадию разработки в справочник стадий.'
                )
        else:
            self.fields['development_stage'].help_text = (
                'Не требуется, если в спецификации пока нет пунктов.'
            )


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
        self.fields['development_stage'].queryset = _development_stages()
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
