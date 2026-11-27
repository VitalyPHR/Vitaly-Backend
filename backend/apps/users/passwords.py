from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from django.utils import timezone


def update_password(user, password):
    user.set_password(password)
    user.save(update_fields=['password'])
    tokens = OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now())
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token_id=token_id) for token_id in tokens.values_list('id', flat=True)],
        ignore_conflicts=True,
    )
