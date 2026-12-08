from django.apps import AppConfig


class SpecificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'specifications'
    verbose_name = 'Спецификации'

    def ready(self):
        import specifications.signals  # noqa: F401
