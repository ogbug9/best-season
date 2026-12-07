"""Install initial editorial content on the empty site scaffold."""

from django.core.management import call_command
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.models import Page, Revision, Site

from core.about_quiz import initialize_about_quiz
from core.detail_content import initialize_details
from core.events_content import initialize_events_editorial
from core.game_content import initialize_games
from core.guest_content import initialize_guest_editorial
from core.guide_content import initialize_guide_sections
from core.nearby_content import initialize_nearby_editorial
from core.supplement_content import initialize_supplements
from core.image_signals import defer_bulk_image_preparation
from core.footer_defaults import initialize_footer_links
from core.models import ContentPage, FaqItem, FooterNavigation, FooterNavigationLink, InterfaceText, NearbyPage, PageGame, TerritoryPage
from core.territory_content import initialize_territory_editorial
from core.territory_cards import initialize_territory_cards
from core.things_content import initialize_things_content
from houses.models import HousePage
from services.detail_links import initialize_service_links
from services.models import Service
from wagtail.images import get_image_model


class Command(BaseCommand):
    help = "Заполнить новый сайт стартовым содержимым."

    @transaction.atomic
    def handle(self, *args, **options):
        site = Site.objects.select_for_update().filter(is_default_site=True).first()
        if site is None:
            raise CommandError("Сайт Wagtail по умолчанию не найден.")

        root = site.root_page
        if root.get_children().exists() or root.revisions.exists():
            self.stdout.write("Сайт уже заполнен. Редакторские данные сохранены.")
            return

        commands = (
            ("seed_pages", "--create-only"),
            ("seed_content", "--initial-only"),
            ("apply_desktop_reference", "--if-not-applied"),
            ("import_archive_photos", "--if-not-applied"),
            ("initialize_site_content",),
            ("apply_house_mosaic_20261102", "--apply"),
            ("apply_clean_house_photos",),
            ("apply_about_photos_20261103", "--apply"),
            ("apply_diary_covers",),
        )
        with defer_bulk_image_preparation():
            for command in commands:
                call_command(*command, stdout=self.stdout, stderr=self.stderr)
        initialize_footer_links(
            site, FooterNavigation, FooterNavigationLink, InterfaceText, site._state.db,
        )
        initialize_territory_editorial(TerritoryPage, FaqItem, Revision, ContentType, site._state.db)
        initialize_things_content(ContentPage, Page, HousePage, Service, Revision, ContentType, site._state.db)
        initialize_about_quiz(ContentPage, Revision, ContentType, site._state.db)
        initialize_events_editorial(ContentPage, Revision, ContentType, site._state.db)
        initialize_nearby_editorial(NearbyPage, Revision, ContentType, site._state.db)
        initialize_details(ContentPage, FaqItem, get_image_model(), Revision, ContentType, site._state.db)
        initialize_guest_editorial(apps, site._state.db)
        initialize_games(PageGame, Page, site._state.db)
        initialize_supplements(apps, site._state.db)
        initialize_territory_cards(apps, site._state.db)
        initialize_service_links(apps, site._state.db)
        initialize_guide_sections(apps, site._state.db)
