from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from apps.records.models import CaregiverLink, StatusCaregiver
from apps.users.models import Profile
from apps.records.serializers.caregiver import (   CaregiverLinkSerializer,
    CaregiverInviteSerializer,
    CaregiverInviteInfoSerializer,
    MyPendingInviteSerializer,
)
from apps.records.permissions import IsProfileOwner, HasProfileAccess
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import NotFound
from django.db.models import Q
from common.services import log_audit_action
from apps.sharing.models import AuditAction


class CaregiverInviteView(generics.CreateAPIView):
    """Usuário Principal convida um cuidador para gerenciar um dependente."""
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        # 1. Valida os dados de entrada
        serializer = CaregiverInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # 2. Verifica se o usuário é o owner do perfil
        profile = Profile.objects.get(id=serializer.validated_data['dependent_profile_id'])
        if profile.owner_user != request.user:
            raise PermissionDenied("Você não é o responsável por este perfil.")

        # 3. Cria o CaregiverLink
        link = serializer.save()

        # 4. Retorna a resposta usando o CaregiverLinkSerializer
        response_serializer = CaregiverLinkSerializer(link)
        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.CRIACAO,
            resource_type='CAREGIVER_LINK',
            resource_id=link.id,
            request=request
        )
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CaregiverAcceptView(generics.GenericAPIView):
    """Cuidador aceita um convite pendente."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = CaregiverLink.objects.all()
    lookup_field = 'invite_token'

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        # Busca o link pelo token (usando o lookup_field)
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
        if link.caregiver_user:
            if link.caregiver_user != request.user:
                return Response(
                    {"detail": "Este convite não é para você."},
                    status=status.HTTP_403_FORBIDDEN
                )
        else:
            # corresponde ao invited_email
            if link.invited_email != request.user.email:
                return Response(
                    {"detail": "Este convite não é para você."},
                    status=status.HTTP_403_FORBIDDEN
                )
            # Vincula o usuário logado como cuidador
            link.caregiver_user = request.user
        
        # Atualiza status
        link.status = StatusCaregiver.ATIVO
        link.save()
        
        serializer = self.get_serializer(link)
        log_audit_action(
            acting_user=request.user,
            profile=link.dependent_profile,
            action=AuditAction.ACEITO,
            resource_type='CAREGIVER_LINK',
            resource_id=link.id,
            request=request
        )
        return Response(serializer.data)


class CaregiverRevokeView(generics.GenericAPIView):
    """Usuário Principal revoga o acesso de um cuidador."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]
    queryset = CaregiverLink.objects.all()
    lookup_field = 'id'

    @transaction.atomic
    def post(self, request, *args, **kwargs):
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
        log_audit_action(
            acting_user=request.user,
            profile=link.dependent_profile,
            action=AuditAction.REMOCAO,
            resource_type='CAREGIVER_LINK',
            resource_id=link.id,
            request=request
        )
        return Response(serializer.data)


class CaregiverListView(generics.ListAPIView):
    """Lista os cuidadores de um dependente específico (usado pelo owner)."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)

        if profile.owner_user != self.request.user:
            raise PermissionDenied("Você não é o responsável por este perfil.")
        
        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='CAREGIVER_LINK_LIST',
            resource_id=None,
            request=self.request
        )
        # A permissão IsProfileOwner garante que o usuário é o owner do perfil
        return CaregiverLink.objects.filter(dependent_profile=profile)
    

class CaregiverInviteInfoView(generics.RetrieveAPIView):
    """
    Endpoint PÚBLICO: mostra info básica do convite.
    Usado na tela de aceitar convite ANTES do usuário logar.
    """
    serializer_class = CaregiverInviteInfoSerializer
    permission_classes = [AllowAny]
    queryset = CaregiverLink.objects.all()
    lookup_field = 'invite_token'

    def get_object(self):
        link = super().get_object()

        # Convite já usado / revogado
        if link.status != StatusCaregiver.PENDENTE:
            raise NotFound("Este convite não está mais disponível.")

        # Convite expirado
        if link.invite_expires_at and link.invite_expires_at < timezone.now():
            raise NotFound("Este convite expirou.")
        
        return link


class MyInvitesView(generics.ListAPIView):
    """
    Lista convites pendentes do usuário logado.
    Busca tanto por caregiver_user (já vinculado) quanto por invited_email
    (usuário criado depois do convite).
    """
    serializer_class = MyPendingInviteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        log_audit_action(
            acting_user=user,
            profile=None,
            action=AuditAction.VISUALIZACAO,
            resource_type='CAREGIVER_INVITE_LIST',
            resource_id=None,
            request=self.request
        )
        return (
            CaregiverLink.objects
            .filter(
                Q(caregiver_user=user) | Q(invited_email__iexact=user.email),
                status=StatusCaregiver.PENDENTE,
                invite_expires_at__gt=timezone.now(),
            )
            .select_related('dependent_profile', 'dependent_profile__owner_user')
        )
        

class MyDependentsListView(generics.ListAPIView):
    """Lista os dependentes que o cuidador atual gerencia (usado pelo cuidador)."""
    serializer_class = CaregiverLinkSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        log_audit_action(
            acting_user=user,
            profile=None,
            action=AuditAction.VISUALIZACAO,
            resource_type='CAREGIVER_DEPENDENT_LIST',
            resource_id=None,
            request=self.request
        )
        return CaregiverLink.objects.filter(
            caregiver_user=user,
            status=StatusCaregiver.ATIVO
        ).select_related('dependent_profile')