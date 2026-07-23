from django.contrib import admin
from .models.profile import Profile
from .models.caregiver import CaregiverLink
from .models.medical_document import MedicalDocument
from .models.lab_result import LabResult
from .models.vaccination import VaccinationRecord
from .models.allergy import Allergy

# Register your models here.

admin.site.register(Profile)
admin.site.register(MedicalDocument)
admin.site.register(LabResult)
admin.site.register(VaccinationRecord)
admin.site.register(Allergy)
admin.site.register(CaregiverLink)
