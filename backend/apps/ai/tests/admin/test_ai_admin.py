from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.ai.models import AiAssistantChat, AiOcrResult
from apps.ai.tests.base import BaseAiTestCase


class AiAdminTests(BaseAiTestCase):
    def setUp(self):
        super().setUp()
        self.admin_user = get_user_model().objects.create_superuser(
            email='ai-admin@example.com', password='synthetic-test-password'
        )
        self.chat = AiAssistantChat.objects.create(profile=self.profile, chat_history=[])
        self.ocr = AiOcrResult.objects.create(document=self.document)

    def test_superuser_can_view_but_cannot_write(self):
        self.client.force_login(self.admin_user)
        for obj in (self.chat, self.ocr):
            name = obj._meta.model_name
            with self.subTest(model=name):
                listing = self.client.get(reverse(f'admin:ai_{name}_changelist'))
                self.assertEqual(listing.status_code, 200)
                self.assertFalse(listing.context['has_add_permission'])
                detail_url = reverse(f'admin:ai_{name}_change', args=[obj.pk])
                detail = self.client.get(detail_url)
                self.assertEqual(detail.status_code, 200)
                self.assertFalse(detail.context['has_change_permission'])
                self.assertFalse(detail.context['has_delete_permission'])
                self.assertEqual(self.client.post(detail_url, {}).status_code, 403)
                self.assertEqual(self.client.get(reverse(f'admin:ai_{name}_add')).status_code, 403)
                self.assertEqual(self.client.post(reverse(f'admin:ai_{name}_delete', args=[obj.pk]), {}).status_code, 403)
                obj.refresh_from_db()
                self.assertIsNone(obj.deleted_at)

    def test_staff_with_model_permissions_is_denied(self):
        from django.contrib.auth.models import Permission

        self.user.is_staff = True
        self.user.save()
        self.user.user_permissions.add(*Permission.objects.filter(content_type__app_label='ai'))
        self.client.force_login(self.user)
        for obj in (self.chat, self.ocr):
            name = obj._meta.model_name
            self.assertEqual(self.client.get(reverse(f'admin:ai_{name}_changelist')).status_code, 403)
            self.assertEqual(self.client.get(reverse(f'admin:ai_{name}_change', args=[obj.pk])).status_code, 403)
