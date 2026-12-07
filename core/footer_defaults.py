"""Initial footer links shared by migration 0050 and first installation."""

FOOTER_LINKS_V1 = {
    "stay": (
        ("akcii", "Акции"), ("__booking__", "Бронирование"),
        ("razmeshchenie", "Дома"), ("pravila-bronirovaniya", "Правила бронирования"),
        ("vyezdy-kompaniy", "Выезды компаний"),
    ),
    "territory": (
        ("chem-zanyatsya", "Чем заняться"), ("uslugi", "Доп услуги"),
        ("meropriyatiya", "Мероприятия"), ("interesnoe-ryadom", "Интересное рядом"),
    ),
    "about": (
        ("galereya", "Галерея"), ("otzyvy", "Отзывы"), ("kontakty", "Контакты"),
        ("voprosy", "FAQ"), ("partneram", "Партнерам"),
    ),
    "documents": (
        ("soglasie-na-rassylku", "Рассылка"), ("oferta", "Оферта"),
        ("politika-konfidencialnosti", "Политика конфиденциальности"),
        ("soglasie-na-obrabotku", "Персональные данные"),
    ),
}


def initialize_footer_links(site, navigation_model, link_model, text_model, using):
    candidates = site.root_page.__class__.objects.using(using).filter(
        path__startswith=site.root_page.path,
        slug__in=[slug for links in FOOTER_LINKS_V1.values() for slug, _ in links],
    ).order_by("-live", "path").values_list("slug", "pk")
    pages = {}
    for slug, page_id in candidates:
        pages.setdefault(slug, page_id)
    if not pages:
        return
    navigation, created = navigation_model.objects.using(using).get_or_create(
        site_id=site.pk, defaults={"use_custom_links": True},
    )
    if not created:
        return
    labels = dict(text_model.objects.using(using).filter(
        key__startswith="footer-link-",
    ).values_list("key", "text"))
    link_model.objects.using(using).bulk_create([
        link_model(
            navigation_id=navigation.pk, section=section, sort_order=position,
            label=labels.get(f"footer-link-{slug}", label),
            page_id=pages.get(slug), opens_booking=(slug == "__booking__"),
        )
        for section, links in FOOTER_LINKS_V1.items()
        for position, (slug, label) in enumerate(links)
        if slug in pages or slug == "__booking__"
    ])
