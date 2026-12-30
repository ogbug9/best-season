from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from modelcluster.fields import ParentalKey, ParentalManyToManyField
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.fields import RichTextField
from wagtail.models import Orderable, Page
from wagtail.search import index

from core.models import ICON_CHOICES

# Требование п. 4.1.2 ТЗ: галерея не меньше 15 фото на дом.
MIN_GALLERY_IMAGES = 15

# Ограниченный набор форматирования: п. 8 ТЗ — редактор не должен иметь
# возможности сломать вёрстку. Заголовки и произвольный HTML недоступны.
BODY_FEATURES = ["bold", "italic", "link", "ul", "ol"]

# Подпись под заголовком «Что добавить» — текст с макета.
DEFAULT_SERVICES_INTRO = (
    "Чем можно разнообразить ваш отдых: русская баня, беседка,\n"
    "фотосессия с животными. Скажите заранее — подготовим к вашему приезду."
)
# Заглушка, засеянная до появления текста с макета. Она сидит в ревизиях
# страницы, поэтому вычистить её миграцией нельзя: публикация старого
# черновика вернула бы её обратно. Подменяем при выводе.
STALE_SERVICES_INTRO = {
    "Описание доп услуг за дополнительную плату.\n"
    "Можно добавить сюда те самые якоря.",
    "Описание доп услуг за дополнительную плату. "
    "Можно добавить сюда те самые якоря.",
    # Тот же текст с переносом по прежней версии макета (до Houses.svg
    # 4282): его засевал seed_content, в новом макете строка рвётся после
    # «беседка,».
    "Чем можно разнообразить ваш отдых: русская баня, беседка, "
    "фотосессия с животными.\n"
    "Скажите заранее — подготовим к вашему приезду.",
}


class HouseIndexPage(Page):
    """Раздел «Наши домики» / «Размещение» — родитель для страниц домов."""

    hero_image = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name="Фото первого экрана",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    # Заголовок на странице и название в меню — это разные вещи: в меню
    # пункт называется «Размещение», а на самой странице в макете стоит
    # «Наши домики». Раньше H1 брался из title и на странице печаталось
    # название пункта меню.
    heading = models.CharField(
        "Заголовок на странице", max_length=120, blank=True,
        help_text="Если пусто — берётся название страницы",
    )
    # Подпись под заголовком «Доп услуги». В макете она в две строки,
    # перенос расставлен руками — держим его в самом тексте.
    services_intro = models.TextField(
        "Подпись под заголовком «Доп услуги»", blank=True,
        help_text="Перенос строки задаётся переводом строки",
    )
    intro = RichTextField("Вступительный текст", blank=True, features=BODY_FEATURES)

    content_panels = Page.content_panels + [
        FieldPanel("heading"),
        FieldPanel("hero_image"),
        FieldPanel("intro"),
        FieldPanel("services_intro"),
    ]

    subpage_types = ["houses.HousePage"]
    max_count = 1

    class Meta:
        verbose_name = "Раздел «Наши домики»"

    @property
    def services_intro_display(self):
        """Подпись под заголовком: текст редактора либо текст с макета."""
        text = (self.services_intro or "").replace("\r\n", "\n").strip()
        if not text or text in STALE_SERVICES_INTRO:
            return DEFAULT_SERVICES_INTRO
        return text

    def get_context(self, request):
        from services.models import Service, ServicesPage

        context = super().get_context(request)
        context["houses"] = (
            HousePage.objects.child_of(self)
            .live()
            .select_related("hero_image")
            .order_by("sort_order_index", "title")
        )
        # П. 9.2.2 ТЗ: «Размещение» = раздел с домиками + доп услуги —
        # одна страница, а не две. В макете доп услуги показаны двумя
        # рядами: почасовые объекты (баня, беседка) — крупными карточками
        # 610×500, остальное — плитками 295×295 с одним названием.
        services = Service.objects.filter(is_published=True)
        context["services"] = services
        context["hourly_services"] = services.filter(is_hourly=True)
        context["tile_services"] = list(services.filter(
            is_hourly=False,
            slug__in=("arenda-sapov", "master-klassy", "fotosessii", "arenda-velosipedov"),
        ))
        # Тот же аккордеон, что на главной — набор вопросов общий
        from core.models import FaqItem, TerritoryItem, TerritoryPage

        services_page = ServicesPage.objects.live().first()
        services_url = services_page.get_url(request) if services_page else ''
        for service in context['tile_services']:
            # The four service descriptions are awaiting owner-approved copy.
            service.tile_description = service.short_description
            service.tile_details_url = (services_url + '#service-' + service.slug) if services_url else ''

        mobile_titles = ('Русская баня', 'Фотосессии', 'Река "Скнижка"', 'Большая беседка')
        mobile_tiles = {item.title: item for item in TerritoryItem.objects.filter(
            is_published=True, title__in=mobile_titles,
        ).select_related('image')}
        context['mobile_services'] = [mobile_tiles[title] for title in mobile_titles if title in mobile_tiles]
        context['mobile_services_page'] = TerritoryPage.objects.live().first()
        territory_url = context['mobile_services_page'].get_url(request) if context['mobile_services_page'] else ''
        for item in context['mobile_services']:
            item.tile_description = item.description
            item.details_url = (services_url + '#service-fotosessii') if item.title == 'Фотосессии' and services_url else (item.link_url or territory_url)

        from core.faq_sets import CATALOG_FAQ, page_faq

        context["faq"] = page_faq(CATALOG_FAQ)
        return context


