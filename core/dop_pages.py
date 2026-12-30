"""Наполнение доп. страниц на ContentPage (docs/dop-stranicy/18–20).

Факты — с сайта (FAQ, карточки, услуги) и из соцсетей «Лучшего сезона»;
источник указан у каждого блока. Тексты здесь — стартовые: если редактор
заполнит у страницы поле «Текст», он выводится над этими блоками.
Фото берутся только из уже загруженных изображений.
"""

TEMPLATES = {
    "chem-zanyatsya": "core/dop/chem_zanyatsya.html",
    "razvlecheniya": "core/dop/razvlecheniya.html",
    "meropriyatiya": "core/dop/meropriyatiya.html",
    "vyezdy-kompaniy": "core/dop/vyezdy.html",
    "partneram": "core/dop/partneram.html",
    "pravila-bronirovaniya": "core/dop/pravila.html",
    "rassylka": "core/dop/rassylka.html",
}

# 09.10: временные страницы питомцев, дневника и услуг (core/temp_pages.py).
from core.temp_pages import TEMPLATES as _TEMP_TEMPLATES  # noqa: E402

TEMPLATES.update(_TEMP_TEMPLATES)

# Сценарии, кубик, дождь и «Что взять» «Чем заняться» — core/things_content.py (макет 25.10).

# Развлечения: метки плиток по названию (бесплатно/платно, детям, в дождь).
ACTIVITY_TAGS = {
    "Контактная ферма": "free kids",
    "Батут": "free kids",
    "Костровая зона": "free kids",
    "Спортивные игры": "free kids",
    "Русская баня": "paid rain",
    "Финская сауна": "paid rain",
    "Фотосессии": "paid",
    "Река": "free",
    "Большая беседка": "paid rain",
    "Мастер-классы": "paid kids rain",
    "Аренда сапов": "paid",
    "Аренда велосипедов": "paid kids",
}
ACTIVITY_FILTERS = [("free", "Бесплатно"), ("paid", "Платно"), ("kids", "Детям"), ("rain", "В дождь")]

# Архив событий из постов Telegram (даты постов: 15.12.2025, 26.06.2026, 18.01.2025).
EVENT_ARCHIVE = [
    ("new-year", "Новый год", "Глэмпинг готовится к праздникам заранее, а на новогоднюю ночь домики бронируют первыми.", None),
    ("graduation", "Выпускной «Только свои»", "Весь глэмпинг для выпускников: поляна, костёр, беседка с печью и баня.", ("territory", "Костровая зона")),
    ("", "Крещенская купель", "Окунуться в речке, огибающей глэмпинг, и согреться в сауне с видом на лес.", ("territory", "Финская сауна")),
    ("creative", "Мастер-классы", "Живопись, флористика, йога-практики — летом и по праздникам.", ("territory", "Мастер-классы")),
]

GROUP_FACTS = [("4 домика", "до 16 гостей на ночь"), ("до 80", "гостей в беседке с русской печью"),
               ("баня", "на дровах, затопят к приезду"), ("в подарок", "фермерский завтрак на всю компанию")]
GROUP_OCCASIONS = [
    ("День рождения", "Скажите заранее — сделаем скидку, если повод день рождения.", ("territory", "Костровая зона")),
    ("Выпускной", "Свой праздник на природе, без чужих столиков рядом.", ("territory", "Спортивные игры")),
    ("Девичник", "Баня, беседка и вечер, который никто не прервёт.", ("territory", "Русская баня")),
    ("Выезд команды", "Перезагрузка вдали от офиса: поляна, игры, костёр.", ("territory", "Большая беседка")),
    ("Семейный праздник", "Все поколения вместе, а у детей — ферма и батут.", ("territory", "Контактная ферма")),
]
GROUP_FAQ = ("Можно ли слушать музыку", "Какая нужна предоплата", "Что если планы изменятся")

