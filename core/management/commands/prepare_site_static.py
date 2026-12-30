"""Не перезаписывать неизменную статику на постоянном томе при запуске."""

import json
import os
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.management.commands.collectstatic import Command as CollectStatic
from django.contrib.staticfiles.storage import ManifestStaticFilesStorage
from django.core.management import BaseCommand, call_command


def collect(command, verbosity):
    call_command(command, interactive=False, ignore_patterns=["*originals*"], verbosity=verbosity)


def current_files_match(root, staging):
    # Сравниваем полный манифест Django, включая ссылки из CSS и файлы пакетов.
    # Порядок обхода каталогов в разных контейнерах может не совпадать.
    manifest = ManifestStaticFilesStorage.manifest_name
    previous = json.loads((root / manifest).read_text(encoding="utf-8"))
    expected = json.loads((staging / manifest).read_text(encoding="utf-8"))
    if not expected["paths"] or previous != expected:
        return False
    # Проверяем также наличие исходных и обработанных файлов. Одно чтение
    # на каталог вместо отдельного запроса к сетевому тому для каждого файла.
    files_by_directory = defaultdict(set)
    for original, versioned in expected["paths"].items():
        for filename in (original, versioned):
            path = Path(filename)
            files_by_directory[path.parent].add(path.name)
    for directory, files in files_by_directory.items():
        with os.scandir(root / directory) as entries:
            if files.difference(entry.name for entry in entries if entry.is_file(follow_symlinks=False)):
                return False
    return True


def can_reuse_static(root):
    if not (root / ManifestStaticFilesStorage.manifest_name).is_file():
        return False
    if shutil.disk_usage(tempfile.gettempdir()).free < 1024 ** 3:
        return False
    with tempfile.TemporaryDirectory(prefix="bs-static-") as folder:
        # Проверочная сборка не пишет в /data и не тратит время на gzip.
        preview = CollectStatic()
        preview.storage = ManifestStaticFilesStorage(location=folder)
        collect(preview, 0)
        return current_files_match(root, Path(folder))


class Command(BaseCommand):
    help = "Проверить опубликованные файлы и при необходимости выполнить collectstatic."

    def handle(self, *args, **options):
        backend = settings.STORAGES["staticfiles"]["BACKEND"]
        if backend == "whitenoise.storage.CompressedManifestStaticFilesStorage":
            try:
                if can_reuse_static(Path(settings.STATIC_ROOT)):
                    self.stdout.write("Манифест и набор файлов совпадают. Используем готовую статику.")
                    return
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.stderr.write(f"Не удалось сверить файлы ({type(error).__name__}). Полная сборка.")
        collect("collectstatic", options["verbosity"])
