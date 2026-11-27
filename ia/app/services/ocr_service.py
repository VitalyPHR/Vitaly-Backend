from io import BytesIO
from pathlib import Path
import re
from subprocess import DEVNULL, PIPE, CalledProcessError, run
from tempfile import TemporaryDirectory
from time import monotonic

from PIL import Image, ImageOps, UnidentifiedImageError


MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_PAGES = 3
MAX_TEXT = 16_000


class InvalidOcrDocument(ValueError):
    pass


def _command(args, deadline, *, data=None):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    return run(args, input=data, stdout=PIPE, stderr=DEVNULL, check=True,
               timeout=remaining).stdout


def _read_image(data, deadline):
    return _command(
        ['tesseract', 'stdin', 'stdout', '-l', 'por', '--psm', '6'],
        deadline,
        data=data,
    ).decode('utf-8', errors='replace')


def _read_pdf(data, deadline):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / 'document.pdf'
        source.write_bytes(data)
        try:
            info = _command(['pdfinfo', str(source)], deadline)
            count = re.search(rb'^Pages:\s+(\d+)', info, re.MULTILINE)
            if not count or not 1 <= int(count[1]) <= MAX_PAGES:
                raise InvalidOcrDocument('Envie um PDF com até 3 páginas.')
            _command(
                ['pdftoppm', '-scale-to', '1800', '-png', str(source), str(root / 'page')],
                deadline,
            )
        except CalledProcessError:
            raise InvalidOcrDocument('Não foi possível abrir o PDF.') from None
        return '\n\n'.join(
            _read_image(page.read_bytes(), deadline) for page in sorted(root.glob('page-*.png'))
        )


def extract_text(data: bytes) -> str:
    deadline = monotonic() + 8
    if data.startswith(b'%PDF-'):
        text = _read_pdf(data, deadline)
    else:
        try:
            with Image.open(BytesIO(data), formats=['JPEG', 'PNG', 'WEBP']) as image:
                if image.width * image.height > MAX_PIXELS or getattr(image, 'is_animated', False):
                    raise InvalidOcrDocument('Imagem animada ou acima do limite de resolução.')
                image = ImageOps.exif_transpose(image)
                image.thumbnail((2200, 2200))
                buffer = BytesIO()
                image.convert('RGB').save(buffer, format='PNG')
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
            raise InvalidOcrDocument('Envie uma imagem JPG, PNG ou WEBP válida.') from None
        text = _read_image(buffer.getvalue(), deadline)
    return text.replace('\x00', '').strip()[:MAX_TEXT]
