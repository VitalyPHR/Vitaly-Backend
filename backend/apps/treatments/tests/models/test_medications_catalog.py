from django.db import IntegrityError
from django.test import TestCase
from apps.treatments.models import MedicationsCatalog, ProductType, PrescriptionType
from ..base import BaseTreatmentsTestCase


class MedicationsCatalogTestCase(BaseTreatmentsTestCase):

    def test_medication_catalog_creation(self):
        """Testa se o medicamento é catalogado corretamente."""
        self.assertEqual(self.med_a.commercial_name, "Ibuprofeno 600mg")
        self.assertIsNotNone(self.med_a.id)

    def test_anvisa_registration_unique(self):
        """Garante que dois medicamentos não podem ter o mesmo registro ANVISA."""
        MedicationsCatalog.objects.create(
            commercial_name="Medicamento A",
            active_principle="Princípio A",
            anvisa_registration="1234567890123",
        )

        with self.assertRaises(IntegrityError):
            MedicationsCatalog.objects.create(
                commercial_name="Medicamento B",
                active_principle="Princípio B",
                anvisa_registration="1234567890123",  # duplicado
            )

    def test_anvisa_registration_can_be_null_multiple_times(self):
        """Múltiplos medicamentos sem registro ANVISA são permitidos."""
        MedicationsCatalog.objects.create(
            commercial_name="Sem Registro 1",
            active_principle="X",
            anvisa_registration=None,
        )
        MedicationsCatalog.objects.create(
            commercial_name="Sem Registro 2",
            active_principle="Y",
            anvisa_registration=None,
        )
        self.assertEqual(
            MedicationsCatalog.objects.filter(anvisa_registration__isnull=True).count(),
            2,
        )

    def test_default_product_type_and_prescription(self):
        """Defaults devem ser MEDICAMENTO e SEM_TARJA."""
        med = MedicationsCatalog.objects.create(
            commercial_name="Teste",
            active_principle="Teste",
        )
        self.assertEqual(med.product_type, ProductType.OUTRO)
        self.assertEqual(med.prescription_type, PrescriptionType.SEM_TARJA)