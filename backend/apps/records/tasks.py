from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
import os

@shared_task
def send_caregiver_invite_email(to_email, invite_token, dependent_name):
    subject = "Convite para cuidar de um dependente no Vitaly"
    link = f"https://{os.getenv('DOMAIN')}/caregiver/accept?token={invite_token}"
    message = f"""
    Olá! Você foi convidado para cuidar de {dependent_name} no Vitaly.
    
    Para aceitar, clique no link abaixo:
    {link}
    
    Este convite expira em 7 dias.
    """
    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [to_email])