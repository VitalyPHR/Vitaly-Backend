from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import IntegrityError, transaction
from apps.records.serializers import MedicalDocumentUploadSerializer, MedicalDocumentListSerializer
from common.utils.files import process_and_compress_file
from rest_framework import generics, permissions
from apps.records.models import MedicalDocument
from apps.records.permissions import HasProfileAccess
from apps.users.models import Profile
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.sharing.models import AuditAction
from common.services import log_audit_action

class MedicalDocumentUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser] # Necessário para upload de arquivos

    def post(self, request, *args, **kwargs):
        serializer = MedicalDocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        raw_file = request.FILES.get('file')
        if not raw_file:
            return Response({"error": "Nenhum arquivo enviado."}, status=status.HTTP_400_BAD_REQUEST)
        
        profile = serializer.validated_data.get('profile')
        if not HasProfileAccess().has_object_permission(request, self, profile):
            return Response({"error": "Você não tem permissão para enviar documentos para este perfil."}, status=status.HTTP_403_FORBIDDEN)

        # RNF 06: Processa a compressão e gera o Hash SHA-256
        try:
            compressed_file, content_hash = process_and_compress_file(raw_file)
            
        except Exception as e:
            return Response(
                {"error": f"Erro ao processar arquivo: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Salva o objeto no banco e envia o arquivo comprimido ao MinIO automaticamente
            with transaction.atomic():    
                document = serializer.save(
                    uploaded_by_user=request.user,
                    file=compressed_file,
                    content_hash=content_hash
                )

            log_audit_action(
                acting_user=request.user,
                profile=profile,
                action=AuditAction.CRIACAO,
                resource_type='MEDICAL_DOCUMENT',
                resource_id=document.id,
                request=request
            )
            return Response(MedicalDocumentUploadSerializer(document).data, status=status.HTTP_201_CREATED)

        except IntegrityError:
            # Captura caso o hash SHA-256 já exista (documento duplicado no sistema)
            return Response(
                {"error": "Este documento já foi enviado anteriormente para o sistema (arquivo duplicado)."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

class DocumentListView(generics.ListAPIView):
    serializer_class = MedicalDocumentListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            # Verifica se o perfil existe
            profile = get_object_or_404(Profile, id=profile_id)
            # Verifica permissão explicitamente
            if not HasProfileAccess().has_object_permission(self.request, self, profile):
                raise PermissionDenied("Você não tem permissão para acessar este perfil.")

            log_audit_action(
                acting_user=self.request.user,
                profile=profile,
                action=AuditAction.VISUALIZACAO,
                resource_type='MEDICAL_DOCUMENT',
                resource_id=None,  # Não é um recurso específico, é uma listagem
                request=self.request
            )
            return MedicalDocument.objects.filter(profile=profile)

        log_audit_action(
            acting_user=self.request.user,
            profile=None,
            action=AuditAction.VISUALIZACAO,
            resource_type='MEDICAL_DOCUMENT',
            resource_id=None,  # Não é um recurso específico, é uma listagem
            request=self.request
        )
        return MedicalDocument.objects.filter(profile__owner_user=self.request.user)


class DocumentDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = MedicalDocumentListSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = MedicalDocument.objects.all()
    lookup_field = 'id'

    def get(self, request, *args, **kwargs):
        document = self.get_object()
        log_audit_action(
            acting_user=request.user,
            profile=document.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='MEDICAL_DOCUMENT',
            resource_id=document.id,
            request=request
        )
        return super().get(request, *args, **kwargs)