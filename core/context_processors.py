"""Общий контекст шаблонов.

Резервная форма бронирования (п. 5.6 ТЗ) и настройки виджета живут в
модальном окне, а оно подключается на каждой странице сайта из base.html.
Прокидывать их через get_context каждого типа страниц пришлось бы в
десяти местах — и одно из них рано или поздно забыли бы, а резервный блок
обязателен к сдаче в первой очереди.
"""

import logging

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.middleware.csrf import get_token
from django.urls import reverse

from forms.forms import FallbackBookingForm
from forms.models import FormType

logger = logging.getLogger(__name__)


def header(request):
    from wagtail.models import Page, Site
    from core.models import DiaryIndexPage, HeaderMenuItem

    site = Site.find_for_request(request)
    if site is None:
        return {}
    root = site.root_page
    stay_service_paths = {
        f"{root.url_path}territoriya/uslugi/{slug}/"
        for slug in ("banya", "bolshaya-besedka")
    }
    pages = list(Page.objects.descendant_of(root).live().filter(
        Q(depth__lte=root.depth + 2) | Q(url_path__in=stay_service_paths),
    ).exclude(slug="razvlecheniya").order_by("path"))
    overrides = {
        item.page_id: item for item in HeaderMenuItem.objects.filter(page__in=pages)
    }

    news_type_id = ContentType.objects.get_for_model(DiaryIndexPage).pk
    menus = {}
    for device in ("desktop", "mobile"):
        parents = {}
        stay_services = []
        for page in pages:
            override = overrides.get(page.pk)
            visibility = getattr(override, device, HeaderMenuItem.Visibility.INHERIT)
            top_level = page.depth == root.depth + 1
            is_news = page.content_type_id == news_type_id
            is_stay_service = page.url_path in stay_service_paths
            default_visible = (
                is_news or is_stay_service or page.show_in_menus
                or (device == "mobile" and top_level and page.slug == "akcii")
            )
            if visibility == HeaderMenuItem.Visibility.HIDE or (
                visibility == HeaderMenuItem.Visibility.INHERIT and not default_visible
            ):
                continue
            title = "Новости" if is_news else page.title
            entry = {"page": page, "title": override.label if override and override.label else title}
            if is_stay_service:
                stay_services.append(entry)
            elif top_level:
                parents[page.path] = {**entry, "children": []}
            else:
                parent = parents.get(page.path[:-Page.steplen])
                if parent is not None:
                    parent["children"].append(entry)
        stay_entry = next((entry for entry in parents.values() if entry["page"].slug == "razmeshchenie"), None)
        if stay_entry is not None:
            stay_entry["children"].extend(stay_services)
        menus[f"{device}_menu"] = list(parents.values())
    return menus


# Состав колонок подвала по макету. Группировка отличается от шапки:
# «Акции» стоят внутри «Размещения», «Интересное рядом» — внутри
# «Территории». Из дерева страниц это не выводится, поэтому список
# задан явно. Ключ — слаг страницы, значение — подпись в подвале
# (в макете некоторые пункты названы иначе, чем сами страницы).
FOOTER_COLUMNS = [
    {
        "title": "Размещение",
        "slugs": [
            ("akcii", "Акции"),
            ("__booking__", "Бронирование"),
            ("razmeshchenie", "Дома"),
            ("pravila-bronirovaniya", "Правила бронирования"),
            ("vyezdy-kompaniy", "Выезды компаний"),
        ],
        "legal_slugs": [
            ("soglasie-na-rassylku", "Рассылка"),
            ("oferta", "Оферта"),
            ("politika-konfidencialnosti", "Политика конфиденциальности"),
            ("soglasie-na-obrabotku", "Персональные данные"),
        ],
    },
    {
        "title": "Территория",
        "slugs": [
            ("chem-zanyatsya", "Чем заняться"),
            ("uslugi", "Доп услуги"),
            ("meropriyatiya", "Мероприятия"),
            ("interesnoe-ryadom", "Интересное рядом"),
        ],
    },
    {
        "title": "О нас",
        "slugs": [
            ("galereya", "Галерея"),
            ("otzyvy", "Отзывы"),
            ("kontakty", "Контакты"),
            ("voprosy", "FAQ"),
            ("partneram", "Партнерам"),
        ],
    },
]


def _links(pairs, pages, request):
    from core.templatetags.content_tags import value
    out = []
    for slug, label in pairs:
        label = value(request, f'footer-link-{slug}', label)
        if slug == "__booking__":
            out.append({"title": label, "booking": True})
            continue
        page = pages.get(slug)
        if page is not None:
            out.append({"title": label, "url": page.url})
    return out


