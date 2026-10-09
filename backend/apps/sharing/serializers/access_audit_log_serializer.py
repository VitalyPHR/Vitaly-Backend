from rest_framework import serializers

from apps.sharing.models import AccessAuditLog


class AccessAuditLogSerializer(serializers.ModelSerializer):
    """
    Serializer read-only para o histórico de auditoria (LGPD).

    Exibe quem acessou o quê, quando e de qual IP — usado tanto no
    endpoint autenticado (`/api/audit-logs/`) quanto em relatórios.
    """
    acting_user_email = serializers.CharField(
        source='acting_user.email',
        read_only=True,
        allow_null=True,
    )
    profile_name = serializers.CharField(
        source='profile.full_name',
        read_only=True,
        allow_null=True,
    )
    action_display = serializers.CharField(
        source='get_action_display',
        read_only=True,
    )

    class Meta:
        model = AccessAuditLog
        fields = [
            'id',
            'acting_user',
            'acting_user_email',
            'profile',
            'profile_name',
            'action',
            'action_display',
            'resource_type',
            'resource_id',
            'ip_address',
            'created_at',
        ]
        # Auditoria é imutável — todos os campos são read-only.
        read_only_fields = [
            'id',
            'acting_user',
            'acting_user_email',
            'profile',
            'profile_name',
            'action',
            'action_display',
            'resource_type',
            'resource_id',
            'ip_address',
            'created_at',
        ]