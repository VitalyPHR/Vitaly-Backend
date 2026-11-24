from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


def validar_email(value):
    if User.objects.filter(email__iexact=value).exists():
        raise serializers.ValidationError('Já existe um usuário com este e-mail.')
    return value
