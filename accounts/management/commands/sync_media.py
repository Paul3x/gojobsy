from pathlib import Path

from django.core.files import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

DEFAULTS_DIR = Path(__file__).resolve().parents[2] / 'media_defaults'


class Command(BaseCommand):
    help = ('Copy the default avatars, and optionally a folder of existing uploads, into media storage '
            '(the media folder, or S3 when AWS_STORAGE_BUCKET_NAME is set). Existing files are left alone.')

    def add_arguments(self, parser):
        parser.add_argument('folders', nargs='*', help='extra folders to copy, e.g. an old images/ folder')

    def handle(self, *args, folders, **options):
        copied = skipped = 0
        for folder in [DEFAULTS_DIR, *map(Path, folders)]:
            for path in sorted(p for p in folder.rglob('*') if p.is_file()):
                name = path.relative_to(folder).as_posix()
                if default_storage.exists(name):
                    skipped += 1
                    continue
                with path.open('rb') as file:
                    default_storage.save(name, File(file))
                copied += 1
                self.stdout.write(f'Copied {name}')
        self.stdout.write(self.style.SUCCESS(f'{copied} copied, {skipped} already present'))
