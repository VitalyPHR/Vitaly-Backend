from django.contrib.auth import password_validation
from rest_framework import serializers
from dj_rest_auth.serializers import PasswordChangeSerializer

class CustomPasswordChangeSerializer(PasswordChangeSerializer):
    def validate_new_password1(self, value):
        # Regra dos 14 caracteres
        if len(value) < 14:
            raise serializers.ValidationError("A nova palavra-passe deve ter pelo menos 14 caracteres.")
        # Opcional: podes usar as validações padrão do Django (similares, mas não exigem 14)
        # password_validation.validate_password(value, self.user)
        return value

    def validate(self, attrs):
        # Garante que as duas novas senhas coincidem (o pai já faz isso, mas podemos manter)
        if attrs['new_password1'] != attrs['new_password2']:
            raise serializers.ValidationError({"new_password2": "As senhas não coincidem."})
        return attrs