PARTNER_DIRECTIONS = [
    ("Компании и команды",
     "День рождения, встреча друзей, корпоративный выезд|или стратегическая сессия — у нас найдётся место|для любого повода собраться вместе. Можно арендовать|все 4 домика, провести время в большой беседке,|организовать ужин на свежем воздухе и продолжить|вечер у костра.",
     "размещение во всех 4 домиках, большую беседку (до 80 чел), баню и костровую зону.",
     "повод для встречи, желаемые даты и кол-во гостей.", "Обсудить детали"),
    ("Ретриты и выездные программы",
     "Йога-выезды, оздоровительные практики, обучающие|программы, творческие и писательские резиденции.|Уединённая территория, лес вокруг и возможность|разместить всю группу в четырёх домиках создают|подходящие условия для программ, которым важно|пространство и спокойная обстановка.\n\n"
     "Для занятий можно использовать большую беседку|или открытую поляну. На время проведения программы|территорию можно полностью закрыть для других гостей.",
     "размещение группы в 4 домиках, площадки для занятий и возможность аренды всей территории.",
     "описание программы, желаемые даты и количество участников. Обсудим условия и поможем организовать пространство под ваши задачи.", "Обсудить программу"),
    ("Коммерческие съёмки",
     "Фотосессии, видео, съёмки брендов и каталогов.|На одной территории собраны разные локации: домики|и террасы, лес, река, озеро, поляна, баня, беседка и ферма.|Можно менять декорации и планы,|не тратя время на переезды.",
     "площадку в аренду, по часам или на день.",
     "задачу, размер группы и даты.|Стоимость зависит от масштаба.", "Запросить условия"),
    ("Ведущие мастер-классов и местные партнёры",
     "Живопись, флористика, ремёсла и другие занятия,|которыми хочется делиться с людьми. Если вы создаёте|что-то своё и ищете место для встреч, мастер-классов или|выездных занятий, будем рады обсудить сотрудничество.\n\n"
     "Можно арендовать отдельную локацию для одного|мероприятия или организовать многодневную программу|с размещением участников.",
     "отдельные локации или всю территорию.",
     "программу, даты и количество участников.", "Предложить сотрудничество"),
    ("Блогеры и медиа",
     "Лес, река, терраса и поляна без заборов — фон, который|не нужно строить. Свет утром и на закате здесь особенно|хорош. Берём 1-2 коллабораций в месяц,|чтобы это оставалось сотрудничеством, а не потоком.",
     "проживание в домике и свободу снимать где угодно.",
     "идею, формат публикации и даты.", "Предложить коллаборацию"),
]

PARTNER_IMAGES = {
    "Компании и команды": ("partner-companies.jpg", "Гости собрались за общим столом в беседке"),
    "Ретриты и выездные программы": ("partner-retreats.jpg", "Группа занимается йогой на поляне"),
    "Коммерческие съёмки": ("partner-commercial-shoot.jpg", "Съёмка с домашней птицей на территории глэмпинга"),
    "Ведущие мастер-классов и местные партнёры": ("partner-workshops.jpg", "Участники мастер-класса собирают цветочную композицию"),
    "Блогеры и медиа": ("partner-bloggers.jpg", "Гостья у домика на заснеженной территории"),
}

PARTNER_FAQ = [
    {"pk": "partner-1", "question": "Сколько человек помещается?", "answer": "<p>С ночёвкой в домиках до 16, если приехать с палатками ~ 150 человек. На дневном мероприятии в крытой беседке помещается до 80 чел. Если людей больше, чем спальных мест, часть группы можно разместить в соседнем глэмпинге — в 4 мин. от нас.</p>"},
    {"pk": "partner-2", "question": "Можно ли арендовать глэмпинг целиком?", "answer": "<p>Да, это основной формат для выездных мероприятий и корпоративов. На время аренды посторонних на территории нет.</p>"},
    {"pk": "partner-3", "question": "Есть ли питание?", "answer": "<p>В каждом доме оснащённая кухня и своя мангальная зона, в беседке — русская печь. Можно привезти своего повара или заказать доставку. Продукты с нашей фермы — молоко, яйца, сыр — закажите заранее.</p>"},
    {"pk": "partner-4", "question": "Можно ли приехать посмотреть заранее?", "answer": "<p>Да, и мы это советуем. Напишите, договоримся на удобный день.<br class=\"partner-reference-break\"> С организаторами, которые приезжают издалека, можем сделать видеосозвон.</p>"},
    {"pk": "partner-5", "question": "Какая нужна предоплата и что с отменой?", "answer": "<p>Для аренды всего глэмпинга предоплата 50%, в праздничные дни — 100%.</p><p>Условия отмены: при отмене бронирования за 2 недели и более - возвращаем 100%<br class=\"partner-reference-break\"> предоплаты, от 7 до 14 дней до заезда - возвращаем 50%, менее 7 дней - предоплата<br class=\"partner-reference-break\"> не возвращается. Для комплексной аренды правила жёстче, чем для обычной брони:<br class=\"partner-reference-break\"> закрывая даты под вас, мы снимаем их с продажи.</p>"},
    {"pk": "partner-6", "question": "Нужен ли договор?", "answer": "<p>Для компаний и организаторов — да, работаем по договору, закрывающие документы предоставляем.</p>"},
    {"pk": "partner-7", "question": "Берёте ли блогеров?", "answer": "<p>1-2 коллаба в месяц. Интересны тревел и лайфстайл с живой аудиторией из Москвы<br class=\"partner-reference-break\"> и Тулы. Напишите, что предлагаете и на какие даты, — будем рады сотрудничеству.</p>"},
    {"pk": "partner-8", "question": "Можно ли проводить съёмки?", "answer": "<p>Да, коммерческие съёмки и фотосессии возможны. Условия зависят от масштаба: частная фотосессия и съёмочная группа с оборудованием — разные истории.</p>"},
]

