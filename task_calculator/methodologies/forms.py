from django.forms import ModelForm

from .models import InfoByRate


class InfoByRateForm(ModelForm):
    class Meta:
        model = InfoByRate
        fields = (
            'methodology',
            'stage',
            'name_stage_info',
            'rate',
            'note',
        )
