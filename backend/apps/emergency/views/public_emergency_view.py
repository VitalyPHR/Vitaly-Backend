import hashlib
from django.shortcuts import get_object_or_404
from django.core.cache import cache
from django.http import HttpResponse
from django.utils.http import http_date, parse_http_date_safe
from django.utils import timezone
from django.conf import settings
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.emergency.models import EmergencyProfile
from apps.emergency.serializers import EmergencyProfilePublicSerializer
from apps.emergency.cache import key_public_profile, EMERGENCY_PUBLIC_TTL
from apps.sharing.models import AuditAction
from common.services import log_audit_action


def _compute_etag(emergency_profile) -> str:
    """ETag determinístico baseado no token + última modificação."""
    raw = f"{emergency_profile.public_token}:{emergency_profile.last_updated_at.isoformat()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class PublicEmergencyProfileView(APIView):
    """
    Acesso público à ficha crítica via QR Code.
    Suporta:
    - Cache em Redis (15min)
    - ETag + Last-Modified (para cache condicional)
    - 304 Not Modified quando nada mudou
    - Cache-Control público (CDN-friendly)
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token):
        cache_key = key_public_profile(token)
        cached = cache.get(cache_key)

        # 1. Cache miss → buscar no banco
        emergency_profile = None
        if cached is None:
            try:
                emergency_profile = EmergencyProfile.objects.select_related(
                    'profile'
                ).prefetch_related('profile__emergency_contacts').get(
                    public_token=token
                )
            except EmergencyProfile.DoesNotExist:
                return Response(
                    {"detail": "Ficha de emergência não encontrada."},
                    status=status.HTTP_404_NOT_FOUND
                )

            data = EmergencyProfilePublicSerializer(emergency_profile).data
            data['_etag'] = _compute_etag(emergency_profile)
            data['_last_modified'] = emergency_profile.last_updated_at.isoformat()

            cache.set(cache_key, data, timeout=EMERGENCY_PUBLIC_TTL)
        else:
            data = cached

        # 2. Verifica ETag (If-None-Match)
        etag = data.get('_etag')
        client_etag = request.headers.get('If-None-Match', '').strip('"')
        if etag and client_etag == etag:
            response = HttpResponse(status=status.HTTP_304_NOT_MODIFIED)
            response['ETag'] = f'"{etag}"'
            return response

        # 3. Verifica Last-Modified (If-Modified-Since)
        last_modified_iso = data.get('_last_modified')
        client_modified = request.headers.get('If-Modified-Since')
        if not client_etag and last_modified_iso and client_modified:
            try:
                last_modified_ts = timezone.datetime.fromisoformat(last_modified_iso).timestamp()
                client_ts = parse_http_date_safe(client_modified)
                if client_ts and last_modified_ts <= client_ts:
                    response = HttpResponse(status=status.HTTP_304_NOT_MODIFIED)
                    response['ETag'] = f'"{etag}"'
                    return response
            except (ValueError, AttributeError):
                pass

        # 4. Monta resposta com headers de cache
        # Remove campos internos do body
        body = {k: v for k, v in data.items() if not k.startswith('_')}

        response = Response(body, status=status.HTTP_200_OK)
        if etag:
            response['ETag'] = f'"{etag}"'
        if last_modified_iso:
            response['Last-Modified'] = http_date(
                timezone.datetime.fromisoformat(last_modified_iso).timestamp()
            )
        response['Cache-Control'] = 'private, no-cache, must-revalidate'

        if emergency_profile is None:
            emergency_profile = get_object_or_404(
                EmergencyProfile.objects.select_related('profile'), public_token=token,
            )

        log_audit_action(
            acting_user=None,
            profile=emergency_profile.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='EMERGENCY_PROFILE_PUBLIC',
            resource_id=emergency_profile.id,
            request=request
        )
        return response
