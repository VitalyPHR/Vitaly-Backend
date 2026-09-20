from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from apps.users.models import Profile
from apps.emergency.models import SosEventsLog
from apps.emergency.serializers import (
    SosEventSerializer,
    SosTriggerSerializer,
    SosResolveSerializer,
)
from apps.emergency.services.emergency_services import (
    trigger_sos_alert,
    resolve_sos_alert,
)
from apps.records.permissions import HasProfileAccess


class SosTriggerView(APIView):
    """
    Dispara um evento SOS para um perfil.
    - Cria o registro em SosEventsLog
    - Cria notificações para todos os contatos de emergência
    - Retorna o evento com os contatos notificados
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = SosTriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile_id = serializer.validated_data['profile_id']
        profile = get_object_or_404(Profile, id=profile_id)

        if not HasProfileAccess().has_object_permission(request, self, profile):
            raise PermissionDenied("Você não tem permissão para disparar SOS deste perfil.")

        sos_event = trigger_sos_alert(
            profile=profile,
            trigger_source=serializer.validated_data['trigger_source'],
            latitude=serializer.validated_data.get('latitude'),
            longitude=serializer.validated_data.get('longitude'),
            accuracy_meters=serializer.validated_data.get('accuracy_meters'),
        )

        return Response(
            SosEventSerializer(sos_event).data,
            status=status.HTTP_201_CREATED
        )


class SosEventListView(generics.ListAPIView):
    """
    Lista os eventos SOS de um perfil.
    - Aceita filtro ?profile_id=uuid
    - Aceita filtro ?status=ALERTA_DISPARADO
    """
    serializer_class = SosEventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profile_id = self.request.query_params.get('profile_id')
        if not profile_id:
            # Sem filtro de perfil: retorna eventos dos perfis do usuário
            queryset = SosEventsLog.objects.filter(
                profile__owner_user=self.request.user
            )
        else:
            profile = get_object_or_404(Profile, id=profile_id)
            if not HasProfileAccess().has_object_permission(self.request, self, profile):
                raise PermissionDenied("Você não tem permissão para acessar este perfil.")
            queryset = SosEventsLog.objects.filter(profile=profile)

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset.order_by('-event_datetime').select_related('profile', 'resolved_by_user')


class SosEventDetailView(generics.RetrieveAPIView):
    """
    Detalhe de um evento SOS específico.
    """
    serializer_class = SosEventSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = SosEventsLog.objects.all()
    lookup_field = 'id'

    def get_object(self):
        event = super().get_object()
        if not HasProfileAccess().has_object_permission(self.request, self, event.profile):
            raise PermissionDenied("Você não tem permissão para acessar este evento.")
        return event


class SosEventResolveView(APIView):
    """
    Atualiza o status de um evento SOS (RESOLVIDO, FALSO_ALARME, SOCORRO_A_CAMINHO).
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id, *args, **kwargs):
        event = get_object_or_404(SosEventsLog, id=id)

        if not HasProfileAccess().has_object_permission(request, self, event.profile):
            raise PermissionDenied("Você não tem permissão para atualizar este evento.")

        serializer = SosResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data['status']

        if new_status == 'SOCORRO_A_CAMINHO':
            # Apenas atualiza o status sem marcar como resolvido
            event.status = new_status
            event.save(update_fields=['status'])
        else:
            event = resolve_sos_alert(
                sos_event=event,
                resolved_by_user=request.user,
                new_status=new_status,
            )

        return Response(SosEventSerializer(event).data, status=status.HTTP_200_OK)