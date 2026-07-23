import hashlib
from io import BytesIO
from PIL import Image, ImageOps
from django.core.files.base import ContentFile

def process_and_compress_file(uploaded_file, max_dimension=1920, quality=75):
    """
    RNF 06: Aplica compressão em imagens e calcula o hash SHA-256.
    Retorna: (file_pronto_para_salvar, binary_hash)
    """
    
    # 1. Lê o arquivo bruto e gera o Hash SHA-256
    file_bytes = uploaded_file.read()
    uploaded_file.seek(0)  # Reseta o ponteiro de leitura
    
    sha256_hash = hashlib.sha256(file_bytes).digest() # Retorna os bytes diretamente para o BinaryField

    filename = uploaded_file.name.lower()
    
    # 2. Se for imagem (JPG, PNG, WEBP), aplica a compressão pesada
    if filename.endswith(('.png', '.jpg', '.jpeg', '.webp')):
        try:
            img = Image.open(uploaded_file)
            img = ImageOps.exif_transpose(img) # Corrige rotação automática de foto de celular

            # Converte transparência (PNG) para RGB antes de salvar em JPEG
            if img.mode in ('RGBA', 'P'):
                img = img.convert('RGB')

            # Redimensiona se a largura ou altura passar de max_dimension
            if img.width > max_dimension or img.height > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            # Salva a imagem comprimida em memória (BytesIO)
            output = BytesIO()
            img.save(output, format='JPEG', quality=quality, optimize=True)
            output.seek(0)

            # Gera um novo nome com extensão .jpg
            new_filename = f"{filename.rsplit('.', 1)[0]}_compressed.jpg"
            compressed_content = ContentFile(output.read(), name=new_filename)
            
            return compressed_content, sha256_hash
        except Exception:
            # Caso o arquivo não seja uma imagem válida, prossegue com o original
            pass

    # 3. Se for PDF ou outro tipo de documento, mantém o arquivo original
    uploaded_file.seek(0)
    return uploaded_file, sha256_hash