from rest_framework import serializers
from apps.emergency.models import ExpoPushToken


class ExpoPushTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpoPushToken
        fields = ['id', 'token', 'device_name', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']