class HousePage(Page):
    """Страница дома. Порядок блоков на странице зафиксирован в шаблоне
    по п. 4.1 ТЗ и редактором не меняется — он правит только содержимое.
    """

    # Точное название категории, как заведено в PMS Контура.
    # Предвыбор дома в виджете технически невозможен (см. 03-kontur-widget.md),
    # поэтому название выводится подписью рядом с кнопкой бронирования — п. 5.3.2 ТЗ.
    pms_name = models.CharField(
        "Название категории в Контуре",
        max_length=255,
        blank=True,
        help_text=(
            "Точно как заведено в PMS Контур.Отеля. "
            "Выводится подписью у кнопки бронирования."
        ),
    )

    hero_image = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name="Фото первого экрана",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    short_description = models.CharField(
        "Краткое описание", max_length=255, blank=True,
        help_text="Одна строка под названием на первом экране и в карточке дома.",
    )
    description = RichTextField("Описание", blank=True, features=BODY_FEATURES)
    use_reference_mosaics = models.BooleanField(
        "Использовать сезонные изображения макета", default=True,
        help_text="Если выключено и свой сезонный набор пуст, берутся фото галереи дома.",
    )

    capacity = models.PositiveSmallIntegerField("Вместимость, чел.", default=2)
    area = models.DecimalField(
        "Площадь, м²", max_digits=6, decimal_places=1, null=True, blank=True
    )
    # «Свободная планировка» в карточке вместимости на макете
    layout_note = models.CharField(
        "Планировка", max_length=80, blank=True,
        help_text="Коротко: «Свободная планировка». Строка в карточке вместимости.",
    )
    highlight = models.CharField(
        "Особенность", max_length=120, blank=True,
        help_text="Коротко: «с камином», «с панорамным окном». Показывается в характеристиках.",
    )
    price_from = models.PositiveIntegerField(
        "Цена от, ₽/сутки", null=True, blank=True,
        help_text="Справочно для витрины: лента цены на карточке дома.",
    )

    # --- Расчёт стоимости в блоке бронирования (п. 4.1.1 макета) ---
    # Считаем на сервере: цену нельзя отдавать на откуп тому, что гость
    # подставит в JS. Сезонные исключения — в HousePriceRule.
    seasonal_plan = models.CharField(
        "Сезонный расчёт", max_length=12, blank=True, default="",
        choices=[("", "Только базовая цена"), ("sauna", "Сауна"), ("fireplace", "Камин")],
        help_text="Для предварительного расчёта на сайте. Цены на конкретные даты ниже имеют приоритет.",
    )
    price_per_night = models.PositiveIntegerField(
        "Цена за ночь, ₽", null=True, blank=True,
        help_text="Базовая цена расчёта. Если пусто — берётся «Цена от».",
    )
    pet_fee = models.PositiveIntegerField(
        "Доплата за питомца, ₽", default=0,
        help_text="Только для подписи у счётчика. Ставки расчёта общие "
                  "для всех домиков и заданы в настройках сайта.",
    )
    max_adults = models.PositiveSmallIntegerField("Максимум взрослых", default=4)
    max_children = models.PositiveSmallIntegerField("Максимум детей", default=4)
    max_pets = models.PositiveSmallIntegerField("Максимум питомцев", default=2)

    amenities = ParentalManyToManyField(
        "core.Amenity", verbose_name="Что входит", blank=True
    )

    sort_order_index = models.PositiveSmallIntegerField(
        "Порядок в списке", default=100
    )

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("hero_image"),
                FieldPanel("short_description"),
                FieldPanel("pms_name"),
            ],
            heading="Первый экран и бронирование",
        ),
        InlinePanel("gallery_images", label="Фото галереи", min_num=0),
        FieldPanel("use_reference_mosaics"),
        InlinePanel(
            "winter_mosaic_images", label="Зимние фото мозаики (ноябрь — февраль)",
            max_num=5, help_text="Загрузите пять разных фото в порядке плиток. До заполнения используется обычная мозаика.",
        ),
        InlinePanel(
            "summer_mosaic_images", label="Фото мозаики (март — октябрь)", max_num=5,
            help_text="Выберите до пяти изображений в порядке плиток.",
        ),
        FieldPanel("description"),
        MultiFieldPanel(
            [
                FieldPanel("capacity"),
                FieldPanel("area"),
                FieldPanel("layout_note"),
                FieldPanel("highlight"),
                FieldPanel("price_from"),
            ],
            heading="Характеристики",
        ),
        InlinePanel("sleeping_places", label="Спальные места", min_num=0),
        MultiFieldPanel(
            [
                FieldPanel("price_per_night"),
                FieldPanel("seasonal_plan"),
                FieldPanel("pet_fee"),
                FieldPanel("max_adults"),
                FieldPanel("max_children"),
                FieldPanel("max_pets"),
            ],
            heading="Расчёт стоимости",
        ),
        InlinePanel("price_rules", label="Сезонные цены", min_num=0),
        FieldPanel("amenities"),
        FieldPanel("sort_order_index"),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("short_description"),
        index.SearchField("description"),
    ]

    parent_page_types = ["houses.HouseIndexPage"]
    subpage_types = []

    class Meta:
        verbose_name = "Страница дома"
        verbose_name_plural = "Страницы домов"

    @property
    def gallery_is_short(self):
        """Не добрана ли галерея до требования п. 4.1.2 ТЗ.

        Публикацию это не блокирует: на этапе разработки фото добираются
        постепенно, и жёсткий запрет мешал бы собирать страницы. Вместо
        запрета при публикации показывается предупреждение, а полный
        список недобранных домов виден в отчёте «Галереи домов».
        Требование остаётся в силе — к приёмке недобор должен быть закрыт.
        """
        if not self.pk:
            return False
        return self.gallery_images.count() < MIN_GALLERY_IMAGES

    @property
    def price_display(self):
        """Цена с разделителем тысяч, как в макете: «8 000», а не «8000».

        Пробел неразрывный: иначе число может разорваться переносом
        строки внутри ленты, а лента узкая.
        """
        if self.price_from is None:
            return ""
        return f"{self.price_from:,}".replace(",", "\u00a0")

    @property
    def gallery_count(self):
        return self.gallery_images.count() if self.pk else 0

    # В макете под фото карточки три точки, то есть листаются три кадра.
    # Больше не берём: карточка на главной — витрина, а не галерея,
    # весь набор лежит на странице дома.
    CARD_SLIDES = 3

    @property
    def card_slides(self):
        """Кадры для карусели в карточке на главной: обложка плюс галерея."""
        if not self.pk:
            return []
        slides = [self.hero_image] if self.hero_image else []
        seen = {image.pk for image in slides if image.pk}
        for item in self.gallery_images.filter(show_on_card=True).select_related("image"):
            image = item.image
            if image and image.pk not in seen:
                slides.append(image)
                seen.add(image.pk)
            if len(slides) >= self.CARD_SLIDES:
                break
        return slides

    # Мозаика на макете — ровно пять кадров: крупный слева и четыре
    # справа, у последнего оверлей «Смотреть». Остальная галерея
    # открывается просмотрщиком.
    MOSAIC_IMAGES = 5
    SEASONAL_MOSAIC_HOUSES = {"domik-1", "domik-2", "domik-3", "domik-4"}

    @property
    def mosaic_images(self):
        """Кадры мозаики страницы: первые пять фото галереи, без повторов.

        Обложка карточки может отличаться от крупного кадра страницы.
        """
        if not self.pk:
            return []
        images = []
        for item in self.gallery_images.all():
            if item.image and item.image not in images:
                images.append(item.image)
            if len(images) >= self.MOSAIC_IMAGES:
                break
        if not images and self.hero_image:
            images.append(self.hero_image)
        return images

    @property
    def amenities_by_group(self):
        """Удобства, сгруппированные по справочнику групп."""
        return self._grouped(self.amenities.select_related("group"))

    @property
    def remaining_gallery_images(self):
        return self.gallery_after_mosaic(self.mosaic_images)

    def gallery_after_mosaic(self, mosaic):
        shown = {image.pk for image in mosaic}
        remaining = []
        for item in self.gallery_images.all():
            if item.image_id not in shown:
                remaining.append(item)
                shown.add(item.image_id)
        return remaining

    @property
    def featured_amenities(self):
        """Плитки-теги блока «Удобства»."""
        return self.amenities.filter(is_featured=True).order_by(
            "featured_order", "name"
        )

    @property
    def equipment_groups(self):
        """Развёрнутое описание: всё, что не попало в плитки."""
        return self._grouped(
            self.amenities.filter(in_list=True).select_related("group")
        )

    # Три колонки по 320 с зазором 72 — раскладка снята с макета
    EQUIPMENT_COLUMNS = 3

    @property
    def equipment_columns(self):
        """Группы, разложенные по колонкам макета.

        Колонку задаёт сама группа: высоты у колонок разные, и отдать
        разбивку браузеру нельзя — он выравнивает их по высоте и
        раскладывает группы не так, как в макете.
        """
        columns = [[] for _ in range(self.EQUIPMENT_COLUMNS)]
        for group, items in self.equipment_groups.items():
            index = min(max(group.column, 1), self.EQUIPMENT_COLUMNS) - 1
            columns[index].append((group, items))
        return columns

    @staticmethod
    def _grouped(queryset):
        groups = {}
        for amenity in queryset:
            if amenity.group_id is None:
                continue
            groups.setdefault(amenity.group, []).append(amenity)
        return groups

    @property
    def pet_fee_note(self):
        """Краткая подпись у счётчика питомцев с минимальной ставкой.

        Ставку берём оттуда же, откуда её берёт расчёт — из настроек
        сайта: подпись и сумма не должны расходиться.
        """
        from houses.booking import rates

        amount = rates().pet_small_fee
        if not amount:
            return ""
        return f"Доплата за питомца от {amount:,} ₽".replace(",", " ")

    @property
    def pet_fee_details(self):
        """Полные ставки для подсказки рядом с краткой подписью."""
        from houses.booking import rates

        price = rates()
        small = price.pet_small_fee
        return (
            f"Разовая доплата за питомца: {small:,} ₽ при росте в холке "
            f"до 45 см; {price.pet_large_fee:,} ₽ при росте выше 45 см."
        ).replace(",", " ")

    @property
    def extra_guest_fee_note(self):
        from houses.booking import rates

        return f"Доплата за человека {rates().extra_guest_fee:,} ₽".replace(",", " ")

    @property
    def extra_guest_fee_details(self):
        from houses.booking import rates

        return f"За каждого платного гостя сверх {rates().guests_included} включённых в цену, за ночь."

    @staticmethod
    def holiday_rate(day):
        md = (day.month, day.day)
        return md >= (12, 30) or md <= (1, 10) or md in {
            (2, 23), (3, 8), (5, 1), (5, 9), (6, 12), (11, 4)
        }

    def nightly_price(self, day):
        """Цена ночи, начинающейся в этот день.

        Сезонное правило перекрывает базовую цену; если правил несколько
        и они пересеклись, берётся заведённое первым — разбирать
        приоритеты редактору не нужно, достаточно порядка в списке.
        """
        # Календарь спрашивает цену каждого дня (77 запросов на странице дома) —
        # правила читаем один раз на экземпляр.
        rules = self.__dict__.get("_price_rules_list")
        if rules is None:
            rules = self.__dict__["_price_rules_list"] = list(self.price_rules.all())
        for rule in rules:
            if rule.date_from <= day <= rule.date_to:
                return rule.price_per_night
        base = self.price_per_night or self.price_from or 0
        if not self.seasonal_plan:
            return base
        sauna = self.seasonal_plan == "sauna"
        md = (day.month, day.day)
        if md >= (12, 30) or md <= (1, 2):
            return 25000 if sauna else 23000
        if md <= (1, 10):
            return 20000 if sauna else 17000
        # Переносы выходных и особые даты задаются в календаре редактором.
        if self.holiday_rate(day):
            return 17000 if sauna else 15000
        if 5 <= day.month <= 9:
            base = 10000 if sauna else 8500
        return base + (0, 0, 0, 0, 1000, 2000, 1000)[day.weekday()]

    @property
    def other_houses(self):
        """Ссылки на 3 других дома — п. 4.1.9 ТЗ."""
        return (
            HousePage.objects.live()
            .exclude(pk=self.pk)
            .select_related("hero_image")
            .order_by("sort_order_index", "title")[:3]
        )

    def get_context(self, request):
        context = super().get_context(request)
        season = "winter" if timezone.localdate().month in (11, 12, 1, 2) else "summer"
        mosaic = []
        if self.pk and season == "winter":
            winter = {
                item.image_id: item.image
                for item in self.winter_mosaic_images.select_related("image").all()
                if item.image_id
            }
            if len(winter) >= self.MOSAIC_IMAGES:
                mosaic = list(winter.values())[:self.MOSAIC_IMAGES]
        elif self.pk:
            summer = {
                item.image_id: item.image
                for item in self.summer_mosaic_images.select_related("image")
                if item.image_id
            }
            mosaic = list(summer.values())[:self.MOSAIC_IMAGES]
        if not mosaic and self.use_reference_mosaics and self.slug in self.SEASONAL_MOSAIC_HOUSES:
            context["house_mosaic_files"] = [
                f"img/house-mosaic/{self.slug}/{season}/{position}.webp"
                for position in range(1, self.MOSAIC_IMAGES + 1)
            ]
            # The winter export for house 3 is flattened, including the last tile's label.
            context["house_mosaic_has_label"] = self.slug == "domik-3" and season == "winter"
        elif not mosaic:
            mosaic = self.mosaic_images
        context["house_mosaic"] = mosaic
        context["house_gallery_rest"] = self.gallery_after_mosaic(mosaic) if self.pk else []
        return context

    @property
    def house_reviews(self):
        """2–3 отзыва о домике — п. 4.1.7 ТЗ."""
        from reviews.models import Review

        return Review.objects.filter(house=self, is_published=True)[:3]


