from rest_framework import serializers
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.emergency.serializers import EmergencyContactSerializer


class EmergencyProfileSerializer(serializers.ModelSerializer):
    contacts = EmergencyContactSerializer(source='profile.emergency_contacts', many=True, read_only=True)
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)

    class Meta:
        model = EmergencyProfile
        fields = [
            'id', 'profile', 'profile_name', 'public_token',
            'blood_type', 'weight_kg', 'is_organ_donor',
            'allergies_list', 'continuous_medications',
            'surgical_history', 'additional_notes',
            'chronic_conditions_list', 'last_updated_at',
            'contacts',
        ]
        read_only_fields = ['id', 'public_token', 'last_updated_at']
        
    
    
class EmergencyProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyProfile
        fields = [
            'blood_type', 'weight_kg', 'is_organ_donor',
            'allergies_list', 'continuous_medications',
            'surgical_history', 'additional_notes',
            'chronic_conditions_list',
        ]


class EmergencyProfilePublicSerializer(serializers.ModelSerializer):
    """
    Serializer para acesso público (RN02): retorna apenas dados críticos.
    """
    contacts = EmergencyContactSerializer(
        source='profile.emergency_contacts',
        many=True,
        read_only=True
    )
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)

    class Meta:
        model = EmergencyProfile
        fields = [
            'profile_name', 'blood_type', 'weight_kg',
            'is_organ_donor', 'allergies_list', 'continuous_medications',
            'chronic_conditions_list', 'surgical_history',
            'additional_notes', 'last_updated_at', 'contacts',
        ]