from django import forms
from django.forms import ModelForm

from .models import InfoByRate, Methodology, Task, TaskDetail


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


class TaskDetailForm(ModelForm):
    class Meta:
        model = TaskDetail
        exclude = ('task', )


class InfoByRateForm(ModelForm):
    class Meta:
        model = InfoByRate
        fields = ['methodology', 'stage', 'name_stage_info', 'rate', 'note']
