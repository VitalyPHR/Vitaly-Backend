from rest_framework import serializers
from apps.emergency.models import EmergencyContact


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = [
            'id', 'profile', 'contact_name', 'phone_number',
            'phone_secondary', 'relationship', 'priority_order',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'profile', 'created_at', 'updated_at']