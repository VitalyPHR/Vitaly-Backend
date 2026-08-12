import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta

class PasswordResetToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reset_tokens')
    token = models.CharField(max_length=255, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    def is_valid(self):
        return self.used_at is None and timezone.now() <= self.expires_at

    def mark_as_used(self):
        self.used_at = timezone.now()
        self.save()

    @classmethod
    def generate_token(cls, user, expiry_hours=1):
        from django.utils.crypto import get_random_string
        token = get_random_string(64)
        expires_at = timezone.now() + timedelta(hours=expiry_hours)
        return cls.objects.create(user=user, token=token, expires_at=expires_at)

    class Meta:
        db_table = 'password_reset_tokens'