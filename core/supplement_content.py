from uuid import uuid4

from core.guest_content import pairs, unpack_pairs


def _stream_value(field, entries):
    return field.to_python([
        {"type": kind, "value": value, "id": str(uuid4())}
        for kind, value in entries
    ])


def initialize_supplements(apps, using):
    from core.dop_content import SRC
    from core.dop_extras import EXTRAS
    from core.dop_stories import STORIES
    from core.temp_pages import MORE, PETS, PETS_INDEX, SERVICES

    model = apps.get_model("core", "PageSupplement")
    pages = dict(apps.get_model("wagtailcore", "Page").objects.using(using).filter(
        depth__gt=2,
    ).values_list("slug", "pk"))
    images = apps.get_model("wagtailimages", "Image").objects.using(using)
    territory = apps.get_model("core", "TerritoryItem").objects.using(using)
    full = {"directions", "services", "vyezdy-kompaniy", "pravila-bronirovaniya", "rassylka",
            PETS_INDEX, *PETS, *SERVICES}
    aliases = {"directions": "kak-dobratsya", "services": "uslugi",
               "nearby": "interesnoe-ryadom", "faq": "voprosy"}

    def photo_source(source):
        kind, value = source
        if kind == "image":
            return {"image": images.filter(title=value).values_list("pk", flat=True).first()}
        return {"territory": territory.filter(title__startswith=value).values_list("pk", flat=True).first()}

    def extra_value(row):
        kind = row["type"]
        if kind == "numbers":
            return pairs(row["items"])
        if kind == "marquee":
            return row["words"]
        if kind == "collage":
            return {**row, "photos": [photo_source(item) for item in row["images"]]}
        if kind == "compare":
            return {**row, "rows": pairs(row["rows"])}
        if kind == "path":
            return {**row, "steps": pairs(row["steps"])}
        return None if kind in ("now", "radius") else row

    records = []
    for key in sorted({*full, *MORE, "nearby", "faq"}):
        page_id = pages.get(aliases.get(key, key))
        if page_id is None:
            continue
        values = {}
        for field, slot in (("top_sections", "top"), ("after_sections", "after")):
            allowed = key in full or (key == "faq" and slot == "top") or (key in MORE and slot == "after")
            entries = [
                (item["type"], extra_value(item)) for item in EXTRAS.get(key, ())
                if allowed and item.get("slot", "after") == slot
            ]
            values[field] = _stream_value(model._meta.get_field(field), entries)
        stories = []
        if key in full or key == "nearby":
            for row in STORIES.get(key, ()):
                quote, attribution = row.get("quote", ("", ""))
                label, url = SRC.get(row.get("source"), ("", ""))
                stories.append(("story", {
                    **row, "facts": pairs(row.get("facts", ())),
                    "quote": quote, "attribution": attribution,
                    "source_label": label, "source_url": url,
                }))
        values["stories"] = _stream_value(model._meta.get_field("stories"), stories)
        if any(values.values()):
            records.append(model(scope_key=key, page_id=page_id, **values))
    model.objects.using(using).bulk_create(records, ignore_conflicts=True)


def editorial_stories(record):
    return [
        {
            **row.value, "facts": unpack_pairs(row.value["facts"]),
            "quote": (row.value["quote"], row.value["attribution"]) if row.value["quote"] else None,
            "link": (row.value["source_label"], row.value["source_url"]) if row.value["source_url"] else None,
        }
        for row in record.stories
    ]


def editorial_extras(stream):
    from core.dop_extras import _now_block, _radius_block

    extras = []
    for row in stream:
        kind, value = row.block_type, row.value
        if kind == "numbers":
            data = {"items": unpack_pairs(value)}
        elif kind == "marquee":
            data = {"words": value}
        elif kind == "collage":
            photos = [
                item["image"] or getattr(item["territory"], "image", None)
                for item in value["photos"]
            ]
            if not any(photos):
                continue
            data = {**value, "photos": [image for image in photos if image]}
        elif kind == "compare":
            data = {**value, "rows": unpack_pairs(value["rows"])}
        elif kind == "path":
            data = {**value, "steps": unpack_pairs(value["steps"])}
        elif kind == "now":
            data = _now_block()
        elif kind == "radius":
            data = _radius_block()
        else:
            data = value
        extras.append({**data, "type": kind})
    return extras
