from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


def validar_email(value):
    if User.objects.filter(email=value).exists():
        raise serializers.ValidationError({
            "email": (
                "Já existe um usuário com este email"
                )
        })
    return value