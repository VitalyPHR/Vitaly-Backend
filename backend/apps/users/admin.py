from django.contrib import admin
from .models import User, ConsentRecord


admin.site.register(User)
admin.site.register(ConsentRecord)