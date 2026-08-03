from django.contrib import admin
from .models import SharedLink, AccessAuditLog

# Register your models here.

admin.site.register(SharedLink)
admin.site.register(AccessAuditLog)
