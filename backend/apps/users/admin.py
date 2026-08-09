from django.contrib import admin
from .models import User, ConsentRecord, Profile, UserDevice, PasswordResetToken


admin.site.register(User)
admin.site.register(ConsentRecord)
admin.site.register(Profile)
admin.site.register(UserDevice)
admin.site.register(PasswordResetToken)