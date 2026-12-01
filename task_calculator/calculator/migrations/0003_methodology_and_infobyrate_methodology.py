from django.db import migrations, models
import django.db.models.deletion


def assign_existing_estimates_to_default_methodology(apps, schema_editor):
    Methodology = apps.get_model('calculator', 'Methodology')
    InfoByRate = apps.get_model('calculator', 'InfoByRate')
    database = schema_editor.connection.alias

    methodology, _ = Methodology.objects.using(database).get_or_create(
        name='Методика по умолчанию',
        defaults={
            'description': (
                'Методика создана автоматически для существующих записей '
                'оценок. Укажите актуальные название и описание.'
            )
        },
    )
    InfoByRate.objects.using(database).filter(
        methodology__isnull=True
    ).update(methodology=methodology)


class Migration(migrations.Migration):

    dependencies = [
        ('calculator', '0002_alter_typestages_numb'),
    ]

    operations = [
        migrations.CreateModel(
            name='Methodology',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'name',
                    models.CharField(
                        max_length=150,
                        unique=True,
                        verbose_name='Наименование методики',
                    ),
                ),
                (
                    'description',
                    models.TextField(verbose_name='Описание методики'),
                ),
            ],
            options={
                'verbose_name': 'Методика',
                'verbose_name_plural': 'Методики',
            },
        ),
        migrations.AddField(
            model_name='infobyrate',
            name='methodology',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='estimates',
                to='calculator.methodology',
                verbose_name='Методика',
            ),
        ),
        migrations.RunPython(
            assign_existing_estimates_to_default_methodology,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name='infobyrate',
            name='methodology',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='estimates',
                to='calculator.methodology',
                verbose_name='Методика',
            ),
        ),
    ]
