import datetime
import uuid
from django.db import IntegrityError
from django.utils import timezone
from ..base import BaseSharingTestCase
from apps.sharing.models import SharedLink, SharedLinkScope


class SharedLinkTestCase(BaseSharingTestCase):
    
    def test_shared_link_creation_and_defaults(self):
            """Testa se o link de compartilhamento é gerado com os valores corretos e defaults."""
            expiration_time = timezone.now() + datetime.timedelta(hours=24)
            resource_uuid = uuid.uuid4()
    
            link = SharedLink.objects.create(
                profile=self.profile,
                created_by_user=self.user,
                scope=SharedLinkScope.DOCUMENTO_UNICO,
                resource_id=resource_uuid,
                access_token="hash_token_secreto_sha256",
                expires_at=expiration_time,
                max_views=5
            )
    
            self.assertIsNotNone(link.id)
            self.assertEqual(link.view_count, 0)  # Garante o default de visualizações
            self.assertEqual(link.scope, SharedLinkScope.DOCUMENTO_UNICO)
            self.assertEqual(link.resource_id, resource_uuid)
            self.assertIsNone(link.revoked_at)
    
    def test_shared_link_token_uniqueness(self):
        """Testa se o banco bloqueia tokens de acesso idênticos (Unique Constraint)."""
        expiration_time = timezone.now() + datetime.timedelta(hours=1)
        
        # Cria o primeiro link com o token X
        SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token="token_unico_gerado",
            expires_at=expiration_time
        )

        # Tentar criar outro link usando EXATAMENTE o mesmo token deve estourar erro de integridade
        with self.assertRaises(IntegrityError):
            SharedLink.objects.create(
                profile=self.profile,
                created_by_user=self.user,
                scope=SharedLinkScope.PRONTUARIO_COMPLETO,
                access_token="token_unico_gerado",
                expires_at=expiration_time
            )