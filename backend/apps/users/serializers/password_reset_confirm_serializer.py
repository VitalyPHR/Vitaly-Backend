# apps/users/serializers/password_reset_confirm_serializer.py
from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.users.models import PasswordResetToken

User = get_user_model()

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password1 = serializers.CharField(write_only=True)
    new_password2 = serializers.CharField(write_only=True)

    def validate(self, attrs):
        token = attrs.get('token')
        new_password1 = attrs.get('new_password1')
        new_password2 = attrs.get('new_password2')
        
        if new_password1 and len(new_password1) < 14:
            raise serializers.ValidationError({"new_password1": "A senha deve ter pelo menos 14 caracteres."})

        if new_password1 != new_password2:
            raise serializers.ValidationError({"new_password2": "As senhas não coincidem."})

        try:
            reset_token = PasswordResetToken.objects.get(token=token)
        except PasswordResetToken.DoesNotExist:
            raise serializers.ValidationError("Token inválido.")

        if not reset_token.is_valid():
            raise serializers.ValidationError("Token expirado ou já utilizado.")

        # Armazena o token no contexto
        self.reset_token = reset_token
        return attrs

    def save(self):
        reset_token = self.reset_token
        user = reset_token.user
        user.set_password(self.validated_data['new_password1'])
        user.save()
        reset_token.mark_as_used()
        return user