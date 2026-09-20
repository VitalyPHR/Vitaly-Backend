from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.emergency.models import EmergencyProfile
from apps.emergency.serializers import EmergencyProfilePublicSerializer
from apps.emergency.cache import key_public_profile, EMERGENCY_PUBLIC_TTL
from django.shortcuts import get_object_or_404
from django.core.cache import cache


class PublicEmergencyProfileView(APIView):
    """
    Acesso público à ficha crítica via token (QR Code).
    - Não requer autenticação.
    - Cacheado por 15 minutos (invalidação automática em alterações via signals).
    - Retorna APENAS dados críticos (RN02):
      tipo sanguíneo, alergias, doenças crônicas, contatos, etc.
    - Nunca retorna exames, receitas ou documentos.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # sem JWT

    def get(self, request, token):
        cache_key = key_public_profile(token)

        # 1. Tenta buscar do cache
        cached_data = cache.get(cache_key)
        if cached_data is not None:
            return Response(cached_data, status=status.HTTP_200_OK)

        # 2. Cache miss: busca no banco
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

        serializer = EmergencyProfilePublicSerializer(emergency_profile)
        data = serializer.data

        # 3. Salva no cache
        cache.set(cache_key, data, timeout=EMERGENCY_PUBLIC_TTL)

        return Response(data, status=status.HTTP_200_OK)