from rest_framework import serializers
from apps.users.models import User, Profile
from apps.users.serializers.profile import ProfileSummarySerializer


class UserDetailSerializer(serializers.ModelSerializer):
    profile = serializers.SerializerMethodField()
    dependents_summary = serializers.SerializerMethodField()
    caregiver_dependents_summary = serializers.SerializerMethodField()  
    
    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'created_at', 'updated_at', 
                  'profile', 'dependents_summary', 'caregiver_dependents_summary']

    def get_profile(self, obj):
        # Supondo que cada usuário tenha um único perfil titular (linked_user = obj ou owner_user = obj)
        # Ajuste a lógica conforme sua regra de negócio.
        profile = Profile.objects.filter(owner_user=obj, profile_type='TITULAR').first()
        if not profile:
            # Fallback: busca qualquer perfil vinculado (se for dependente)
            profile = Profile.objects.filter(linked_user=obj).first()
        return ProfileSummarySerializer(profile).data if profile else None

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