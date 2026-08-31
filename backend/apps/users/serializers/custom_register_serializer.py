from rest_framework import serializers
from dj_rest_auth.registration.serializers import RegisterSerializer
from apps.users.models import ConsentRecord, ConsentType,  Profile, GenderBiologic, ProfileTypes, ViewModePreferences
from datetime import date
from django.contrib.auth import get_user_model
User = get_user_model()
import re
from apps.users.validators import validar_cpf, validate_gender_biologic, validar_email, validar_date_of_birth
from django.core.exceptions import ValidationError as DjangoValidationError



class CustomRegisterSerializer(RegisterSerializer):
    full_name = serializers.CharField(max_length=255, write_only=True, required=True)
    cpf = serializers.CharField(max_length=11, write_only=True, required=False, allow_blank=True, validators=[validar_cpf])
    gender_biologic = serializers.ChoiceField(choices=GenderBiologic.choices, write_only=True, required=True, validators=[validate_gender_biologic])
    date_of_birth = serializers.DateField(write_only=True, required=True, validators=[validar_date_of_birth])
    terms_accepted = serializers.BooleanField(write_only=True, required=True, allow_null=False, error_messages={'required': 'Você deve aceitar os termos de uso para se registrar.'})
    marketing_consent = serializers.BooleanField(write_only=True, required=False, default=False)

    
    def validate_email(self, email):
        """Validaçãoi de unicidade de email (obrigatória)."""
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError('Já existe um usuário com este email.')
        return email
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'username' in self.fields:
            self.fields.pop('username')


    def validate_email(self, email):
        """Validaçãoi de unicidade de email (obrigatória)."""
        validar_email(email)
        return email


    def validate(self, data):

        data = super().validate(data)
        
        senha1 = data.get('password1')
        
        if senha1 and len(senha1) < 14:
            raise serializers.ValidationError({
                'password1': (
                    'A senha deve ter pelo menos 14 caracteres.'
                )
            })
        
        senha2 = data.get('password2')
        
        if senha1 != senha2:
            raise serializers.ValidationError({
                'password2': (
                    'As senhas não coincidem.'
                )
            })
            
        terms_accepted = data.get('terms_accepted', False)
        
        if not terms_accepted:
            raise serializers.ValidationError({
                'terms_accepted': (
                    'Você deve aceitar os termos de uso para se registrar.'
                )
            })
        

        # validação de Email (futuramente)
        return data

    def save(self, request):
        user = super().save(request)
        # Cria perfil
        Profile.objects.create(
            owner_user=user,
            linked_user=None,
            profile_type=ProfileTypes.TITULAR,
            full_name=self.validated_data.get('full_name'),
            cpf=self.validated_data.get('cpf', ''),
            gender_biologic=self.validated_data.get('gender_biologic'),
            date_of_birth=self.validated_data.get('date_of_birth'),
            view_mode_preference=ViewModePreferences.PADRAO,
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