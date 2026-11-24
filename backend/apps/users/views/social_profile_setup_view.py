from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.models import ConsentRecord, ConsentType, GenderBiologic, Profile, ProfileTypes
from apps.users.selectors.user_selectors import get_account_profile
from apps.users.validators import validar_cpf, validar_date_of_birth

User = get_user_model()


class SocialProfileSetupSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    cpf = serializers.CharField(max_length=11, required=False, allow_blank=True, validators=[validar_cpf])
    gender_biologic = serializers.ChoiceField(choices=GenderBiologic.choices)
    date_of_birth = serializers.DateField(validators=[validar_date_of_birth])
    terms_accepted = serializers.BooleanField()
    privacy_accepted = serializers.BooleanField()
    health_data_accepted = serializers.BooleanField()
    marketing_consent = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        required_acceptances = {
            'terms_accepted': 'Aceite os Termos de Uso para continuar.',
            'privacy_accepted': 'Leia e aceite a Política de Privacidade para continuar.',
            'health_data_accepted': 'Confirme seu consentimento para o tratamento de dados de saúde.',
        }
        errors = {field: message for field, message in required_acceptances.items() if not attrs[field]}
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class SocialProfileSetupView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SocialProfileSetupSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                if get_account_profile(user) is not None:
                    return Response({'profile_setup_required': False})

                Profile.objects.create(
                    owner_user=user,
                    profile_type=ProfileTypes.TITULAR,
                    full_name=data['full_name'],
                    cpf=data.get('cpf') or None,
                    gender_biologic=data['gender_biologic'],
                    date_of_birth=data['date_of_birth'],
                )
                consent_types = [ConsentType.TERMOS_DE_USO, ConsentType.DADOS_SENSIVEIS_SAUDE]
                if data['marketing_consent']:
                    consent_types.append(ConsentType.COMUNICACAO_MARKETING)
                ConsentRecord.objects.bulk_create([
                    ConsentRecord(
                        user=user,
                        consent_type=consent_type,
                        terms_version='1.0',
                        ip_address=request.META.get('REMOTE_ADDR'),
                    )
                    for consent_type in consent_types
                ])
        except IntegrityError as error:
            diagnostics = getattr(error.__cause__, 'diag', None)
            if getattr(diagnostics, 'constraint_name', None) != 'idx_profiles_cpf_unique_active':
                raise
            raise serializers.ValidationError({'cpf': 'Este CPF já está cadastrado.'}) from error

        return Response({'profile_setup_required': False}, status=status.HTTP_201_CREATED)
