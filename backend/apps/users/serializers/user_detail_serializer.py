from rest_framework import serializers
from apps.users.models import User, Profile
from apps.users.selectors.user_selectors import get_account_profile
from apps.users.serializers.profile import ProfileSummarySerializer


class UserDetailSerializer(serializers.ModelSerializer):
    profile = serializers.SerializerMethodField()
    dependents_summary = serializers.SerializerMethodField()
    caregiver_dependents_summary = serializers.SerializerMethodField()
    profile_setup_required = serializers.SerializerMethodField()
    has_usable_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'created_at', 'updated_at',
                  'profile', 'dependents_summary', 'caregiver_dependents_summary', 'profile_setup_required', 'has_usable_password']
        read_only_fields = ('email', 'role')

    def get_profile(self, obj):
        profile = get_account_profile(obj)
        return ProfileSummarySerializer(profile).data if profile else None

    def get_profile_setup_required(self, obj) -> bool:
        return get_account_profile(obj) is None

    def get_has_usable_password(self, obj) -> bool:
        return bool(obj.password) and obj.has_usable_password()

    def get_dependents_summary(self, obj):
        # Se for cuidador, retorna lista resumida dos dependentes vinculados
        # Exemplo: perfis onde owner_user = obj e profile_type != 'TITULAR'
        if obj.role == 'USUARIO_PRINCIPAL':  # ou se tiver perfis de dependentes
            dependents = Profile.objects.filter(owner_user=obj).exclude(profile_type='TITULAR')
            return ProfileSummarySerializer(dependents, many=True).data
        return []


    def get_caregiver_dependents_summary(self, obj):
        """
        Perfis que o usuário acompanha como CUIDADOR ativo
        (vindos de CaregiverLink ATIVO).
        Retorna a MESMA forma de ProfileSummary.
        """
        from apps.records.models import CaregiverLink, StatusCaregiver
        from apps.users.serializers.profile import ProfileSummarySerializer

        links = (
            CaregiverLink.objects
            .filter(caregiver_user=obj, status=StatusCaregiver.ATIVO)
            .select_related('dependent_profile')
        )
        profiles = [link.dependent_profile for link in links if link.dependent_profile_id]
        return ProfileSummarySerializer(profiles, many=True).data