# Правила бронирования собираются из тех же ответов FAQ (правка в одном месте).
RULES_FAQ = (
    "Какая нужна предоплата", "Что если планы изменятся", "Во сколько заезд и выезд", "Как проходит заселение",
    "Можно ли с животными", "Можно ли слушать музыку", "Действует ли скидка", "Суммируются ли скидки",
    "Действуют ли акции",
)
# FAQ «Какие условия бронирования и отмены?»
CANCEL_SCALE = [("100 %", "предоплаты вернём при отмене за 7 дней и раньше"),
                ("50 %", "при отмене за 6–4 дня"),
                ("0 %", "при отмене за 3 дня и позднее или незаезде")]
BOOKING_STEPS = [("Выбрать даты", "в окне бронирования"),
                 ("Предоплата 50 %", "остальное — при заселении"),
                 ("Подтверждение", "пришлём детали и как добраться"),
                 ("Заезд с 14:00", "выезд до 12:00, встретим лично")]


def _image(source):
    from core.models import TerritoryItem, image_titled

    kind, value = source
    if kind == "image":
        return image_titled(value)
    item = TerritoryItem.objects.filter(title__startswith=value).select_related("image").first()
    return item.image if item else None


def _faq(starts):
    from core.models import FaqItem

    items = list(FaqItem.objects.filter(is_published=True))
    return [item for start in starts for item in items if item.question.startswith(start)]


