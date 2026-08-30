from django.test import TestCase
from apps.users.models import User, ConsentRecord, ConsentType, UserRoles


class UserModelTestCase(TestCase):

    def test_create_user_successful(self):
        """Testa a criação de um usuário comum com os padrões do UserManager."""
        user = User.objects.create_user(email="usuario@vitaly.com", password="password123")
        
        self.assertEqual(user.email, "usuario@vitaly.com")
        self.assertTrue(user.check_password("password123"))
        self.assertEqual(user.role, UserRoles.USUARIO_PRINCIPAL)
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)

    def test_create_user_raises_value_error_without_email(self):
        """Garante que a tentativa de criar usuário sem e-mail dispara ValueError."""
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="password123")

    def test_create_superuser_successful(self):
        """Testa se o superusuário herda automaticamente as flags de staff e role ADMIN."""
        admin = User.objects.create_superuser(email="admin@vitaly.com", password="adminpassword")
        
        self.assertEqual(admin.role, UserRoles.ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)


class ConsentRecordModelTestCase(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(email="consent.model@vitaly.com", password="password123")

    def test_consent_record_creation_success(self):
        """Testa o salvamento correto de um registro de consentimento."""
        record = ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.TERMOS_DE_USO,
            terms_version="v1.0",
            ip_address="127.0.0.1"
        )

        self.assertIsNotNone(record.id)
        self.assertEqual(record.consent_type, ConsentType.TERMOS_DE_USO)
        self.assertIsNone(record.revoked_at)

    def test_consent_record_cascade_on_user_delete(self):
        """Testa se a exclusão do usuário remove em cascata seus registros de consentimento."""
        ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.TERMOS_DE_USO,
            terms_version="v1.0"
        )
        
        self.user.hard_delete()
        self.assertEqual(ConsentRecord.objects.filter(user_id=self.user.id).count(), 0)