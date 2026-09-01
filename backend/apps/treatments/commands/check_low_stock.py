from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.treatments.models import Treatment, StatusTreatments
from apps.users.models import Profile
from apps.sharing.models import CaregiverLink, StatusCaregiver
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Verifica tratamentos com estoque baixo e emite alertas (log/email/notificação)'

    def handle(self, *args, **options):
        # Busca tratamentos ativos com estoque controlado
        treatments = Treatment.objects.filter(
            status=StatusTreatments.ATIVO,
            inventory_remaining_units__isnull=False,
            inventory_alert_threshold__isnull=False
        ).select_related('profile', 'medication')

        low_stock_list = []
        for treatment in treatments:
            if treatment.inventory_remaining_units <= treatment.inventory_alert_threshold:
                low_stock_list.append(treatment)

        if low_stock_list:
            self.stdout.write(self.style.WARNING(
                f"⚠️ {len(low_stock_list)} tratamento(s) com estoque baixo identificados:"
            ))
            for treatment in low_stock_list:
                msg = (
                    f"Tratamento: {treatment.medication or treatment.custom_medication_name} | "
                    f"Perfil: {treatment.profile.full_name} | "
                    f"Restam: {treatment.inventory_remaining_units} unidades"
                )
                self.stdout.write(f"  - {msg}")
                logger.warning(f"Estoque baixo: {msg}")

                # FUTURO: Aqui você pode disparar notificação push/email
                # send_low_stock_alert.delay(treatment.id)
        else:
            self.stdout.write(self.style.SUCCESS("✅ Nenhum tratamento com estoque baixo encontrado."))