from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import serializers

from apps.users.passwords import update_password

User = get_user_model()


class CustomPasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)
    new_password1 = serializers.CharField(write_only=True, min_length=14)
    new_password2 = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['new_password1'] != attrs['new_password2']:
            raise serializers.ValidationError({'new_password2': 'As senhas não coincidem.'})
        return attrs

    @transaction.atomic
    def save(self):
        user = User.objects.select_for_update().get(pk=self.context['request'].user.pk)
        if user.password and user.has_usable_password():
            old_password = self.validated_data.get('old_password')
            if not old_password or not user.check_password(old_password):
                raise serializers.ValidationError({'old_password': 'Informe a senha atual correta.'})

        password = self.validated_data['new_password1']
        try:
            password_validation.validate_password(password, user)
        except ValidationError as error:
            raise serializers.ValidationError({'new_password1': error.messages}) from error

        update_password(user, password)
        return user
