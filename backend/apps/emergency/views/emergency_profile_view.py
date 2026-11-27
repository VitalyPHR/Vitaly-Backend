import secrets
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied, NotFound
from apps.users.models import Profile
from apps.emergency.models import EmergencyProfile
from apps.emergency.serializers import (
    EmergencyProfileSerializer,
    EmergencyProfileUpdateSerializer,
)
from apps.records.permissions import HasProfileAccess
from django.core.cache import cache
from django.conf import settings
from apps.emergency.cache import (
    key_token, key_profile,
    EMERGENCY_TOKEN_TTL, EMERGENCY_PROFILE_TTL,
)
from apps.sharing.models import AuditAction
from common.services import log_audit_action


def generate_unique_public_token() -> str:
    """Gera um token seguro e único para o QR Code."""
    while True:
        token = secrets.token_urlsafe(24)
        if not EmergencyProfile.all_objects.filter(public_token=token).exists():
            return token
        

class EmergencyProfileView(generics.RetrieveUpdateAPIView):
    """
    GET: Retorna o perfil crítico de um perfil.
    PUT/PATCH: Cria ou atualiza o perfil crítico.
    """
    serializer_class = EmergencyProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")
        emergency_profile, _ = EmergencyProfile.objects.get_or_create(
            profile=profile, defaults={'public_token': generate_unique_public_token()},
        )

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='EMERGENCY_PROFILE',
            resource_id=emergency_profile.id,
            request=self.request
        )
        return emergency_profile

    def update(self, request, *args, **kwargs):
        emergency_profile = self.get_object()
        serializer = EmergencyProfileUpdateSerializer(
            emergency_profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        log_audit_action(
            acting_user=request.user,
            profile=emergency_profile.profile,
            action=AuditAction.EDICAO,
            resource_type='EMERGENCY_PROFILE',
            resource_id=emergency_profile.id,
            request=request
        )
        return Response(EmergencyProfileSerializer(emergency_profile).data)
    
    
class EmergencyProfileTokenView(APIView):
    """
    Retorna o token público do perfil de emergência.
    Se ainda não existir, gera um novo.
    Apenas o dono/cuidador com acesso pode solicitar.
    Cacheado por 1 hora (invalidação automática em alterações via signals)
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, profile_id):
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")
        # Cache por profile_id
        cache_key = key_token(profile_id)
        cached = cache.get(cache_key)
        if cached:
            return Response(cached, status=status.HTTP_200_OK)

        emergency_profile, created = EmergencyProfile.objects.get_or_create(
            profile=profile,
            defaults={'public_token': generate_unique_public_token()}
        )
        if not emergency_profile.public_token:
            emergency_profile.public_token = generate_unique_public_token()
            emergency_profile.save(update_fields=['public_token'])

        data = {
            'public_token': emergency_profile.public_token,
            'profile_id': str(profile.id),
            'profile_name': profile.full_name,
        }
        cache.set(cache_key, data, timeout=EMERGENCY_TOKEN_TTL)

        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='EMERGENCY_PROFILE',
            resource_id=emergency_profile.id,
            request=request
        )
        return Response(data)  

    
class EmergencyProfileQRCodeView(APIView):
    """
    Gera e retorna a imagem PNG do QR Code do perfil de emergência.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, profile_id):
        import qrcode
        from io import BytesIO

        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")

        emergency_profile, _ = EmergencyProfile.objects.get_or_create(
            profile=profile,
            defaults={'public_token': generate_unique_public_token()}
        )

        if not emergency_profile.public_token:
            emergency_profile.public_token = generate_unique_public_token()
            emergency_profile.save(update_fields=['public_token'])

        # Monta a URL pública que o socorrista vai acessar
        # Ajuste o domínio conforme o ambiente (produção: https://vitaly.com)
        frontend_url = settings.SHARING_BASE_URL
        public_url = f"{frontend_url}/emergency/public/{emergency_profile.public_token}"

        # Gera a imagem do QR Code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,  # Alta correção
            box_size=10,
            border=2,
        )
        qr.add_data(public_url)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)

        return HttpResponse(buffer.getvalue(), content_type='image/png')
