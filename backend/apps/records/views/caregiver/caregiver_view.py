from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from apps.records.models import CaregiverLink, StatusCaregiver
from apps.users.models import Profile
from apps.records.serializers.caregiver import CaregiverLinkSerializer, CaregiverInviteSerializer
from apps.records.permissions import IsProfileOwner, HasProfileAccess
from django.shortcuts import get_object_or_404


class CaregiverInviteView(generics.CreateAPIView):
    """Usuário Principal convida um cuidador para gerenciar um dependente."""
    serializer_class = CaregiverInviteSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]

    def perform_create(self, serializer):
        # O owner é o usuário logado
        # A validação de owner é feita pela permissão IsProfileOwner
        profile = Profile.objects.get(id=serializer.validated_data['dependent_profile_id'])
        # Verificação adicional (já feita no serializer)
        serializer.save()


class CaregiverAcceptView(generics.UpdateAPIView):
    """Cuidador aceita um convite pendente."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = CaregiverLink.objects.all()
    lookup_field = 'invite_token'

    def update(self, request, *args, **kwargs):
        link = self.get_object()
        
        # Verifica se o convite está pendente
        if link.status != StatusCaregiver.PENDENTE:
            return Response(
                {"detail": "Este convite já foi processado."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Verifica se o convite expirou
        if link.invite_expires_at and link.invite_expires_at < timezone.now():
            return Response(
                {"detail": "Este convite expirou."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Verifica se o usuário logado é o cuidador (ou o email convidado)
        if link.caregiver_user and link.caregiver_user != request.user:
            return Response(
                {"detail": "Este convite não é para você."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Se o link ainda não tem caregiver_user (convidado ainda não tem conta)
        if not link.caregiver_user:
            # Vincula o usuário logado como cuidador
            link.caregiver_user = request.user
        elif link.caregiver_user != request.user:
            raise PermissionDenied("Este convite não pertence a você.")
        
        # Atualiza status
        link.status = StatusCaregiver.ATIVO
        link.save()
        
        serializer = self.get_serializer(link)
        return Response(serializer.data)


class CaregiverRevokeView(generics.UpdateAPIView):
    """Usuário Principal revoga o acesso de um cuidador."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]
    queryset = CaregiverLink.objects.all()
    lookup_field = 'id'

    def update(self, request, *args, **kwargs):
        link = self.get_object()
        
        if link.status != StatusCaregiver.ATIVO:
            return Response(
                {"detail": "Este vínculo não está ativo."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        link.status = StatusCaregiver.REVOGADO
        link.revoked_at = timezone.now()
        link.save()
        
        serializer = self.get_serializer(link)
        return Response(serializer.data)


class CaregiverListView(generics.ListAPIView):
    """Lista os cuidadores de um dependente específico (usado pelo owner)."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]

    def get_queryset(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        # A permissão IsProfileOwner garante que o usuário é o owner do perfil
        return CaregiverLink.objects.filter(dependent_profile=profile)


class MyDependentsListView(generics.ListAPIView):
    """Lista os dependentes que o cuidador atual gerencia (usado pelo cuidador)."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return CaregiverLink.objects.filter(
            caregiver_user=user,
            status=StatusCaregiver.ATIVO
        ).select_related('dependent_profile')