from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.sharing.models import SharedLink, SharedLinkScope


# ═══════════════════════════════════════════════════════════════
# 1. CRIAÇÃO (input)
# ═══════════════════════════════════════════════════════════════
class SharedLinkCreateSerializer(serializers.Serializer):
    """
    Payload para criação de um link compartilhado.

    Regras:
    - `expires_at` deve ser no futuro e no máximo 30 dias à frente.
    - `scope=DOCUMENTO_UNICO` exige `resource_id`.
    - `scope=PERFIL_EMERGENCIA` e `PRONTUARIO_COMPLETO` **não** aceitam `resource_id`.
    - `max_views` (opcional): quando atingido, o link é bloqueado.
    """
    MAX_DAYS_AHEAD = 30

    profile_id = serializers.UUIDField()
    scope = serializers.ChoiceField(choices=SharedLinkScope.choices)
    expires_at = serializers.DateTimeField()
    max_views = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    resource_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_expires_at(self, value):
        now = timezone.now()
        if value <= now:
            raise serializers.ValidationError("A data de expiração deve ser futura.")
        limit = now + timedelta(days=self.MAX_DAYS_AHEAD)
        if value > limit:
            raise serializers.ValidationError(
                f"A data de expiração não pode passar de {self.MAX_DAYS_AHEAD} dias."
            )
        return value

    def validate(self, data):
        scope = data['scope']
        resource_id = data.get('resource_id')

        if scope == SharedLinkScope.DOCUMENTO_UNICO and not resource_id:
            raise serializers.ValidationError({
                'resource_id': 'Obrigatório quando o escopo é DOCUMENTO_UNICO.'
            })
        if scope != SharedLinkScope.DOCUMENTO_UNICO and resource_id:
            raise serializers.ValidationError({
                'resource_id': 'Só é permitido quando o escopo é DOCUMENTO_UNICO.'
            })
        return data


# ═══════════════════════════════════════════════════════════════
# 2. LEITURA PARA O DONO (output autenticado)
# ═══════════════════════════════════════════════════════════════
class SharedLinkSerializer(serializers.ModelSerializer):
    """
    Resposta para o dono/cuidador. Inclui a URL completa e flags de estado.
    """
    share_url = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()
    is_revoked = serializers.SerializerMethodField()
    is_view_limit_reached = serializers.SerializerMethodField()
    is_active = serializers.SerializerMethodField()
    created_by_email = serializers.CharField(source='created_by_user.email', read_only=True)

    class Meta:
        model = SharedLink
        fields = [
            'id',
            'profile',
            'created_by_user',
            'created_by_email',
            'scope',
            'resource_id',
            'access_token',
            'share_url',
            'expires_at',
            'max_views',
            'view_count',
            'revoked_at',
            'created_at',
            'is_expired',
            'is_revoked',
            'is_view_limit_reached',
            'is_active',
        ]
        read_only_fields = [
            'id', 'profile', 'created_by_user', 'created_by_email',
            'scope', 'resource_id', 'access_token', 'expires_at',
            'max_views', 'view_count', 'revoked_at', 'created_at',
        ]

    def get_share_url(self, obj):
        return f"{settings.SHARING_BASE_URL}/shared/{obj.access_token}"

    def get_is_expired(self, obj):
        return obj.expires_at <= timezone.now()

    def get_is_revoked(self, obj):
        return obj.revoked_at is not None

    def get_is_view_limit_reached(self, obj):
        return obj.max_views is not None and obj.view_count >= obj.max_views

    def get_is_active(self, obj):
        return not (
            self.get_is_expired(obj)
            or self.get_is_revoked(obj)
            or self.get_is_view_limit_reached(obj)
        )


# ═══════════════════════════════════════════════════════════════
# 3. ENVELOPE PÚBLICO (metadados do link para o consumidor)
# ═══════════════════════════════════════════════════════════════
class PublicSharedLinkEnvelopeSerializer(serializers.Serializer):
    """
    Metadados do link apresentados ao consumidor público (médico, terceiro).
    Não expõe `access_token` nem dados do criador.
    """
    scope = serializers.CharField()
    expires_at = serializers.DateTimeField()
    views_remaining = serializers.SerializerMethodField()

    def get_views_remaining(self, obj):
        if obj.max_views is None:
            return None
        return max(0, obj.max_views - obj.view_count)


# ═══════════════════════════════════════════════════════════════
# 4. RESPOSTA POR ESCOPO
# ═══════════════════════════════════════════════════════════════

# Reaproveita o serializer público já existente em emergency
from apps.emergency.serializers import EmergencyProfilePublicSerializer


class PublicEmergencyResponseSerializer(serializers.Serializer):
    """
    Scope = PERFIL_EMERGENCIA.
    Retorna apenas dados críticos (RN02): tipo sanguíneo, alergias,
    doenças crônicas e contatos. Nunca exames ou receitas.
    """
    link = PublicSharedLinkEnvelopeSerializer()
    data = EmergencyProfilePublicSerializer()


class PublicDocumentResponseSerializer(serializers.Serializer):
    """
    Scope = DOCUMENTO_UNICO.
    Metadados do documento + URL assinada para download.
    """
    link = PublicSharedLinkEnvelopeSerializer()
    data = serializers.DictField()


class PublicFullRecordResponseSerializer(serializers.Serializer):
    """
    Scope = PRONTUARIO_COMPLETO.
    Super resumo estruturado do prontuário (info clínica essencial).
    NÃO é um dump completo — exames/exames retornam apenas os mais
    recentes ou os relevantes (ex: valores fora da referência).
    """
    link = PublicSharedLinkEnvelopeSerializer()
    data = serializers.DictField()