# apps/users/serializers/password_reset_confirm_serializer.py
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import serializers
from apps.users.models import PasswordResetToken
from apps.users.passwords import update_password

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password1 = serializers.CharField(write_only=True)
    new_password2 = serializers.CharField(write_only=True)

    def validate(self, attrs):
        new_password1 = attrs.get('new_password1')
        new_password2 = attrs.get('new_password2')
        
        if new_password1 and len(new_password1) < 14:
            raise serializers.ValidationError({"new_password1": "A senha deve ter pelo menos 14 caracteres."})

        if new_password1 != new_password2:
            raise serializers.ValidationError({"new_password2": "As senhas não coincidem."})

        return attrs

    @transaction.atomic
    def save(self):
        try:
            reset_token = PasswordResetToken.objects.select_related('user').select_for_update().get(
                token=self.validated_data['token'],
            )
        except PasswordResetToken.DoesNotExist:
            raise serializers.ValidationError({'token': 'Link de recuperação inválido.'})

        user = reset_token.user
        if not reset_token.is_valid() or not user.is_active or user.deleted_at is not None:
            raise serializers.ValidationError({'token': 'Este link expirou ou já foi usado. Solicite um novo.'})

        password = self.validated_data['new_password1']
        try:
            password_validation.validate_password(password, user)
        except ValidationError as error:
            raise serializers.ValidationError({'new_password1': error.messages}) from error

        update_password(user, password)
        reset_token.mark_as_used()
        return user
