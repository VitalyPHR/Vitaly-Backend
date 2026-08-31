from rest_framework import serializers
from apps.users.models import Profile, ProfileTypes, GenderBiologic, ViewModePreferences
from apps.users.validators import validar_cpf, validar_date_of_birth
from apps.users.validators import validate_gender_biologic as validar_gender_biologic
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.users.models import GenderBiologic


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer para atualização de perfis (campos editáveis).
    """
    gender_biologic = serializers.ChoiceField(choices=GenderBiologic.choices, validators=[validar_gender_biologic], required=False)
    date_of_birth = serializers.DateField(validators=[validar_date_of_birth], required=False)
    cpf = serializers.CharField(max_length=11, validators=[validar_cpf], required=False)

    class Meta:
        model = Profile
        fields = [
            'full_name',
            'cpf',
            'gender_biologic',
            'date_of_birth',
            'view_mode_preference',
        ]