def footer(request):
    """Колонки подвала.

    Страницы ищем одним запросом по слагам: подвал есть на каждой странице
    сайта, и десяток отдельных запросов на каждый показ — лишняя нагрузка.
    Ненайденные слаги просто пропускаются, поэтому подвал не разваливается,
    пока часть страниц ещё не заведена.
    """
    from django.db import DatabaseError
    from wagtail.models import Page, Site
    from core.models import FooterNavigation, FooterSection
    from core.templatetags.content_tags import value

    try:
        navigation = FooterNavigation.objects.filter(
            site=Site.find_for_request(request), use_custom_links=True,
        ).first()
        if navigation is not None:
            sections = {section: [] for section in FooterSection.values}
            entries = navigation.links.filter(is_visible=True).select_related("page")
            for entry in entries.order_by("sort_order", "pk"):
                if entry.opens_booking:
                    sections[entry.section].append({"title": entry.label, "booking": True})
                    continue
                linked_page = entry.page
                if linked_page and not linked_page.live:
                    continue
                url = linked_page.get_url(request=request) if linked_page else entry.external_url
                if url:
                    sections[entry.section].append({
                        "title": entry.label,
                        "url": url,
                    })
            columns = [
                {"title": value(request, f"footer-column-{index}", section.label),
                 "links": sections[section]}
                for index, section in enumerate(
                    (FooterSection.STAY, FooterSection.TERRITORY, FooterSection.ABOUT)
                )
            ]
            columns[0]["legal"] = sections[FooterSection.DOCUMENTS]
            return {"footer_columns": columns}
    except DatabaseError:
        logger.exception("Не удалось прочитать настройки ссылок подвала")

    wanted = set()
    for column in FOOTER_COLUMNS:
        wanted.update(slug for slug, _ in column["slugs"])
        wanted.update(slug for slug, _ in column.get("legal_slugs", []))

    try:
        pages = {p.slug: p for p in Page.objects.live().filter(slug__in=wanted)}
    except Exception:
        logger.exception("Не удалось собрать колонки подвала")
        pages = {}

    columns = []
    for index, column in enumerate(FOOTER_COLUMNS):
        columns.append(
            {
                "title": value(request, f'footer-column-{index}', column['title']),
                "links": _links(column["slugs"], pages, request),
                "legal": _links(column.get("legal_slugs", []), pages, request),
            }
        )
    return {"footer_columns": columns}


def booking(request):
    # Ошибочный POST получает отдельную страницу с заполненной формой.
    # У модальной формы свои ID: на странице может быть ещё одна заявка.
    from forms.success import confirmed_success
    context = {
        "fallback_booking_form": FallbackBookingForm(auto_id="booking_%s"),
        "form_success_type": confirmed_success(request),
    }

    hotel_id, metrika_id = "", ""
    telegram_url, whatsapp_url = "", ""
    try:
        from core.models import SiteSettings

        site_settings = SiteSettings.for_request(request)
        hotel_id = site_settings.kontur_hotel_id.strip()
        metrika_id = site_settings.yandex_metrika_id.strip()
        telegram_url = site_settings.telegram_url
        whatsapp_url = site_settings.whatsapp_url
    except Exception:
        # Настроек может не быть на самой ранней стадии установки сайта.
        # Это не повод отдавать гостю 500: без hotelId просто откроется
        # резервная форма заявки.
        logger.exception("Не удалось прочитать настройки бронирования")

    context["booking_config"] = {
        "hotelId": hotel_id,
        "metrikaId": metrika_id,
        "errorUrl": reverse("forms:widget_error"),
        "csrfToken": get_token(request),
        # Палитра для темы виджета — п. 5.4.1. Держим здесь, а не в JS,
        # чтобы цвета бренда были описаны в одном месте с остальным кодом.
        "colorAccent": "#9B5026",
        "colorLight": "#F7F0E6",
    }
    context["analytics_config"] = {"telegramUrl": telegram_url, "whatsappUrl": whatsapp_url}
    context["site_legal"] = _legal_pages(request)
    return context


LEGAL_PAGE_SLUGS = {
    "personal_data": "soglasie-na-obrabotku",
    "privacy": "politika-konfidencialnosti",
    "cookies": "politika-cookies",
    "marketing": "soglasie-na-rassylku",
}


def _legal_pages(request=None):
    """Resolve published legal pages from site settings and existing default URLs."""
    from django.db.models import Q
    from wagtail.models import Page, Site
    from core.models import SiteSettings

    if request is not None and hasattr(request, "_bs_legal_pages"):
        return request._bs_legal_pages
    try:
        site = Site.find_for_request(request) if request else Site.objects.filter(is_default_site=True).first()
        settings = SiteSettings.for_site(site) if site else None
        selected = {key: getattr(settings, f"{key}_page_id", None) for key in LEGAL_PAGE_SLUGS}
        published = Page.objects.live().public()
        if site is not None:
            published = published.descendant_of(site.root_page)
        pages = list(published.filter(
            Q(pk__in=[pk for pk in selected.values() if pk])
            | Q(slug__in=LEGAL_PAGE_SLUGS.values()),
        ))
        by_slug = {page.slug: page for page in pages}
        by_pk = {page.pk: page for page in pages}
        result = {
            key: by_pk.get(selected[key]) if selected[key] else by_slug.get(slug)
            for key, slug in LEGAL_PAGE_SLUGS.items()
        }
    except Exception:
        logger.exception("Не удалось найти юридические страницы")
        result = {}
    if request is not None:
        request._bs_legal_pages = result
    return result
