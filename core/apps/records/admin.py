from django.contrib import admin
from .models import Profile, DocumentTypes, ProcessedStatus, MedicalDocument, LabResult, VaccinationRecord, AllergySeverity, Allergy

# Register your models here.

admin.site.register(Profile)
admin.site.register(MedicalDocument)
admin.site.register(LabResult)
admin.site.register(VaccinationRecord)
admin.site.register(Allergy)
