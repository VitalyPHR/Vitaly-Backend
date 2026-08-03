from django.contrib import admin
from .models import EmergencyProfile, EmergencyContact, SosEventsLog, SosNotification

# Register your models here.

admin.site.register(EmergencyProfile)
admin.site.register(EmergencyContact)
admin.site.register(SosEventsLog)
admin.site.register(SosNotification)
