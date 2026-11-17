from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError

from apps.treatments.models import TreatmentSchedule, Treatment, StatusTreatmentSchedules
from apps.treatments.serializers.treatment_schedule_serializer import (
    TreatmentScheduleSerializer,
)
from apps.records.permissions import HasProfileAccess
from apps.sharing.models import AuditAction
from apps.treatments.pagination import CatalogPagination
from common.services import log_audit_action


class TreatmentScheduleListView(generics.ListAPIView):
    """
    Lista doses agendadas com filtros.

    Filtros (pelo menos um dos dois primeiros):
    - ?treatment_id=<uuid>   → doses de UM tratamento
    - ?profile_id=<uuid>     → doses de TODOS os tratamentos de um perfil
    (sem nenhum dos dois → doses dos tratamentos do próprio usuário logado)

    Filtros opcionais:
    - ?status=PENDENTE       → PENDENTE / TOMADO / ATRASADO / FALHADO
    - ?from_date=YYYY-MM-DD  → scheduled_datetime.date() >= from_date
    - ?to_date=YYYY-MM-DD    → scheduled_datetime.date() <= to_date
    - ?ordering=-scheduled_datetime  → ASC (padrão) ou DESC

    Exemplos:
    - /api/treatment-schedules/?treatment_id=X
    - /api/treatment-schedules/?treatment_id=X&status=PENDENTE&ordering=scheduled_datetime
    - /api/treatment-schedules/?profile_id=Y&from_date=2026-10-01&to_date=2026-10-31
    - /api/treatment-schedules/?profile_id=Y&status=PENDENTE
    """
    serializer_class = TreatmentScheduleSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    pagination_class = CatalogPagination

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params

        treatment_id = params.get('treatment_id')
        profile_id = params.get('profile_id')

        

        # ── Base ────────────────────────────────────────────
        qs = (
            TreatmentSchedule.objects
            .select_related(
                'treatment',
                'treatment__medication',
                'treatment__profile',
            )
        )

        # ── Escopo ──────────────────────────────────────────
        if treatment_id:
            # Verifica acesso ao perfil do tratamento
            try:
                treatment = Treatment.objects.select_related('profile').get(id=treatment_id)
            except (Treatment.DoesNotExist, ValueError):
                return qs.none()

            perm = HasProfileAccess()
            if not perm.has_object_permission(self.request, self, treatment.profile):
                return qs.none()

            qs = qs.filter(treatment_id=treatment_id)

        elif profile_id:
            qs = qs.filter(treatment__profile_id=profile_id)
            # HasProfileAccess já valida nas queries, mas garantimos
            # que o usuário é owner OU caregiver ativo do perfil:
            qs = qs.filter(
                # ou é dono
                treatment__profile__owner_user=user
            ) | qs.filter(
                # ou é caregiver ativo
                treatment__profile__caregiver_links__caregiver_user=user,
                treatment__profile__caregiver_links__status='ATIVO',
            )

        else:
            # Sem filtro → tudo dos tratamentos do próprio user
            qs = qs.filter(treatment__profile__owner_user=user)

        log_audit_action(
            acting_user=user,
            profile=None,
            action=AuditAction.VISUALIZACAO,
            resource_type='TREATMENT_SCHEDULE_LIST',
            resource_id=None,
            request=self.request
        )

        # ── Status ──────────────────────────────────────────
        status_param = params.get('status')
        if status_param:
            status_param = status_param.upper()
            valid = {s.value for s in StatusTreatmentSchedules}
            if status_param in valid:
                qs = qs.filter(status=status_param)
            else:
                return qs.none()

        # ── Datas ───────────────────────────────────────────
        from_date = params.get('from_date')
        if from_date:
            try:
                datetime.strptime(from_date, '%Y-%m-%d')
                qs = qs.filter(scheduled_datetime__date__gte=from_date)
            except ValueError:
                raise ValidationError({'from_date': 'Formato esperado: YYYY-MM-DD'})

        to_date = params.get('to_date')
        if to_date:
            try:
                datetime.strptime(to_date, '%Y-%m-%d')
                qs = qs.filter(scheduled_datetime__date__lte=to_date)
            except ValueError:
                raise ValidationError({'to_date': 'Formato esperado: YYYY-MM-DD'})

        # ── Ordenação ───────────────────────────────────────
        ordering = params.get('ordering', 'scheduled_datetime')
        if ordering not in ('scheduled_datetime', '-scheduled_datetime'):
            ordering = 'scheduled_datetime'

        return qs.order_by(ordering)