def context_for(page, request):
    """Контекст доп. страницы по слагу; пустой словарь для остальных."""
    from django.db.models import Q
    from wagtail.models import Page

    from core.models import TerritoryItem
    from services.models import Service

    from core import temp_pages

    if page.slug in temp_pages.SLUGS:
        return temp_pages.context(page, request)
    slug = page.slug
    services = {service.slug: service for service in Service.objects.filter(is_published=True)}
    if slug == "chem-zanyatsya":
        from django.utils.html import escape, format_html

        from core import things_content as things
        from core.models import SiteSettings
        from core.templatetags.marketing_tags import marketing_url

        if page.things_content:
            copy = page.things_content[0].value
        else:
            house_slugs = {scenario["house"] for scenario in things.SCENARIOS if scenario.get("house")}
            houses = {house.slug: house for house in Page.objects.live().filter(slug__in=house_slugs)}
            destinations = {target.slug: target for target in Page.objects.live().filter(
                slug__in=("territoriya", "interesnoe-ryadom"),
            )}
            copy = {**things.initial_editorial(houses, services), **things.initial_stay_and_faq(destinations)}
        scenarios = []
        for scenario in copy["scenarios"]:
            house = scenario.get("house_page")
            steps = [
                {**step, "service": step["service"] if step.get("service") and step["service"].is_published else None}
                for step in scenario["steps"]
            ]
            scenarios.append({**scenario, "steps": steps, "house_page": house if house and house.live else None})
        stay_panels = [
            {
                **panel,
                "cards": [
                    {**card, "photo": things.STAY_PHOTO_OVERRIDES.get(card["photo"], card["photo"])}
                    for card in panel["cards"]
                ],
            }
            for panel in copy["stay"]
        ]
        chat_url = SiteSettings.for_request(request).telegram_chat_url
        faq = []
        for item in copy["faq"]:
            answer = getattr(item["answer"], "source", item["answer"])
            phrase = item["telegram_phrase"]
            if chat_url and phrase:
                link = format_html('<a href="{}">{}</a>', marketing_url(chat_url, "chem_zanyatsya"), phrase)
                answer = answer.replace(str(escape(phrase)), link, 1)
            faq.append({"pk": item["key"], "question": item["question"], "answer": answer})
        dice = copy["dice"]
        dice_game = {
            **dice, "type": "dice", "key": "weekend", "initial_face": things.DICE["initial_face"],
            "initial": (dice["initial"]["title"], dice["initial"]["text"]),
            "options": [(idea["title"], idea["text"]) for idea in dice["options"]],
        }
        return {"things_copy": copy, "things_dice": dice_game, "scenarios": scenarios, "stay_panels": stay_panels,
                "things_faq": faq,
                "houses_page": Page.objects.live().filter(slug="razmeshchenie").first()}
    if slug == "razvlecheniya":
        tiles = []
        for item in TerritoryItem.objects.filter(is_published=True).select_related("image"):
            tiles.append({"title": item.title, "text": item.description, "image": item.image})
        for service in services.values():
            if not any(" ".join(tile["title"].split()) == " ".join(service.name.split()) for tile in tiles):
                tiles.append({"title": " ".join(service.name.split()), "text": service.short_description,
                              "image": service.display_image})
        for tile in tiles:
            tile["tags"] = next((tags for start, tags in ACTIVITY_TAGS.items() if tile["title"].startswith(start)), "free")
            tile["service"] = next((s for s in services.values()
                                    if " ".join(s.name.split()) == " ".join(tile["title"].split())), None)
        from django.utils import timezone

        from core import dop_content as dc

        for tile in tiles:
            detail = next((d for start, d in dc.ACTIVITY_DETAILS.items() if tile["title"].startswith(start)), None)
            tile["detail"] = detail
            tile["months"] = " ".join(f"m{m}" for m in (detail["months"] if detail else range(1, 13)))
        month = timezone.localdate().month
        return {"tiles": tiles, "filters": ACTIVITY_FILTERS, "months": list(enumerate(dc.MONTHS, start=1)),
                "current_month": month}
    if slug == "meropriyatiya":
        from calendar import Calendar
        from datetime import date

        from forms.forms import EventForm
        from core.events_content import archive_panels, initial_events_editorial
        from core.models import Event, _consent_page

        from django.utils import timezone

        today = timezone.localdate()
        published = Event.objects.filter(is_published=True).select_related("image")
        upcoming = list(Event.upcoming(today))
        past = list(published.filter(Q(end_date__lt=today) | Q(end_date__isnull=True, date__lt=today)).order_by("-date")[:6])
        # Прошедшие события из админки идут первыми, затем архив из постов Telegram.
        archive = [{"title": event.title, "text": event.description, "image": event.image} for event in past]
        archive += [{"title": title, "text": text, "image": _image(photo) if photo else None, "category": category}
                    for category, title, text, photo in EVENT_ARCHIVE]
        chosen = next((event for event in upcoming if request and str(event.pk) == request.GET.get("event")), None)
        topic = f"{chosen.title}, {chosen.date:%d.%m.%Y}" if chosen else "Ближайшие события"
        copy = page.events_editorial[0].value if page.events_editorial else initial_events_editorial()
        months = {month["number"]: month for month in copy["calendar"]}
        november_year = today.year + (11 < today.month)
        november_holiday = bool(months.get(11) and months[11]["holiday"] and date(november_year, 11, 4).weekday() < 5)
        calendar = [
            {
                "num": n, "key": f"m{n}", "name": months[n]["title"],
                "items": months[n]["highlights"], "holiday": months[n]["holiday"],
                "days_off": sum(bool(day) for week in Calendar().monthdayscalendar(today.year + (n < today.month), n)
                                for day in week[5:]) + (n == 11 and november_holiday),
                "activities": months[n]["activities"],
            }
            for n in (*range(today.month, 13), *range(1, today.month))
            if n in months
        ]
        active_archive = request.GET.get("archive", "new-year") if request else "new-year"
        panels = archive_panels(archive, include_all=bool(past) or active_archive in ("", "all"))
        if active_archive == "":
            active_archive = "all"
        visible_archive = [panel["key"] for panel in panels]
        if active_archive not in visible_archive:
            active_archive = "new-year" if "new-year" in visible_archive else next(iter(visible_archive), "")
        active_month = request.GET.get("month") if request else None
        if active_month not in {f"m{month['num']}" for month in calendar}:
            active_month = calendar[0]["key"] if calendar else ""
        return {"calendar": calendar, "current_month": today.month,
                "active_month": active_month, "upcoming": upcoming, "event_today": today,
                "events_copy": copy, "events_faq": copy["faq"],
                "archive": archive, "archive_panels": panels, "active_archive": active_archive,
                "event_form": EventForm(auto_id="event_%s", initial={"topic": topic, "event": chosen}),
                "chosen_event": chosen, "consent_page": _consent_page(request)}
    if slug == "vyezdy-kompaniy":
        from forms.forms import GroupForm
        from core.models import _consent_page
        from core.guest_content import topic_choices, unpack_pairs

        occasion = request.GET.get("occasion", "") if request else ""
        bonfire = TerritoryItem.objects.filter(title="Костровая зона").select_related("image").first()
        from core import dop_content as dc

        copy = _guest_copy(page, "group")
        if copy:
            occasions = [
                {**item, "image": item["image"] or getattr(item["territory"], "image", None)}
                for item in copy["occasions"]
            ]
        else:
            occasions = [{"title": title, "text": text, "image": _image(photo)} for title, text, photo in GROUP_OCCASIONS]
        return {"group_timeline": unpack_pairs(copy["timeline"]) if copy else dc.GROUP_TIMELINE,
                "group_checklist": copy["checklist"] if copy else dc.GROUP_CHECKLIST,
                "group_facts": unpack_pairs(copy["facts"]) if copy else GROUP_FACTS, "occasions": occasions,
                "group_faq": _published_faq(copy["faq"]) if copy else _faq(GROUP_FAQ),
                "group_image": (copy["video_poster"] if copy else None) or (bonfire.image if bonfire else None),
                "group_form": GroupForm(
                    auto_id="group_%s", initial={"topic": occasion},
                    topic_choices=topic_choices("group", getattr(page, "guest_editorial", None)),
                ),
                "consent_page": _consent_page(request)}
    if slug == "partneram":
        from forms.forms import PartnerForm
        from core.guest_content import partner_defaults, topic_choices
        from core.models import _consent_page

        direction = request.GET.get("direction", "") if request else ""
        copy = _guest_copy(page, "partner") or partner_defaults(
            Page.objects.live().filter(slug="chem-zanyatsya").first(),
        )
        directions = [
            {**item, "paragraphs": [part.splitlines() for part in item["paragraphs"]],
             "expect_lines": item["expect"].splitlines()}
            for item in copy["directions"]
        ]
        initial = {"topic": direction}
        if request and request.GET.get("request") == "media-kit":
            initial["message"] = copy["media_kit_message"]
        from core import dop_content as dc

        audience = [(value, label, dc.SRC.get(src)) for value, label, src in dc.AUDIENCE]
        activities = copy["activities_page"]
        return {"audience": audience, "direction_columns": (directions[::2], directions[1::2]),
                "partner_faq": [{**item, "pk": item["key"]} for item in copy["faq"]],
                "partner_form": PartnerForm(
                    auto_id="partner_%s", initial=initial,
                    topic_choices=topic_choices("partner", getattr(page, "guest_editorial", None)),
                ),
                "partner_activities_page": activities if activities and activities.live else None,
                "consent_page": _consent_page(request)}
    if slug == "pravila-bronirovaniya":
        from core.guest_content import unpack_pairs
        from houses.booking import rates

        fees = rates()
        copy = _guest_copy(page, "rules")
        legal = (
            [entry for entry in copy["documents"] if entry and entry.live]
            if copy else Page.objects.live().filter(slug__in=("oferta", "politika-konfidencialnosti"))
        )
        return {"booking_steps": unpack_pairs(copy["steps"]) if copy else BOOKING_STEPS,
                "cancel_scale": CANCEL_SCALE, "rules_faq": _published_faq(copy["faq"]) if copy else _faq(RULES_FAQ),
                "legal_pages": legal, "pet_small_fee": fees.pet_small_fee, "pet_large_fee": fees.pet_large_fee}
    if slug == "rassylka":
        from core.models import ChannelPost

        import datetime

        from core.guest_content import newsletter_defaults, unpack_pairs

        copy = _guest_copy(page, "newsletter") or newsletter_defaults(
            Page.objects.live().filter(slug="dnevnik").first(),
        )
        highlights = [
            {**item, "date": datetime.date.fromisoformat(item["date"]) if isinstance(item["date"], str) else item["date"]}
            for item in copy["highlights"]
        ]
        diary = copy["diary"]
        return {"channel_posts": ChannelPost.objects.all()[:copy["posts_limit"]], "highlights": highlights,
                "rubrics": unpack_pairs(copy["rubrics"]),
                "diary_page": diary if diary and diary.live else None}
    return {}


def _guest_copy(page, kind):
    fields = getattr(page, "guest_editorial", None)
    if fields and fields[0].block_type == kind:
        return fields[0].value
    return None


def _published_faq(items):
    return [item for item in items if item and item.is_published]
