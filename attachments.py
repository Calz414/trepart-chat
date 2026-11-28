"""Bounded text extraction for chat attachments; originals are never executed."""
import base64
import binascii
import io
import subprocess
import tempfile
import zipfile
import zlib
import image_attachments
from pathlib import Path
from xml.etree import ElementTree

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TEXT = 60000
MAX_FILES = 10
TEXT_EXTENSIONS = {'.txt', '.md', '.csv', '.tsv', '.json', '.xml', '.yaml', '.yml', '.log', '.py', '.js', '.ts', '.java', '.kt', '.html', '.css', '.sql', '.sh'}


def extract(items):
    if not isinstance(items, list) or len(items) > MAX_FILES:
        raise ValueError('Välj högst tio filer.')
    result = []
    total = 0
    for item in items:
        if not isinstance(item, dict):
            raise ValueError('Ogiltig bilaga.')
        name = item.get('name', '')
        encoded = item.get('data', '')
        if not isinstance(name, str) or not name or len(name) > 255 or not isinstance(encoded, str):
            raise ValueError('Ogiltigt filnamn eller filinnehåll.')
        name = name.replace('\\', '/').split('/')[-1]
        if not name or name in ('.', '..'):
            raise ValueError('Ogiltigt filnamn eller filinnehåll.')
        if len(encoded) > (MAX_FILE_BYTES + 2) // 3 * 4:
            raise ValueError('Varje fil får vara högst 5 MB.')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError('Ogiltigt filinnehåll.')
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError('Varje fil får vara högst 5 MB.')
        suffix = Path(name).suffix.lower()
        if suffix in image_attachments.FORMATS:
            result.append(image_attachments.inspect(name, raw))
            continue
        if suffix in TEXT_EXTENSIONS:
            try:
                text = raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                raise ValueError(f'{name}: spara textfilen som UTF-8.')
            if '\x00' in text:
                raise ValueError(f'{name}: filen är inte en textfil.')
        elif suffix == '.pdf':
            with tempfile.TemporaryDirectory(prefix='trepart-pdf-') as directory:
                source = Path(directory) / 'input.pdf'
                output = Path(directory) / 'text.txt'
                source.write_bytes(raw)
                try:
                    subprocess.run(['pdftotext', '-enc', 'UTF-8', str(source), str(output)], check=True, capture_output=True, timeout=15)
                    if output.stat().st_size > MAX_TEXT * 4:
                        raise ValueError(f'{name}: dokumentet innehåller för mycket text.')
                    text = output.read_text(encoding='utf-8')
                except (OSError, subprocess.SubprocessError):
                    raise ValueError(f'{name}: PDF:en kunde inte läsas. Kontrollera att den inte är lösenordsskyddad.')
        elif suffix == '.docx':
            try:
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    info = archive.getinfo('word/document.xml')
                    if info.file_size > 2 * 1024 * 1024:
                        raise ValueError(f'{name}: dokumentet är för stort.')
                    document = ElementTree.fromstring(archive.read(info))
                    ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                    text = '\n'.join(''.join(p.itertext()) for p in document.iter(ns + 'p'))
            except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, RuntimeError, zlib.error, NotImplementedError, EOFError, OSError):
                raise ValueError(f'{name}: Word-filen kunde inte läsas.')
        else:
            raise ValueError(f'{name}: välj text, PDF, Word (.docx) eller en bild (PNG, JPG, WebP).')
        text = text.strip()
        if not text:
            raise ValueError(f'{name}: ingen läsbar text. Skannade dokument behöver textigenkänning (OCR).')
        total += len(text)
        if total > MAX_TEXT:
            raise ValueError('Bilagorna får tillsammans innehålla högst 60 000 tecken. Dela upp dokumenten.')
        result.append({'name': name, 'size': len(raw), 'text': text})
    return result
