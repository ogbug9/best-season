def initialize_service_links(apps, using):
    from core.temp_pages import SERVICE_PAGES

    pages = dict(apps.get_model("core", "ContentPage").objects.using(using).filter(
        slug__in=SERVICE_PAGES.values(),
    ).values_list("slug", "pk"))
    services = apps.get_model("services", "Service").objects.using(using)
    for service_slug, page_slug in SERVICE_PAGES.items():
        page_id = pages.get(page_slug)
        if page_id and not services.filter(detail_page_id=page_id).exists():
            services.filter(slug=service_slug, detail_page__isnull=True).update(detail_page_id=page_id)
