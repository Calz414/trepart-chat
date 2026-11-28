"""Validate and persist image attachments without placing pixels in chat JSON."""
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

MAX_IMAGES = 12
MAX_PIXELS = 32_000_000
FORMATS = {'.png': ('PNG', 'image/png'), '.jpg': ('JPEG', 'image/jpeg'), '.jpeg': ('JPEG', 'image/jpeg'), '.webp': ('WEBP', 'image/webp')}


def _magick_commands():
    magick = shutil.which('magick')
    if magick:
        return [magick, 'identify'], [magick]
    identify = shutil.which('identify')
    convert = shutil.which('convert')
    if identify and convert:
        return [identify], [convert]
    raise ValueError('Bildanalys behöver ImageMagick (magick eller identify/convert) på servern.')


def inspect(name, raw):
    suffix = Path(name).suffix.lower()
    expected, mime = FORMATS[suffix]
    magic = (raw.startswith(b'\x89PNG\r\n\x1a\n') if expected == 'PNG' else
             raw.startswith(b'\xff\xd8\xff') if expected == 'JPEG' else
             raw.startswith(b'RIFF') and raw[8:12] == b'WEBP')
    if not magic:
        raise ValueError(f'{name}: ogiltig bildfil.')
    identify_cmd, convert_cmd = _magick_commands()
    with tempfile.TemporaryDirectory(prefix='trepart-image-check-') as directory:
        source = Path(directory) / ('image' + suffix)
        source.write_bytes(raw)
        limits = ['-limit', 'memory', '128MiB', '-limit', 'map', '256MiB', '-limit', 'disk', '256MiB', '-limit', 'thread', '1']
        try:
            result = subprocess.run([*identify_cmd, *limits, '-ping', '-format', '%m %w %h\n', str(source)], capture_output=True, text=True, timeout=15, check=True)
            frames = result.stdout.strip().splitlines()
            if len(frames) != 1:
                raise ValueError(f'{name}: välj en stillbild, inte en animation.')
            actual, width, height = frames[0].split()
            width, height = int(width), int(height)
            if actual != expected:
                raise ValueError(f'{name}: ogiltig bildfil.')
            if width <= 0 or height <= 0 or width * height > MAX_PIXELS:
                raise ValueError(f'{name}: högst 32 megapixlar per bild.')
            subprocess.run([*convert_cmd, *limits, str(source), 'null:'], capture_output=True, timeout=20, check=True)
        except (OSError, subprocess.SubprocessError, IndexError):
            raise ValueError(f'{name}: bilden kunde inte läsas.')
        except ValueError as exc:
            if str(exc).startswith(f'{name}:'):
                raise
            raise ValueError(f'{name}: bilden kunde inte läsas.')
    return {'name': name, 'size': len(raw), 'text': '', 'kind': 'image', 'mime': mime,
            'width': width, 'height': height, '_image_bytes': raw,
            'storage_id': hashlib.sha256(raw).hexdigest() + ('.jpg' if expected == 'JPEG' else suffix)}


def save(files, directory):
    """Only called after all attachments and session limits have been validated."""
    for item in files:
        if item.get('kind') != 'image':
            continue
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / item['storage_id']
        if not target.exists():
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
                staging = Path(output.name)
                output.write(item['_image_bytes'])
            try:
                staging.replace(target)
            finally:
                staging.unlink(missing_ok=True)
        item.pop('_image_bytes', None)


def paths(messages, directory):
    images = [a for m in messages for a in m.get('attachments', []) if a.get('kind') == 'image']
    result = []
    for item in images:
        key = item.get('storage_id', '')
        if not re.fullmatch(r'[a-f0-9]{64}\.(png|jpg|webp)', key):
            raise ValueError('Ogiltig lagrad bildreferens.')
        path = directory / key
        if not path.is_file():
            raise ValueError(f'Bilden {item["name"]} saknas på servern. Bifoga den på nytt.')
        result.append(str(path.resolve()))
    return result


def cleanup_unused(sessions, directory):
    if not directory.is_dir():
        return
    referenced = {
        a.get('storage_id')
        for s in sessions.values() if isinstance(s, dict)
        for m in s.get('messages', []) if isinstance(m, dict)
        for a in m.get('attachments', []) if isinstance(a, dict) and a.get('kind') == 'image'
    }
    for entry in directory.iterdir():
        if entry.is_file() and re.fullmatch(r'[a-f0-9]{64}\.(png|jpg|webp)', entry.name) and entry.name not in referenced:
            entry.unlink(missing_ok=True)
