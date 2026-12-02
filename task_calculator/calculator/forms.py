from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.forms import ModelForm

from .models import InfoByRate, Methodology, MyUser, Task, TaskDetail


class AdminUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = MyUser
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'is_manager',
        )
        labels = {
            'username': 'Имя пользователя',
            'first_name': 'Имя',
            'last_name': 'Фамилия',
            'email': 'Электронная почта',
            'is_manager': 'Назначить менеджером',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].label = 'Пароль'
        self.fields['password2'].label = 'Подтверждение пароля'
        self.fields['password1'].help_text = (
            'Используйте пароль, соответствующий требованиям безопасности.'
        )
        self.fields['password2'].help_text = (
            'Введите тот же пароль для подтверждения.'
        )
        self.fields['is_manager'].required = False
        self.fields['is_manager'].widget.attrs['class'] = (
            'form-check-input'
        )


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
