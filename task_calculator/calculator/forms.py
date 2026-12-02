from django import forms
from django.forms import ModelForm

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
