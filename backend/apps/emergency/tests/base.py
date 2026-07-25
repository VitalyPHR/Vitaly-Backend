import datetime
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.records.models import Profile, ProfileTypes, GenderBiologic

User = get_user_model()


class BaseEmergencyTestCase(TestCase):
    
    def setUp(self):
        self.user_titular = User.objects.create_user(
            email="titular@vitaly.com", password="password123"
        )
        
        self.profile_titular = Profile.objects.create(
                    owner_user=self.user_titular,
                    profile_type=ProfileTypes.TITULAR,
                    full_name="Alexandre Magno",
                    gender_biologic=GenderBiologic.MASCULINO,
                    date_of_birth=datetime.date(1990, 1, 1)
        )
        
        self.profile_dependente = Profile.objects.create(
                    owner_user=self.user_titular,
                    profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
                    full_name="Alexandre Filho",
                    gender_biologic=GenderBiologic.MASCULINO,
                    date_of_birth=datetime.date(2020, 5, 15)
                )