class HouseGalleryImage(Orderable):
    page = ParentalKey(
        HousePage, on_delete=models.CASCADE, related_name="gallery_images"
    )
    image = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name="Фото",
        on_delete=models.CASCADE,
        related_name="+",
    )
    caption = models.CharField(
        "Подпись", max_length=200, blank=True,
        help_text="Используется как alt. Пустая подпись — alt соберётся из названия дома.",
    )

    show_on_card = models.BooleanField(
        "Показывать в карточке домика", default=True,
        help_text="На главной и в «Размещении» после обложки идут первые два разных отмеченных фото. "
                  "Снимок останется на странице домика, даже если снять галочку.",
    )

    panels = [FieldPanel("image"), FieldPanel("caption"), FieldPanel("show_on_card")]

    class Meta(Orderable.Meta):
        verbose_name = "Фото галереи"
        verbose_name_plural = "Фото галереи"

    def __str__(self):
        return self.caption or f"Фото {self.sort_order}"


class HouseWinterMosaicImage(Orderable):
    page = ParentalKey(
        HousePage, on_delete=models.CASCADE, related_name="winter_mosaic_images",
    )
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото", on_delete=models.CASCADE, related_name="+",
    )

    panels = [FieldPanel("image")]


class HouseSummerMosaicImage(Orderable):
    page = ParentalKey(HousePage, on_delete=models.CASCADE, related_name="summer_mosaic_images")
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото", on_delete=models.CASCADE, related_name="+",
    )

    panels = [FieldPanel("image")]


