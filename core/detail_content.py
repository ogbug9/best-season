from core.editorial_seed import initialize_page_stream


TUPLE_SECTIONS = {
    **{key: ("title", "text") for key in ("facts", "route", "evening", "animals", "gifts", "steps")},
    "crafts": ("title", "icon", "text", "note"),
    "sports": ("icon", "title", "text"),
    "versus": ("label", "sauna", "banya"),
    "year": ("month", "text"),
}
PLAIN_LISTS = ("from_farm", "occasions", "pack", "chips")
SCALARS = ("season", "capacity", "sky")


def initial_detail(data, house_related, faq_ids):
    return {
        "tagline": data.get("tagline", data.get("kicker", "")),
        "use_custom_photos": False,
        "photos": [],
        "related": house_related,
        "linked_faq": faq_ids,
        "faq": [{"title": title, "text": text} for title, text in data.get("faq", ())],
        "months": [str(month) for month in data.get("months", ())],
        "sections": [
            {"type": key, "value": [dict(zip(names, row)) for row in data[key]]}
            for key, names in TUPLE_SECTIONS.items() if key in data
        ] + [
            {"type": key, "value": data[key]} for key in (*PLAIN_LISTS, *SCALARS) if key in data
        ],
    }


def initial_pet(pet, image_id):
    return {
        "show_in_list": True,
        "accusative": pet["acc"], "instrumental": pet["ins"], "image": image_id,
        **{key: pet[key] for key in ("motto", "traits", "likes", "story")},
        "meters": [{"label": label, "level": level} for label, level in pet["meters"]],
    }


def detail_sections(original, copy):
    if not copy:
        return original
    configured = {section.block_type: section.value for section in copy["sections"]}
    detail = {**original, "tagline": copy["tagline"], "kicker": copy["tagline"]}
    detail["faq"] = [(row["title"], row["text"]) for row in copy["faq"]]
    detail["months"] = [int(month) for month in copy["months"]]
    for key, fields in TUPLE_SECTIONS.items():
        if key in original or key in configured:
            detail[key] = [tuple(row[field] for field in fields) for row in configured.get(key, ())]
    for key in PLAIN_LISTS:
        if key in original or key in configured:
            detail[key] = configured.get(key, [])
    for key in SCALARS:
        if key in original or key in configured:
            detail[key] = configured.get(key)
    return detail


def initialize_details(page_model, faq_model, image_model,
                       revision_model, content_type_model, using):
    from core.temp_pages import MORE, PETS, SERVICES, SERVICE_TITLES

    pages = page_model.objects.using(using)
    page_ids = dict(pages.filter(slug__in=(*MORE, *SERVICES, *PETS)).values_list("slug", "pk"))
    for slug, data in {**MORE, **SERVICES}.items():
        if slug not in page_ids:
            continue
        nearby = data.get("related", [key for key in SERVICES if key != slug and slug in SERVICES])
        related = [
            {"page": page_ids[key], "label": MORE[key]["title"] if key in MORE else SERVICE_TITLES[key]}
            for key in nearby if key in page_ids
        ]
        faq_ids = []
        for prefix in data.get("faq_starts", ()):
            matches = faq_model.objects.using(using).filter(
                is_published=True, question__startswith=prefix,
            ).values_list("pk", flat=True)
            faq_ids.extend(matches)
        initialize_page_stream(
            pages.filter(pk=page_ids[slug]), "detail_editorial", "details",
            initial_detail(data, related, faq_ids),
            revision_model, content_type_model,
        )
    for slug, data in PETS.items():
        if slug not in page_ids:
            continue
        image = image_model.objects.using(using).filter(title=data["image"]).values_list("pk", flat=True).first()
        initialize_page_stream(
            pages.filter(pk=page_ids[slug]), "pet_profile", "profile", initial_pet(data, image),
            revision_model, content_type_model,
        )
