from django.contrib.auth.forms import UserCreationForm

from .models import MyUser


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
        self.fields['is_manager'].widget.attrs['class'] = 'form-check-input'
