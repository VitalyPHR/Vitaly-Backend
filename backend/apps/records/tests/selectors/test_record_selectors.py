import datetime
from apps.records.tests.base import BaseRecordsTestCase
from apps.records.models import Allergy, AllergySeverity, CaregiverLink, StatusCaregiver
from apps.records.selectors.profile_selectors import get_user_accessible_profiles
from apps.records.selectors.allergy_selectors import get_profile_allergies

class RecordSelectorsTestCase(BaseRecordsTestCase):

    def test_get_user_accessible_profiles(self):
        """Testa se o selector retorna os perfis onde o usuário é dono e onde é cuidador ativo."""
        # Inicialmente o perfil principal pertence ao user_owner
        profiles_owner = get_user_accessible_profiles(self.user_owner)
        self.assertIn(self.profile, profiles_owner)

        # Para o user_caregiver, ainda não deve aparecer nada
        profiles_caregiver = get_user_accessible_profiles(self.user_caregiver)
        self.assertNotIn(self.profile, profiles_caregiver)

        # Ativa vínculo de cuidador
        CaregiverLink.objects.create(
            caregiver_user=self.user_caregiver,
            dependent_profile=self.profile,
            status=StatusCaregiver.ATIVO
        )

        # Agora deve retornar no selector do cuidador
        profiles_caregiver_updated = get_user_accessible_profiles(self.user_caregiver)
        self.assertIn(self.profile, profiles_caregiver_updated)

    def test_get_profile_allergies(self):
        """Testa a listagem e ordenação de alergias do perfil."""
        Allergy.objects.create(
            profile=self.profile,
            allergen_name="Pencilina",
            severity=AllergySeverity.GRAVE
        )

        allergies = get_profile_allergies(self.profile)
        self.assertEqual(allergies.count(), 1)
        self.assertEqual(allergies[0].allergen_name, "Pencilina")