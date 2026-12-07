def initialize_territory_cards(apps, using):
    from core.temp_pages import TILE_PAGES
    from core.territory_content import ACTIVITY_TITLES, EXTRA_ACTIVITIES, title_key

    model = apps.get_model("core", "TerritoryItem")
    services = apps.get_model("services", "Service").objects.using(using).filter(is_published=True)
    service_ids = {" ".join(name.split()).lower(): pk for name, pk in services.values_list("name", "pk")}
    pages = apps.get_model("wagtailcore", "Page").objects.using(using).filter(
        live=True, slug__in={*TILE_PAGES.values(), "domik-1"},
    )
    page_ids = dict(pages.values_list("slug", "pk"))
    order = {title_key(title): index for index, title in enumerate(ACTIVITY_TITLES)}
    items = list(model.objects.using(using).filter(reference_name=""))
    for item in items:
        item.reference_name = item.title
        item.territory_order = order.get(title_key(item.title))
        item.show_on_territory = item.territory_order is not None
        item.show_on_home = item.title not in EXTRA_ACTIVITIES
        item.linked_service_id = service_ids.get(" ".join(item.title.split()).lower())
        target_slug = next((slug for start, slug in TILE_PAGES.items() if item.title.startswith(start)), None)
        if target_slug is None and "сауна" in item.title.lower():
            target_slug = "domik-1"
        item.detail_page_id = page_ids.get(target_slug)
    model.objects.using(using).bulk_update(items, [
        "reference_name", "territory_order", "show_on_territory", "show_on_home",
        "linked_service", "detail_page",
    ])
