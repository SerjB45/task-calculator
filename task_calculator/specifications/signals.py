from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Specification, SpecificationSection


@receiver(post_save, sender=Specification)
def create_technology_stack_section(sender, instance, created, **kwargs):
    if not created:
        return
    SpecificationSection.objects.get_or_create(
        specification=instance,
        section_type=SpecificationSection.SectionType.TECH_STACK,
        defaults={
            'title': 'Технологический стек',
            'position': 1,
            'created_by': instance.created_by,
            'updated_by': instance.updated_by,
        },
    )
