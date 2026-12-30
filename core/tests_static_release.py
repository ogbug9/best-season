from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase


class StaticReleaseTests(SimpleTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.source = directory / "src"
        self.root = directory / "public"
        self.source.mkdir()
        self.asset = self.source / "icon.svg"
        self.asset.write_text("<svg>v1</svg>")
        (self.source / "site.css").write_text("a{background:url(icon.svg)}")
        originals = self.source / "originals"
        originals.mkdir()
        (originals / "private.jpg").write_bytes(b"not-public")
        self.media = directory / "media"
        self.media.mkdir()
        (self.media / "editor.jpg").write_bytes(b"editor")
        self.manifest = self.root / "staticfiles.json"
        self.enterContext(self.settings(
            STATIC_ROOT=self.root, STATICFILES_DIRS=[self.source], MEDIA_ROOT=self.media,
            STATICFILES_FINDERS=["django.contrib.staticfiles.finders.FileSystemFinder"],
            STORAGES={**settings.STORAGES, "staticfiles": {
                "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
            }},
        ))

    def prepare(self):
        output = StringIO()
        call_command("prepare_site_static", stdout=output, stderr=output, verbosity=0)
        self.assertFalse((self.root / "originals").exists())
        self.assertEqual((self.media / "editor.jpg").read_bytes(), b"editor")
        return output.getvalue()

    def test_unchanged_assets_are_reused_and_missing_or_changed_files_are_rebuilt(self):
        self.prepare()
        before = self.manifest.read_bytes()
        with patch("core.management.commands.prepare_site_static.shutil.disk_usage") as usage:
            usage.return_value.free = 2 ** 31
            self.assertIn("Используем готовую статику", self.prepare())
            versioned = next(self.root.glob("icon.*.svg"))
            versioned.unlink()
            self.assertNotIn("Используем готовую статику", self.prepare())
            self.assertTrue(versioned.exists())
            self.asset.write_text("<svg>v2</svg>")
            # Моделируем новые исходники без зависимости от точности времени ФС.
            (self.root / "icon.svg").unlink()
            self.assertNotIn("Используем готовую статику", self.prepare())
        self.assertNotEqual(before, self.manifest.read_bytes())
        self.assertEqual((self.root / "icon.svg").read_text(), "<svg>v2</svg>")

    def test_unavailable_temporary_directory_falls_back_to_normal_collection(self):
        self.prepare()
        (self.root / "site.css").unlink()
        with patch("core.management.commands.prepare_site_static.shutil.disk_usage", side_effect=OSError):
            self.assertIn("Полная сборка", self.prepare())
        self.assertTrue((self.root / "site.css").exists())
