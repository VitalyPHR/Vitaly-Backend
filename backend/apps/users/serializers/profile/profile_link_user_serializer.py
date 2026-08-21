from rest_framework import serializers
from apps.users.models import Profile, ProfileTypes, GenderBiologic, ViewModePreferences


class ProfileLinkUserSerializer(serializers.Serializer):
    """
    Serializer para vincular um perfil dependente a uma conta de usuário.
    """
    user_id = serializers.UUIDField(required=True)

    def validate_user_id(self, value):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        try:
            user = User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("Usuário não encontrado.")
        
        # Verifica se o usuário já está vinculado a outro perfil
        if Profile.objects.filter(linked_user=user).exists():
            raise serializers.ValidationError("Este usuário já está vinculado a um perfil.")
        
        return value