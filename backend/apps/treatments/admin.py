from django.contrib import admin
from .models import MedicationsCatalog, MedicationInteraction, Treatment, TreatmentSchedule


@admin.register(MedicationsCatalog)
class MedicationsCatalogAdmin(admin.ModelAdmin):
    list_display = (
        'commercial_name',
        'active_principle',
        'manufacturer',
        'presentation',
        'therapeutic_class',
        'product_type',
        'prescription_type',
        'anvisa_registration',
    )
    list_filter = (
        'product_type',
        'prescription_type',
        'therapeutic_class',
    )
    search_fields = (
        'commercial_name',
        'active_principle',
        'manufacturer',
        'anvisa_registration',
    )
    readonly_fields = ('id',)
    ordering = ('commercial_name',)


admin.site.register(MedicationInteraction)
admin.site.register(Treatment)
admin.site.register(TreatmentSchedule)