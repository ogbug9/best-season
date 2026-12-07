from core.editorial_seed import initialize_page_stream


GUEST_TYPES = {
    "vyezdy-kompaniy": "group",
    "partneram": "partner",
    "pravila-bronirovaniya": "rules",
    "rassylka": "newsletter",
}


def pairs(rows):
    return [{"title": title, "text": text} for title, text in rows]


def unpack_pairs(rows):
    return [(item["title"], item["text"]) for item in rows]


def topic_choices(kind, editorial):
    if not editorial or editorial[0].block_type != kind:
        return None
    rows = editorial[0].value["occasions" if kind == "group" else "directions"]
    labels = [row["title"] for row in rows]
    if kind == "group":
        labels.append("Другое")
    return list(dict.fromkeys(labels))


def published_topic_choices(kind, request):
    from wagtail.models import Site

    from core.models import ContentPage

    slug = next((slug for slug, candidate in GUEST_TYPES.items() if candidate == kind), None)
    site = Site.find_for_request(request)
    pages = ContentPage.objects.live().public().filter(slug=slug)
    if site:
        pages = pages.descendant_of(site.root_page)
    page = pages.first()
    return topic_choices(kind, page.guest_editorial) if page else None


def group_defaults(territory, faq):
    from core.dop_content import GROUP_CHECKLIST, GROUP_TIMELINE
    from core.dop_pages import GROUP_FACTS, GROUP_OCCASIONS

    return {
        "facts": pairs(GROUP_FACTS), "timeline": pairs(GROUP_TIMELINE), "checklist": GROUP_CHECKLIST,
        "occasions": [
            {"title": title, "text": text, "territory": territory.get(source[1])}
            for title, text, source in GROUP_OCCASIONS
        ],
        "faq": faq,
    }


def partner_defaults(activities_page):
    from core.dop_pages import PARTNER_DIRECTIONS, PARTNER_FAQ, PARTNER_IMAGES

    return {
        "directions": [
            {
                "title": title, "paragraphs": [part.replace("|", "\n") for part in text.split("\n\n")],
                "offer": offer, "expect": expect.replace("|", "\n"), "cta": cta,
                "original_image": PARTNER_IMAGES[title][0], "image_alt": PARTNER_IMAGES[title][1],
            }
            for title, text, offer, expect, cta in PARTNER_DIRECTIONS
        ],
        "faq": [{**item, "key": item["pk"]} for item in PARTNER_FAQ],
        "activities_page": activities_page,
        "media_kit_message": "Здравствуйте! Пришлите, пожалуйста, медиакит.",
    }


def rules_defaults(faq, documents):
    from core.dop_pages import BOOKING_STEPS

    return {"steps": pairs(BOOKING_STEPS), "faq": faq, "documents": documents}


def newsletter_defaults(diary):
    from core.dop_content import CHANNEL_HIGHLIGHTS, CHANNEL_RUBRICS

    return {
        "diary": diary, "posts_limit": 3,
        "highlights": [
            {"date": date, "title": title, "text": text, "url": url}
            for date, title, text, url in CHANNEL_HIGHLIGHTS
        ],
        "rubrics": pairs(CHANNEL_RUBRICS),
    }


def initialize_guest_editorial(apps, using):
    from core.dop_pages import GROUP_FAQ, GROUP_OCCASIONS, RULES_FAQ

    page_model = apps.get_model("core", "ContentPage")
    pages = apps.get_model("wagtailcore", "Page").objects.using(using).filter(live=True)
    territory = apps.get_model("core", "TerritoryItem").objects.using(using)
    faq = apps.get_model("core", "FaqItem").objects.using(using).filter(is_published=True)
    revision_model = apps.get_model("wagtailcore", "Revision")
    content_type_model = apps.get_model("contenttypes", "ContentType")

    def faq_ids(prefixes):
        return [pk for prefix in prefixes for pk in faq.filter(
            question__startswith=prefix,
        ).values_list("pk", flat=True)]

    sources = [source[1] for _, _, source in GROUP_OCCASIONS]
    group_territory = {
        title: territory.filter(title__startswith=title).values_list("pk", flat=True).first()
        for title in sources
    }
    defaults = {
        "group": group_defaults(group_territory, faq_ids(GROUP_FAQ)),
        "partner": partner_defaults(pages.filter(slug="chem-zanyatsya").values_list("pk", flat=True).first()),
        "rules": rules_defaults(faq_ids(RULES_FAQ), list(pages.filter(
            slug__in=("oferta", "politika-konfidencialnosti"),
        ).values_list("pk", flat=True))),
        "newsletter": newsletter_defaults(pages.filter(slug="dnevnik").values_list("pk", flat=True).first()),
    }
    for slug, kind in GUEST_TYPES.items():
        initialize_page_stream(
            page_model.objects.using(using).filter(slug=slug), "guest_editorial", kind, defaults[kind],
            revision_model, content_type_model,
        )
