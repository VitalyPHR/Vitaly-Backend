from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.users.models import Profile
from apps.records.models import LabResult
from apps.records.serializers.lab_result_serializer import LabResultSerializer
from apps.records.permissions import HasProfileAccess
from apps.sharing.models import AuditAction
from common.services import log_audit_action


class LabResultListCreateView(generics.ListCreateAPIView):
    """
    Listar e criar resultados de exames laboratoriais.

    Filtros opcionais (query params):
    - ?profile_id=<uuid>          → filtra por perfil
    - ?test_name=glicemia         → busca parcial no nome do exame
    - ?from_date=YYYY-MM-DD       → resultados coletados a partir desta data
    - ?to_date=YYYY-MM-DD         → resultados coletados até esta data
    - ?latest=true                → apenas o último resultado de cada test_name
                                    (útil para "panorama atual do paciente")
    """
    serializer_class = LabResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        # Log de visualização da listagem
        profile_id = self.request.query_params.get('profile_id')
        profile = None
        if profile_id:
            profile = get_object_or_404(Profile, id=profile_id)
        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='LAB_RESULT_LIST',
            resource_id=None,
            request=self.request
        )
        return response

    def get_queryset(self):
        profile_id = self.request.query_params.get('profile_id')

        # 1. Escopo: por perfil ou por todos os perfis do usuário
        if profile_id:
            profile = get_object_or_404(Profile, id=profile_id)
            if not HasProfileAccess().has_object_permission(self.request, self, profile):
                raise PermissionDenied("Você não tem permissão para acessar este perfil.")
            queryset = LabResult.objects.filter(profile=profile)
        else:
            queryset = LabResult.objects.filter(profile__owner_user=self.request.user)

        # 2. Filtro por nome do exame
        test_name = self.request.query_params.get('test_name')
        if test_name:
            queryset = queryset.filter(test_name__icontains=test_name)

        # 3. Filtro por período
        from_date = self.request.query_params.get('from_date')
        if from_date:
            queryset = queryset.filter(collected_at__gte=from_date)

        to_date = self.request.query_params.get('to_date')
        if to_date:
            queryset = queryset.filter(collected_at__lte=to_date)

        # 4. Apenas o último resultado por exame (DISTINCT ON do PostgreSQL)
        latest = self.request.query_params.get('latest')
        if latest and latest.lower() == 'true':
            return queryset.order_by('test_name', '-collected_at').distinct('test_name')

        return queryset.order_by('-collected_at')

    def perform_create(self, serializer):
        profile_id = self.request.data.get('profile')
        if not profile_id:
            raise PermissionDenied("O campo 'profile' é obrigatório.")

        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para criar resultados neste perfil.")

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.CRIACAO,
            resource_type='LAB_RESULT',
            resource_id=None,  # Será preenchido após a criação
            request=self.request
        )

        serializer.save(profile=profile)


class LabResultDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Detalhar, atualizar (PATCH/PUT) ou deletar (soft delete) um resultado.
    """
    serializer_class = LabResultSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = LabResult.objects.all()
    lookup_field = 'id'

    def get_object(self):
        obj = super().get_object()
        if not HasProfileAccess().has_object_permission(self.request, self, obj.profile):
            raise PermissionDenied("Você não tem permissão para acessar este resultado.")
        
        log_audit_action(
            acting_user=self.request.user,
            profile=obj.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='LAB_RESULT',
            resource_id=obj.id,
            request=self.request
        )
        return obj