from rest_framework import serializers
from apps.emergency.models import SosEventsLog
from apps.emergency.serializers.sos_notification_serializer import SosNotificationSerializer


class SosEventSerializer(serializers.ModelSerializer):
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)
    notifications = SosNotificationSerializer(many=True, read_only=True)
    resolved_by_email = serializers.CharField(source='resolved_by_user.email', read_only=True)

    class Meta:
        model = SosEventsLog
        fields = [
            'id',
            'profile',
            'profile_name',
            'trigger_source',
            'event_datetime',
            'latitude',
            'longitude',
            'accuracy_meters',
            'status',
            'resolved_by_user',
            'resolved_by_email',
            'resolved_at',
            'notifications',
        ]
        read_only_fields = [
            'id', 'event_datetime', 'status',
            'resolved_by_user', 'resolved_at',
        ]


class SosTriggerSerializer(serializers.Serializer):
    """
    Payload esperado para disparar um SOS.
    """
    profile_id = serializers.UUIDField(required=True)
    trigger_source = serializers.ChoiceField(
        choices=['APP_BUTTON', 'WEARABLE_FALL_DETECT', 'VOICE_COMMAND'],
        default='APP_BUTTON'
    )
    latitude = serializers.DecimalField(
        max_digits=10, decimal_places=8,
        required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=11, decimal_places=8,
        required=False, allow_null=True
    )
    accuracy_meters = serializers.IntegerField(
        required=False, allow_null=True
    )


class SosResolveSerializer(serializers.Serializer):
    """
    Payload para atualizar o status de um evento SOS.
    """
    status = serializers.ChoiceField(
        choices=['RESOLVIDO', 'FALSO_ALARME', 'SOCORRO_A_CAMINHO']
    )