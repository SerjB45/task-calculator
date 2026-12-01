from django import forms
from django.forms import ModelForm

from .models import InfoByRate, Methodology, MyUser, Task, TaskDetail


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
    class Meta:
        model = TaskDetail
        fields = [
            'stage',
            'description',
            'name_stage_task',
            'estimated_time',
            'time_spent',
        ]


class InfoByRateForm(ModelForm):
    class Meta:
        model = InfoByRate
        fields = ['methodology', 'stage', 'name_stage_info', 'rate', 'note']
