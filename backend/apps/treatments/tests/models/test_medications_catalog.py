from ..base import BaseTreatmentsTestCase


class MedicationsCatalogTestCase(BaseTreatmentsTestCase):

    def test_medication_catalog_creation(self):
            """Testa se o medicamento é catalogado corretamente."""
            self.assertEqual(self.med_a.commercial_name, "Ibuprofeno 600mg")
            self.assertIsNotNone(self.med_a.id)