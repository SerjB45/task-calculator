from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('calculator', '0003_methodology_and_infobyrate_methodology'),
    ]

    operations = [
        migrations.AddField(
            model_name='task',
            name='methodology',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='tasks',
                to='calculator.methodology',
                verbose_name='Методика',
            ),
        ),
    ]
