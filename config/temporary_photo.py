from pathlib import PurePosixPath

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.http import HttpResponseRedirect
from django.templatetags.static import static


# Один кадр импортирован из макета и из архива галереи.
_HIDDEN_STEMS = ("ref-19", "bc63e896035d")
_REPLACEMENT = "img/territory/hero-field-600.webp"


def _is_hidden_photo(name):
    filename = PurePosixPath(name).name
    return any(filename.startswith((stem + ".", stem + "_")) for stem in _HIDDEN_STEMS)


class PublicMediaStorage(FileSystemStorage):
    def url(self, name):
        if _is_hidden_photo(name):
            return static(_REPLACEMENT)
        return super().url(name)


def hide_old_photo_urls(application):
    def wrapped(environ, start_response):
        path = environ.get("PATH_INFO", "")
        prefixes = (
            settings.MEDIA_URL + "original_images/",
            settings.MEDIA_URL + "images/",
            settings.STATIC_URL + "img/design-reference/",
            settings.STATIC_URL + "img/content-gallery/gallery/",
        )
        if path.startswith(prefixes) and _is_hidden_photo(path):
            response = HttpResponseRedirect(static(_REPLACEMENT), headers={"Cache-Control": "no-store"})
            start_response("302 Found", list(response.items()))
            return []
        return application(environ, start_response)

    return wrapped