class HouseSleepingPlace(Orderable):
    """Строка карточки «Спальные места» на макете: иконка и название."""

    page = ParentalKey(
        HousePage, on_delete=models.CASCADE, related_name="sleeping_places"
    )
    name = models.CharField("Название", max_length=80)
    icon = models.CharField(
        "Иконка", max_length=32, choices=ICON_CHOICES, blank=True
    )

    panels = [FieldPanel("name"), FieldPanel("icon")]

    class Meta(Orderable.Meta):
        verbose_name = "Спальное место"
        verbose_name_plural = "Спальные места"

    def __str__(self):
        return self.name


class HousePriceRule(Orderable):
    """Сезонная цена: в эти даты ночь стоит иначе, чем обычно."""

    page = ParentalKey(HousePage, on_delete=models.CASCADE, related_name="price_rules")
    date_from = models.DateField("С")
    date_to = models.DateField("По", help_text="Включительно.")
    price_per_night = models.PositiveIntegerField("Цена за ночь, ₽")

    panels = [
        FieldPanel("date_from"),
        FieldPanel("date_to"),
        FieldPanel("price_per_night"),
    ]

    class Meta(Orderable.Meta):
        verbose_name = "Сезонная цена"
        verbose_name_plural = "Сезонные цены"

    def clean(self):
        super().clean()
        if self.date_from and self.date_to and self.date_to < self.date_from:
            raise ValidationError({"date_to": "Дата «по» раньше даты «с»."})

    def __str__(self):
        return f"{self.date_from}—{self.date_to}: {self.price_per_night} ₽"
