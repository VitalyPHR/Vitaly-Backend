# apps/users/tasks.py
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth import get_user_model
import os

User = get_user_model()

@shared_task(bind=True, max_retries=3)
def send_password_reset_email(self, user_id, token):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return

    frontend_url = os.environ.get('FRONTEND_URL')
    reset_link = f"{frontend_url}/reset-password?token={token}"

    subject = "Redefinição de senha - Vitaly"
    message = f"""
    Olá {user.email},

    Você solicitou a redefinição de sua senha no Vitaly. Clique no link abaixo para criar uma nova senha:

    {reset_link}

    Este link é válido por 1 hora.

    Se você não solicitou, ignore este email.

    Equipe Vitaly
    """
    try:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email])
    except Exception as e:
        self.retry(exc=e, countdown=60 * 5)