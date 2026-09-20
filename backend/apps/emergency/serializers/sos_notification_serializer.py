from rest_framework import serializers
from apps.emergency.models import SosNotification


class SosNotificationSerializer(serializers.ModelSerializer):
    contact_name = serializers.CharField(source='emergency_contact.contact_name', read_only=True)
    contact_phone = serializers.CharField(source='emergency_contact.phone_number', read_only=True)

    class Meta:
        model = SosNotification
        fields = [
            'id',
            'emergency_contact',
            'contact_name',
            'contact_phone',
            'notified_at',
            'delivery_status',
        ]
        read_only_fields = ['id', 'notified_at']