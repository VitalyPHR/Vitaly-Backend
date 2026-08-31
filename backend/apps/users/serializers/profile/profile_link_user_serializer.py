from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.users.models import Profile

User = get_user_model()

class ProfileLinkUserSerializer(serializers.Serializer):
    """
    Serializer para vincular um perfil dependente a uma conta de usuário existente.
    """
    user_id = serializers.UUIDField(required=True)

    def validate_user_id(self, value):
        try:
            user = User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("Usuário não encontrado.")
        
        # Verifica se o usuário já está vinculado a outro perfil (ativo, não deletado)
        if Profile.objects.filter(linked_user=user).exists():
            raise serializers.ValidationError("Este usuário já está vinculado a um perfil.")
        
        return value