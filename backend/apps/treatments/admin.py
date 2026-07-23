from django.contrib import admin
from .models import MedicationsCatalog, MedicationInteraction, Treatment, TreatmentSchedule


admin.site.register(MedicationsCatalog)
admin.site.register(MedicationInteraction)
admin.site.register(Treatment)
admin.site.register(TreatmentSchedule)