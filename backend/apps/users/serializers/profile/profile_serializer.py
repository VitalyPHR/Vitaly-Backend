from rest_framework import serializers
from apps.users.models import Profile, ProfileTypes


class ProfileSerializer(serializers.ModelSerializer):
    # O id e as datas são apenas leitura por padrão no Django, mas deixamos explícito
    id = serializers.UUIDField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    # Marcamos como read_only pois a View já define esses campos no perform_create
    owner_user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Profile
        fields = [
            'id',
            'owner_user',
            'linked_user',
            'profile_type',
            'full_name',
            'cpf',
            'gender_biologic',
            'date_of_birth',
            'view_mode_preference',
            'created_at',
            'updated_at',
        ]

    def validate_profile_type(self, value):
        """Garante que a View de dependentes não crie perfis do tipo Titular."""
        if value == ProfileTypes.TITULAR:
            raise serializers.ValidationError(
                "Não é possível criar ou editar um perfil 'Titular' através desta rota de dependentes."
            )
        return value

    def validate(self, attrs):
        """Validações de regras de negócio adicionais."""
        # Se o tipo for criança, o CPF pode ser opcional, mas você pode exigir para Idoso se desejar
        profile_type = attrs.get('profile_type', self.instance.profile_type if self.instance else None)
        cpf = attrs.get('cpf', self.instance.cpf if self.instance else None)

        if profile_type == ProfileTypes.DEPENDENTE_IDOSO and not cpf:
            raise serializers.ValidationError(
                {"cpf": "O CPF é obrigatório para dependentes idosos."}
            )
            
        return attrs