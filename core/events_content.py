"""Тексты раздела «Как это бывает» и настройки баннера мероприятий."""

import json
from pathlib import Path

from core.editorial_seed import initialize_page_stream

EVENT_CATEGORIES = [
    ("new-year", "Новый год"),
    ("graduation", "Выпускные"),
    ("birthday", "Дни рождения"),
    ("wedding", "Свадьбы"),
    ("creative", "Творчество"),
    ("sport", "Спорт"),
]

ARCHIVE_COPY = {
    "new-year": (
        "Новогодне-Рождественское",
        ("Подготовка к Новому году здесь начинается\n задолго до 31 декабря. Мы украшаем домики\n и территорию, готовимся к празднику,\n а гости бронируют любимые даты ещё осенью.",),
    ),
    "graduation": (
        "Выпускные",
        (
            "Выпускной — это всегда больше, чем просто праздник. Будь то школа, университет, отряд из летнего лагеря или друзья, решившие собраться спустя годы, — мы рады стать местом вашей встречи.",
            'Первые выпускные прошли здесь, когда ещё не было самого "Сезона". Это были два особенно трогательных вечера выпускников из ДРП «Поленово», которые останутся в памяти самыми теплыми воспоминаниями.',
        ),
    ),
    "birthday": (
        "Дни рождения в Сезоне",
        ("Отличный повод собрать близких и провести время вместе — за большим столом, на террасе или на поляне под открытым небом — у каждого праздника здесь получается своя история.",),
    ),
    "wedding": (
        "Свадьбы",
        ("Небольшой полуостров, окруженный лесом и рекой, создаёт особенную атмосферу для камерной свадьбы. Близкие люди рядом, праздничный ужин под огнями гирлянд и вечер у костра — нам особенно нравится, когда вместо строгого сценария получается тёплый праздник, в котором всё по-настоящему.",),
    ),
    "creative": (
        "Творческое лето",
        ("Мастер-классы, творческие встречи, занятия и вечера на свежем воздухе. Кто-то приезжает рисовать, кто-то — делиться знаниями, а кто-то просто ищет вдохновение в новых местах и людях.",),
    ),
    "sport": (
        "Спорт и активности",
        ("Здесь есть место и для движения: йога-практики, ретриты, оздоровительные и командные выезды.",),
    ),
    "all": (
        "Прошедшие события",
        ("Праздники, творческие встречи и выезды в «Лучшем сезоне».",),
    ),
}


ARCHIVE_IMAGES = {
    "birthday": ("reference-pages/gazebo-birthday.webp", "reference-pages/gazebo-meal.webp", "reference-pages/gazebo-dinner.webp"),
    "creative": ("reference-pages/gazebo-workshop.webp", "partners/partners-community.jpg", "things/events-2.webp"),
    "sport": ("reference-pages/gazebo-team.webp", "things/active-4.webp", "things/events-4.webp"),
}


def archive_panels(archive, *, include_all=False):
    from core.models import EventArchive

    albums = {
        album.category: album
        for album in EventArchive.objects.select_related("photo_1", "photo_2", "photo_3")
    }
    by_category = {entry["category"]: entry for entry in archive if entry.get("category")}
    panels = []
    categories = [*EVENT_CATEGORIES, ("all", "Все")] if include_all else EVENT_CATEGORIES
    for key, label in categories:
        title, paragraphs = ARCHIVE_COPY[key]
        album = albums.get(key)
        if album is not None and not album.is_visible:
            continue
        if album and album.description.strip():
            paragraphs = album.description.strip().splitlines()

        if key == "new-year":
            photos = [{"static_image": f"img/events/new-year-{number}.webp"} for number in range(1, 4)]
        elif key == "all":
            photos = archive.copy()
            seen = {photo["image"].pk for photo in photos if photo["image"]}
            for panel in panels:
                for photo in panel["photos"]:
                    if photo and photo.get("static_image"):
                        photos.append(photo)
                    elif photo and photo["image"].pk not in seen:
                        seen.add(photo["image"].pk)
                        photos.append(photo)
        else:
            fallback = by_category.get(key)
            photos = [fallback] if fallback and fallback["image"] else []
            photos.extend({"static_image": f"img/{name}"} for name in ARCHIVE_IMAGES.get(key, ()))
            photos = photos[:3]
        photos += [None] * max(0, 3 - len(photos))
        if album:
            for index, photo in enumerate((album.photo_1, album.photo_2, album.photo_3)):
                if photo:
                    photos[index] = {"image": photo}
        panels.append({
            "key": key,
            "label": (album.tab_label if album else "") or label,
            "title": (album.title if album else "") or title,
            "paragraphs": [paragraph for paragraph in paragraphs if paragraph.strip()],
            "photos": photos,
            "video_slot": f"events-{key}",
            "poster": "img/events/new-year-poster.webp" if key == "new-year" else "",
        })
    default_order = {key: index for index, (key, _) in enumerate(categories)}
    panels.sort(key=lambda panel: (
        albums[panel["key"]].sort_order
        if panel["key"] in albums and albums[panel["key"]].sort_order is not None
        else default_order[panel["key"]]
    ))
    return panels


def initial_events_editorial():
    from core import dop_content as defaults

    return {
        "calendar_title": "Календарь Сезона",
        "calendar_lead": "Что происходит у нас и у наших соседей в каждом месяце.",
        "calendar_note": ("Точные даты объявляем заранее — самая информация в нашем Telegram.\n"
                          "Некоторые события плавающие — Масленица каждый год сдвигается."),
        "calendar": [
            {
                "number": number, "title": title,
                "highlights": list(defaults.SEASON_CALENDAR[number]) if number != 11 else [
                    "День народного единства в начале месяца",
                    "Самый спокойный месяц в году: лес, тишина и никого вокруг",
                ],
                "activities": [name for name, detail in defaults.ACTIVITY_DETAILS.items()
                               if number in detail["months"]] if number != 11 else [
                    "Ферма", "Баня", "Финская сауна", "Костровая зона", "Беседки",
                    "Фотосессии", "Спортивные игры", "Детская площадка",
                ],
                "holiday": "День народного единства" if number == 11 else "",
            }
            for number, title in enumerate(defaults.MONTHS, 1)
        ],
        "archive_title": "Как это бывает",
        "archive_lead": "Галерея прошедших событий. Собрали некоторые из моментов,\nкоторыми хочется поделиться.",
        "faq_title": "Ответы на вопросы",
        "faq": json.loads((Path(__file__).parent / "data" / "events_faq.json").read_text(encoding="utf-8")),
    }


def initialize_events_editorial(page_model, revision_model, content_type_model, using):
    initialize_page_stream(
        page_model.objects.using(using).filter(slug="meropriyatiya"),
        "events_editorial", "events", initial_events_editorial(), revision_model, content_type_model,
    )
