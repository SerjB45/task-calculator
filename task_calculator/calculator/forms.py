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
    )

    class Meta:
        model = Task
        fields = ['title', 'customer', 'methodology']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['methodology'].queryset = Methodology.objects.order_by(
            'name'
        )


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
