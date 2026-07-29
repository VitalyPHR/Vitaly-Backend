import datetime
import shutil
import tempfile
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from apps.records.models import Profile, ProfileTypes, GenderBiologic


User = get_user_model()

# 1. Cria um diretório temporário no Sistema Operacional apenas para os testes
TEMP_MEDIA_ROOT = tempfile.mkdtemp()

@override_settings(
    MEDIA_ROOT=TEMP_MEDIA_ROOT,
    DEFAULT_FILE_STORAGE='django.core.files.storage.FileSystemStorage'  # Redireciona do MinIO para disco temporário
)
class BaseRecordsTestCase(TestCase):

    def setUp(self):
        self.user_owner = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )

        self.user_linked = User.objects.create_user(
            email="linked@teste.com",
            password="password123"
        )

        self.user_caregiver = User.objects.create_user(
            email="caregiver@teste.com",
            password="password123"
        )

        self.profile = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(1990, 1, 1),
        )