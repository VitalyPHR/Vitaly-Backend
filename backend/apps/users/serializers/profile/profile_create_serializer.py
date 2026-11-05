from rest_framework import serializers
from apps.users.models import Profile, ProfileTypes
from apps.users.validators import validar_cpf


class ProfileCreateSerializer(serializers.ModelSerializer):
    """
    Serializer para criação de perfis (TITULAR ou DEPENDENTE).
    Valida que:
    - Se profile_type for TITULAR, o usuário não pode ter outro TITULAR ativo.
    """
    owner_user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    
    class Meta:
        model = Profile
        fields = [
            'owner_user',
            'profile_type',
            'full_name',
            'cpf',
            'gender_biologic',
            'date_of_birth',
            'view_mode_preference',
        ]
        extra_kwargs = {
            'view_mode_preference': {'required': False, 'default': 'PADRAO'},
        }

    def validate(self, data):
        user = self.context['request'].user
        profile_type = data.get('profile_type')
        cpf = data.get('cpf')
        if cpf:
            validar_cpf(cpf)
            if Profile.objects.filter(cpf=cpf).exists():
                raise serializers.ValidationError({'cpf': 'CPF ja cadastrado em outro perfil.'})
        
        # Valida se já existe um perfil ativo do mesmo tipo (apenas para TITULAR)
        if profile_type == ProfileTypes.TITULAR:
            existing = Profile.objects.filter(
                owner_user=user,
                profile_type=ProfileTypes.TITULAR,
                deleted_at__isnull=True  # ativo
            ).exists()
            if existing:
                raise serializers.ValidationError(
                    "Você já possui um perfil Titular ativo. Delete-o primeiro para criar um novo."
                )
        # Para outros tipos, não há restrição (mas não permitimos criar múltiplos TITULARES)
        return data
