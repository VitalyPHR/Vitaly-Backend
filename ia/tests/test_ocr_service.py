from io import BytesIO
from pathlib import Path
from shutil import which

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.services.ocr_service import InvalidOcrDocument, extract_text

FONT_PATH = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')


def test_invalid_file_fails_without_running_ocr():
    with pytest.raises(InvalidOcrDocument):
        extract_text(b'not-a-document')


@pytest.mark.skipif(
    not which('tesseract') or not which('pdftoppm') or not FONT_PATH.is_file(),
    reason='OCR fixture dependencies unavailable',
)
@pytest.mark.parametrize('file_format', ['PNG', 'PDF'])
def test_real_ocr_recognizes_printed_synthetic_prescription(file_format):
    image = Image.new('RGB', (1450, 650), 'white')
    font = ImageFont.truetype(str(FONT_PATH), 52)
    ImageDraw.Draw(image).multiline_text(
        (70, 90),
        'RECEITA FICTICIA\nMedicamento: Exemplo A\nPosologia: Teste\nData: 24/11/2026',
        fill='black',
        font=font,
        spacing=24,
    )
    content = BytesIO()
    image.save(content, format=file_format)
    text = extract_text(content.getvalue())
    assert 'Exemplo A' in text
    assert '24/11/2026' in text
