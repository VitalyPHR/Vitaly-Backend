from django.contrib import admin
from .models import User, ConsentRecord, Profile, UserDevice


admin.site.register(User)
admin.site.register(ConsentRecord)
admin.site.register(Profile)
admin.site.register(UserDevice)