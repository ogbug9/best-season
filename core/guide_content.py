from urllib.parse import quote

from core.editorial_seed import initialize_page_stream


def initial_directions():
    from core.dop_content import PACKING, ROAD_TIPS, ROUTE_FROM, TRAIN_OPTIONS, source_links

    return {
        "routes": [{"label": label, "origin": origin} for label, origin in ROUTE_FROM],
        "road_tips": ROAD_TIPS,
        "trains": [
            {**row, "links": [{"label": label, "url": url} for label, url in source_links(row["sources"])]}
            for row in TRAIN_OPTIONS
        ],
        "packing": [{"key": key, "text": text} for key, text in PACKING],
    }


def directions_context(copy, destination):
    return {
        "route_links": [
            (row["label"], row.get("url") or f'https://yandex.ru/maps/?rtext={quote(row["origin"])}~{quote(destination)}&rtt=auto')
            for row in copy["routes"]
        ],
        "road_tips": copy["road_tips"],
        "train_options": [
            {**row, "links": [(link["label"], link["url"]) for link in row["links"]]}
            for row in copy["trains"]
        ],
        "packing": [(row["key"], row["text"]) for row in copy["packing"]],
    }


def initial_gallery():
    from core.gallery_content import LOCATIONS, SEASONS

    def cards(rows):
        return [{"key": key, "label": label, "description": description} for key, label, description in rows]

    return {
        "seasons_title": "Сезон по сезонам",
        "seasons_lead": "Поляна одна, но зимой и летом вы побываете как будто в разных местах.",
        "seasons": cards(SEASONS),
        "locations_title": "Лучший сезон в деталях и локациях",
        "locations_lead": "Если смотрите перед бронью — начните отсюда.",
        "locations": cards(LOCATIONS),
    }


def gallery_sections(copy, items):
    output = []
    for section, field in (("seasons", "season"), ("locations", "category")):
        first = {}
        for item in items:
            first.setdefault(item[field], item)
        cards = [
            (row["label"], row["description"], {"image": row["image"]} if row.get("image") else first.get(row["key"]))
            for row in copy[section]
        ]
        if cards:
            output.append((section, copy[f"{section}_title"], copy[f"{section}_lead"], cards))
    return output


def initialize_guide_sections(apps, using):
    revision = apps.get_model("wagtailcore", "Revision")
    content_type = apps.get_model("contenttypes", "ContentType")
    for model_name, field, kind, seed in (
        ("DirectionsPage", "directions_editorial", "directions", initial_directions),
        ("GalleryPage", "gallery_editorial", "gallery", initial_gallery),
    ):
        model = apps.get_model("core", model_name)
        initialize_page_stream(model.objects.using(using).all(), field, kind, seed(), revision, content_type)
