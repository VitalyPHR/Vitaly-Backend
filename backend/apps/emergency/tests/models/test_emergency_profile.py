from decimal import Decimal
from django.db import IntegrityError
from apps.emergency.models import (
    EmergencyProfile, BloodTypes,
)
from ..base import BaseEmergencyTestCase



class EmergencyProfileModelTest(BaseEmergencyTestCase):
    
    def test_emergency_profile_creation_success(self):
        """Testa se a ficha de emergência é criada com sucesso com dados válidos."""
        ep = EmergencyProfile.objects.create(
            profile=self.profile_titular,
            public_token="token_seguro_qr_123",
            blood_type=BloodTypes.OP,
            weight_kg=Decimal("82.50"),
            is_organ_donor=True,
            allergies_list="Dipirona, Penicilina",
            continuous_medications="Insulina NPH",
            chronic_conditions_list="Diabetes Tipo 1"
        )
        self.assertIsNotNone(ep.id)
        self.assertEqual(ep.blood_type, BloodTypes.OP)
        self.assertTrue(ep.is_organ_donor)
    
    
    def test_emergency_profile_one_to_one_constraint(self):
            """Testa se o banco impede a criação de duas fichas de emergência para o mesmo Perfil."""
            # Cria a primeira ficha
            EmergencyProfile.objects.create(
                profile=self.profile_titular,
                public_token="token_primeiro"
            )
            # Tentar criar outra ficha vinculada ao MESMO perfil deve estourar erro de integridade (OneToOne)
            with self.assertRaises(IntegrityError):
                EmergencyProfile.objects.create(
                    profile=self.profile_titular,
                    public_token="token_segundo"
                )
                
    
    def test_emergency_profile_token_unique_constraint(self):
            """Testa se o banco impede tokens públicos duplicados entre usuários diferentes."""
            # Cria a ficha do titular com o token X
            EmergencyProfile.objects.create(
                profile=self.profile_titular,
                public_token="token_duplicado_validador"
            )
            # Tentar usar o MESMO token no perfil do dependente deve falhar
            with self.assertRaises(IntegrityError):
                EmergencyProfile.objects.create(
                    profile=self.profile_dependente,
                    public_token="token_duplicado_validador"
                )