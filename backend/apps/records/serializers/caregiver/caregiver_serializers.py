from rest_framework import serializers
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.users.models import Profile, User
from django.utils import timezone
from apps.records.tasks import send_caregiver_invite_email
import uuid


class CaregiverLinkSerializer(serializers.ModelSerializer):
    dependent_profile_name = serializers.CharField(source='dependent_profile.full_name', read_only=True)
    caregiver_email = serializers.EmailField(source='caregiver_user.email', read_only=True)

    class Meta:
        model = CaregiverLink
        fields = [
            'id',
            'caregiver_user',
            'caregiver_email',
            'dependent_profile',
            'dependent_profile_name',
            'permission_level',
            'status',
            'invite_token',
            'invited_email',
            'invite_expires_at',
            'granted_at',
            'revoked_at',
        ]
        read_only_fields = ['id', 'status', 'invite_token', 'granted_at', 'revoked_at']


class CaregiverInviteSerializer(serializers.Serializer):
    dependent_profile_id = serializers.UUIDField()
    caregiver_email = serializers.EmailField()
    permission_level = serializers.ChoiceField(choices=CaregiverPermissionLevel.choices)

    def validate_dependent_profile_id(self, value):
        try:
            profile = Profile.objects.get(id=value)
        except Profile.DoesNotExist:
            raise serializers.ValidationError("Perfil não encontrado.")
        
        # Verifica se o perfil é de um dependente (criança ou idoso)
        if profile.profile_type not in ['DEPENDENTE_CRIANCA', 'DEPENDENTE_IDOSO']:
            raise serializers.ValidationError("O perfil não é de um dependente.")
        
        return value

    def validate(self, data):
        caregiver_email = data.get('caregiver_email')
        dependent_profile_id = data.get('dependent_profile_id')
        
        # Verifica se o cuidador já está vinculado a este dependente
        try:
            caregiver_user = User.objects.get(email=caregiver_email)
        except User.DoesNotExist:
            caregiver_user = None
        
        if caregiver_user:
            existing = CaregiverLink.objects.filter(
                caregiver_user=caregiver_user,
                dependent_profile_id=dependent_profile_id,
                status__in=[StatusCaregiver.PENDENTE, StatusCaregiver.ATIVO]
            ).exists()
            if existing:
                raise serializers.ValidationError("Já existe um convite pendente ou vínculo ativo para este cuidador.")
        
        return data

    def create(self, validated_data):
        dependent_profile = Profile.objects.get(id=validated_data['dependent_profile_id'])
        caregiver_email = validated_data['caregiver_email']
        
        # Tenta encontrar o usuário cuidador
        try:
            caregiver_user = User.objects.get(email=caregiver_email)
        except User.DoesNotExist:
            caregiver_user = None
        
        # Gera token único
        invite_token = str(uuid.uuid4())
        
        # Define data de expiração (7 dias)
        expires_at = timezone.now() + timezone.timedelta(days=7)
        
        link = CaregiverLink.objects.create(
            caregiver_user=caregiver_user,
            dependent_profile=dependent_profile,
            permission_level=validated_data['permission_level'],
            status=StatusCaregiver.PENDENTE,
            invite_token=invite_token,
            invited_email=caregiver_email,
            invite_expires_at=expires_at
        )
        
        
        send_caregiver_invite_email.delay(caregiver_email, invite_token, dependent_profile.full_name)
        
        return link
    

class CaregiverInviteInfoSerializer(serializers.ModelSerializer):
    """
    Serializer PÚBLICO — mostra info do convite antes do usuário logar.
    NÃO expõe ids internos nem o próprio invite_token.
    """
    dependent_profile_name = serializers.CharField(
        source='dependent_profile.full_name', read_only=True,
    )
    invited_by_email = serializers.CharField(
        source='dependent_profile.owner_user.email', read_only=True,
    )

    class Meta:
        model = CaregiverLink
        fields = [
            'dependent_profile_name',
            'invited_by_email',
            'invite_expires_at',
            'status',
        ]


class MyPendingInviteSerializer(serializers.ModelSerializer):
    """
    Serializer para a lista de convites pendentes do usuário logado.
    Expõe o invite_token (para o botão "aceitar" funcionar direto da lista).
    """
    dependent_profile_name = serializers.CharField(
        source='dependent_profile.full_name', read_only=True,
    )
    invited_by_email = serializers.CharField(
        source='dependent_profile.owner_user.email', read_only=True,
    )

    class Meta:
        model = CaregiverLink
        fields = [
            'id',
            'invite_token',
            'dependent_profile',
            'dependent_profile_name',
            'invited_by_email',
            'permission_level',
            'invite_expires_at',
        ]