from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import MedicalDocument
import tempfile
import shutil

User = get_user_model()

# Diretório temporário para os arquivos durante os testes
TEMP_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(
    MEDIA_ROOT=TEMP_MEDIA_ROOT,
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class MedicalDocumentTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        self.client.force_authenticate(user=self.user)

        self.upload_url = reverse('document-upload')
        self.list_url = reverse('document-list')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    # ============================================================
    # UPLOAD
    # ============================================================
    def test_upload_document_success(self):
        """Testa upload de documento com sucesso."""
        file = SimpleUploadedFile("test.pdf", b"conteudo do arquivo", content_type="application/pdf")
        data = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Hemograma',
            'file': file,
            'document_date': '2024-01-01',
            'issuing_doctor_name': 'Dr. Teste',
        }
        response = self.client.post(self.upload_url, data, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(MedicalDocument.objects.count(), 1)
        doc = MedicalDocument.objects.first()
        self.assertEqual(doc.title, 'Hemograma')
        self.assertEqual(doc.uploaded_by_user, self.user)
        self.assertIsNotNone(doc.content_hash)

    def test_upload_documents_with_same_content(self):
        file1 = SimpleUploadedFile("test.pdf", b"conteudo identico", content_type="application/pdf")
        data1 = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Exame A',
            'file': file1,
        }
        response1 = self.client.post(self.upload_url, data1, format='multipart')
        self.assertEqual(response1.status_code, status.HTTP_201_CREATED)

        # Envia o mesmo arquivo (mesmo conteúdo)
        file2 = SimpleUploadedFile("test2.pdf", b"conteudo identico", content_type="application/pdf")
        data2 = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Exame B',
            'file': file2,
        }
        response2 = self.client.post(self.upload_url, data2, format='multipart')
        self.assertEqual(response2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(MedicalDocument.objects.count(), 2)
        self.assertNotEqual(response1.data['id'], response2.data['id'])

    def test_upload_document_without_file(self):
        """Testa upload sem arquivo."""
        data = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Sem arquivo',
        }
        response = self.client.post(self.upload_url, data, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_document_unauthorized_profile(self):
        """Testa que outro usuário não pode enviar para um perfil que não é dele."""
        other_user = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other_user)
        file = SimpleUploadedFile("test.pdf", b"conteudo", content_type="application/pdf")
        data = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Exame',
            'file': file,
        }
        response = self.client.post(self.upload_url, data, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_upload_document_unauthenticated(self):
        """Testa upload sem autenticação."""
        self.client.force_authenticate(user=None)
        file = SimpleUploadedFile("test.pdf", b"conteudo", content_type="application/pdf")
        data = {
            'profile': str(self.profile.id),
            'document_type': 'EXAME_LABORATORIAL',
            'title': 'Exame',
            'file': file,
        }
        response = self.client.post(self.upload_url, data, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ============================================================
    # LISTAGEM
    # ============================================================
    def test_list_documents_success(self):
        """Testa listagem de documentos por perfil."""
        MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user,
            document_type='EXAME_LABORATORIAL',
            title='Exame 1',
            content_hash=b'hash1',
        )
        MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user,
            document_type='RECEITA_MEDICA',
            title='Receita 1',
            content_hash=b'hash2',
        )

        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_documents_excludes_deleted(self):
        """Testa que documentos deletados não aparecem."""
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user,
            document_type='EXAME_LABORATORIAL',
            title='Exame Deletado',
            content_hash=b'hash_deletado',
        )
        doc.delete()  # soft delete

        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

    def test_list_documents_unauthorized(self):
        """Testa que outro usuário não acessa documentos de outro perfil."""
        other_user = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other_user)
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # DETALHE
    # ============================================================
    def test_detail_document_success(self):
        """Testa detalhe de um documento."""
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user,
            document_type='EXAME_LABORATORIAL',
            title='Exame Detalhe',
            content_hash=b'hash_detail',
        )
        url = reverse('document-detail', kwargs={'id': str(doc.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Exame Detalhe')

    def test_detail_document_not_found(self):
        """Testa detalhe de documento inexistente."""
        url = reverse('document-detail', kwargs={'id': '00000000-0000-0000-0000-000000000000'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # ============================================================
    # EXCLUSÃO (SOFT DELETE)
    # ============================================================
    def test_delete_document_soft_delete(self):
        """Testa que o delete faz soft delete (não remove do banco)."""
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user,
            document_type='EXAME_LABORATORIAL',
            title='Exame Delete',
            content_hash=b'hash_delete',
        )
        url = reverse('document-detail', kwargs={'id': str(doc.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Não aparece no manager padrão
        self.assertFalse(MedicalDocument.objects.filter(id=doc.id).exists())
        # Mas aparece no all_objects
        self.assertTrue(MedicalDocument.all_objects.filter(id=doc.id).exists())
        # deleted_at foi preenchido
        doc.refresh_from_db()
        self.assertIsNotNone(doc.deleted_at)
