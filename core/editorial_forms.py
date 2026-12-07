from django.core.exceptions import ValidationError
from wagtail.admin.forms import WagtailAdminPageForm


class ContentPageEditorForm(WagtailAdminPageForm):
    """Show only the editorial sections used by this page's template."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from core.guest_content import GUEST_TYPES
        from core.temp_pages import MORE, PETS, SERVICES
        from core.templatetags.legal_docs import LEGAL_PDFS

        slug = self.instance.slug
        available = {
            "legal_body": LEGAL_PDFS, "legal_pdf": LEGAL_PDFS,
            "about_content": {"o-nas"}, "about_quiz": {"o-nas"}, "about_show_hero_video": {"o-nas"},
            "things_content": {"chem-zanyatsya"}, "events_editorial": {"meropriyatiya"},
            "detail_editorial": {*MORE, *SERVICES}, "pet_profile": PETS,
            "guest_editorial": GUEST_TYPES,
        }
        for field, slugs in available.items():
            if slug not in slugs:
                self.fields.pop(field, None)

    def clean_slug(self):
        from core.dop_pages import TEMPLATES
        from core.templatetags.legal_docs import LEGAL_PDFS

        slug = self.cleaned_data["slug"]
        original = self.initial.get("slug")
        if self.instance.pk and original in {*TEMPLATES, *LEGAL_PDFS, "o-nas"} and slug != original:
            raise ValidationError("Этот адрес связан с шаблоном и уже используется в ссылках сайта.")
        return slug
