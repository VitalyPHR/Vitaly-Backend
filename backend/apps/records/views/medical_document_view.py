from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import IntegrityError
from ..models.medical_document import MedicalDocument
from ..serializers.medical_document_serializer import MedicalDocumentUploadSerializer
from common.utils.files import process_and_compress_file

class MedicalDocumentUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser] # Necessário para upload de arquivos

    def post(self, request, *args, **kwargs):
        serializer = MedicalDocumentUploadSerializer(data=request.data)
        
        if not serializer.is_complete_or_valid(): # Valida os campos da request
            serializer.is_valid(raise_exception=True)

        raw_file = request.FILES.get('file')
        if not raw_file:
            return Response({"error": "Nenhum arquivo enviado."}, status=status.HTTP_400_BAD_REQUEST)

        # RNF 06: Processa a compressão e gera o Hash SHA-256
        compressed_file, content_hash = process_and_compress_file(raw_file)

        try:
            # Salva o objeto no banco e envia o arquivo comprimido ao MinIO automaticamente
            document = serializer.save(
                uploaded_by_user=request.user,
                file=compressed_file,
                content_hash=content_hash
            )
            return Response(MedicalDocumentUploadSerializer(document).data, status=status.HTTP_201_CREATED)

        except IntegrityError:
            # Captura caso o hash SHA-256 já exista (documento duplicado no sistema)
            return Response(
                {"error": "Este documento já foi enviado anteriormente para o sistema (arquivo duplicado)."}, 
                status=status.HTTP_400_BAD_REQUEST
            )