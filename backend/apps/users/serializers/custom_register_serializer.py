from rest_framework import serializers
from dj_rest_auth.registration.serializers import RegisterSerializer
from apps.records.models import Profile, GenderBiologic
from apps.users.models import ConsentRecord, ConsentType


class CustomRegisterSerializer(RegisterSerializer):
    full_name = serializers.CharField(max_length=255, write_only=True, required=True)
    cpf = serializers.CharField(max_length=11, write_only=True, required=False, allow_blank=True)
    gender_biologic = serializers.ChoiceField(choices=GenderBiologic.choices, write_only=True, required=True)
    date_of_birth = serializers.DateField(write_only=True, required=True)
    terms_accepted = serializers.BooleanField(write_only=True, required=True)
    marketing_consent = serializers.BooleanField(write_only=True, required=False, default=False)

    def validate(self, data):
        # Validações adicionais (ex: idade mínima)
        return data

    def save(self, request):
        user = super().save(request)
        # Cria perfil
        Profile.objects.create(
            owner_user=user,
            linked_user=None,
            profile_type=Profile.ProfileTypes.TITULAR,
            full_name=self.validated_data.get('full_name'),
            cpf=self.validated_data.get('cpf', ''),
            gender_biologic=self.validated_data.get('gender_biologic'),
            date_of_birth=self.validated_data.get('date_of_birth'),
            view_mode_preference=Profile.ViewModePreferences.PADRAO,
        )
        # Consentimentos
        ConsentRecord.objects.create(
            user=user,
            consent_type=ConsentType.TERMOS_DE_USO,
            terms_version='1.0',
            ip_address=request.META.get('REMOTE_ADDR')
        )
        ConsentRecord.objects.create(
            user=user,
            consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
            terms_version='1.0',
            ip_address=request.META.get('REMOTE_ADDR')
        )
        if self.validated_data.get('marketing_consent', False):
            ConsentRecord.objects.create(
                user=user,
                consent_type=ConsentType.COMUNICACAO_MARKETING,
                terms_version='1.0',
                ip_address=request.META.get('REMOTE_ADDR')
            )
        return user