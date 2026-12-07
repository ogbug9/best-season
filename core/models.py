from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator
from django.db import models
from django.utils.html import strip_tags
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Orderable, Page
from wagtail.snippets.models import register_snippet
from .content_blocks import AboutContentBlock, DIARY_BLOCKS, LEGAL_BLOCKS
from .events_content import EVENT_CATEGORIES
from .events_blocks import EventsEditorialBlock
from .nearby_blocks import NearbyEditorialBlock
from .detail_blocks import DetailEditorialBlock, PetProfileBlock
from .editorial_forms import ContentPageEditorForm
from .guest_blocks import GroupEditorialBlock, NewsletterEditorialBlock, PartnerEditorialBlock, RuleEditorialBlock
from .guide_blocks import DirectionsEditorialBlock, GalleryEditorialBlock
from .play_blocks import GAME_BLOCKS
from .supplement_blocks import SUPPLEMENT_BLOCKS, StoryBlock
from .territory_blocks import TerritoryEditorialBlock
from .things_blocks import ThingsContentBlock
from .about_quiz import AboutQuizBlock, QUIZ_DEFAULT, about_quiz_payload

# Ограниченный набор форматирования: п. 8 ТЗ — редактор не должен иметь
# возможности сломать вёрстку произвольной разметкой.
BODY_FEATURES = ["bold", "italic", "link", "ul", "ol"]

DEFAULT_YANDEX_REVIEWS_WIDGET = "https://yandex.ru/maps-reviews-widget/3306085141?comments"

# Набор иконок закрыт списком: п. 9.4 ТЗ запрещает иконки вне согласованного набора,
# поэтому редактор выбирает из вариантов, а не вводит произвольное имя.
ICON_CHOICES = [
    ("wifi", "Wi-Fi"),
    ("parking", "Парковка"),
    ("kitchen", "Кухня"),
    ("fridge", "Холодильник"),
    ("stove", "Плита"),
    ("microwave", "Микроволновка"),
    ("kettle", "Чайник"),
    ("dishes", "Посуда"),
    ("shower", "Душ"),
    ("towels", "Полотенца"),
    ("hairdryer", "Фен"),
    ("bed", "Спальное место"),
    ("linen", "Постельное бельё"),
    ("tv", "Телевизор"),
    ("heating", "Отопление"),
    ("conditioner", "Кондиционер"),
    ("fireplace", "Камин"),
    ("terrace", "Терраса"),
    ("bbq", "Мангал"),
    ("gazebo", "Беседка"),
    ("sauna", "Баня"),
    ("pool", "Купель"),
    ("pets", "Можно с животными"),
    ("kids", "Можно с детьми"),
    # Иконки карточек-фактов и блока брони на странице дома
    ("capacity", "Вместимость"),
    ("guest", "Гость"),
    ("calendar", "Календарь"),
    ("camera", "Фотоаппарат"),
    ("area", "Площадь"),
    ("layout", "Планировка"),
    ("sofa_bed", "Диван-кровать"),
    ("bunk_bed", "Двухэтажная кровать"),
    ("moon", "Ночи"),
]


@register_snippet
class AmenityGroup(models.Model):
    """Группа удобств: «Кухня», «Сауна», «Внешняя территория» и т.д.

    Раньше это был закрытый TextChoices на пять значений. В макете
    развёрнутого описания групп восемь, и набор явно продолжит расти —
    держать его в коде значит гонять миграцию ради каждой строчки,
    поэтому группы заведены справочником.
    """

    name = models.CharField("Название", max_length=80, unique=True)
    # Колонка развёрнутого описания. В макете раскладка жёсткая — три
    # колонки по 320 с разной высотой, и автоматическая разбивка её не
    # повторяет: браузер выравнивает колонки по высоте и переносит
    # группы не туда. Поэтому колонку выбирает редактор.
    column = models.PositiveSmallIntegerField(
        "Колонка в развёрнутом описании",
        choices=[(1, "Первая"), (2, "Вторая"), (3, "Третья")],
        default=1,
    )
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)

    panels = [FieldPanel("name"), FieldPanel("column"), FieldPanel("sort_order")]

    class Meta:
        verbose_name = "Группа удобств"
        verbose_name_plural = "Группы удобств"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


@register_snippet
class Amenity(models.Model):
    """Элемент блока «Что входит» (п. 4.1.5 ТЗ).

    Вынесен в справочник, чтобы одни и те же удобства переиспользовались
    на всех домах и редактор не набирал их текстом заново на каждой странице.
    """

    name = models.CharField("Название", max_length=80)
    group = models.ForeignKey(
        AmenityGroup,
        verbose_name="Группа",
        null=True,
        on_delete=models.PROTECT,
        related_name="amenities",
    )
    # Плитки-теги в блоке «Удобства» на странице дома — короткий список
    # главного. Остальное уходит в развёрнутое описание ниже, иначе
    # блок из восьми групп встал бы на первый экран.
    is_featured = models.BooleanField(
        "Показывать плиткой в «Удобствах»",
        default=False,
        help_text="Короткий список главного над развёрнутым описанием.",
    )
    # Флаги независимы: на макете «Телевизор» и «Кондиционер» стоят и
    # плиткой, и в списке, а «Большая терраса» — только плиткой, потому
    # что в списке то же самое названо «Крытая терраса 24 м²».
    in_list = models.BooleanField(
        "Показывать в развёрнутом описании",
        default=True,
        help_text="Снимите, если плитка дублирует пункт списка другим названием.",
    )
    icon = models.CharField("Иконка", max_length=32, choices=ICON_CHOICES, blank=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)
    # Порядок плиток свой: в списке «Умная колонка Алиса» одиннадцатая
    # по Кухне, а плиткой стоит шестой. Одним полем это не выразить.
    featured_order = models.PositiveSmallIntegerField(
        "Порядок среди плиток", default=100
    )

    panels = [
        FieldPanel("name"),
        FieldPanel("group"),
        FieldPanel("is_featured"),
        FieldPanel("featured_order"),
        FieldPanel("in_list"),
        FieldPanel("icon"),
        FieldPanel("sort_order"),
    ]

    class Meta:
        verbose_name = "Удобство"
        verbose_name_plural = "Удобства"
        ordering = ["group__sort_order", "group__name", "sort_order", "name"]

    def __str__(self):
        return f"{self.group} — {self.name}" if self.group_id else self.name


@register_setting
class SiteSettings(BaseSiteSetting):
    """Контакты, реквизиты и юридические тексты для шапки/подвала.

    Реквизиты ИП в футере и версионирование текста согласия — требования
    раздела 11 ТЗ (факт согласия хранится с датой и версией текста).
    """

    phone = models.CharField(
        "Телефон", max_length=32, blank=True, help_text="В формате +79991234567"
    )
    phone_display = models.CharField(
        "Телефон для показа", max_length=32, blank=True, help_text="+7 (999) 123-45-67"
    )
    email = models.EmailField("Email", blank=True)

    work_hours = models.CharField(
        "Часы работы", max_length=64, blank=True, help_text="Например: 10:00 — 22:00"
    )

    telegram_url = models.URLField("Telegram", blank=True)
    # Канал — для подписки; сообщения гости пишут администратору (07.10).
    telegram_chat_url = models.URLField(
        "Telegram для сообщений", blank=True,
        help_text="Чат администратора, например https://t.me/BestSeason_adm. Пусто — используется ссылка Telegram выше.",
    )
    whatsapp_url = models.URLField("WhatsApp", blank=True)
    vk_url = models.URLField("ВКонтакте", blank=True)
    tiktok_url = models.URLField("TikTok", blank=True)
    # Instagram принадлежит Meta, признанной в РФ экстремистской организацией.
    # Рядом со ссылкой обязана стоять сноска — она в подвале выводится
    # автоматически, как только заполнено это поле.
    instagram_url = models.URLField("Instagram", blank=True)

    address = models.CharField("Адрес", max_length=255, blank=True)
    yandex_map_url = models.URLField("Ссылка на Яндекс.Карты", blank=True)
    two_gis_map_url = models.URLField(
        "Ссылка на карту 2ГИС",
        default="https://2gis.ru/ru_tula_oblast_rwop/geo/70000001101888577/37.277633,54.726804",
        blank=True,
    )
    map_coordinates = models.CharField(
        "Координаты для копирования", max_length=48, default="54.726804, 37.277633", blank=True,
    )
    yandex_reviews_widget_url = models.URLField(
        "Виджет отзывов Яндекс Карт",
        default=DEFAULT_YANDEX_REVIEWS_WIDGET,
        blank=True,
        validators=[RegexValidator(
            r"\Ahttps://yandex\.ru/maps-reviews-widget/[0-9]+(?:\?comments)?\Z",
            "Укажите HTTPS-адрес виджета отзывов Яндекс Карт.",
        )],
        help_text="Используется на главной и на странице отзывов. Пустое поле скрывает виджет.",
    )

    @property
    def yandex_reviews_organization_url(self):
        if not self.yandex_reviews_widget_url:
            return ""
        organization_id = urlsplit(self.yandex_reviews_widget_url).path.rsplit("/", 1)[-1]
        if organization_id == "3306085141":
            return "https://yandex.ru/maps/org/luchshiy_sezon/3306085141/"
        return f"https://yandex.ru/maps/org/{organization_id}/"

    @property
    def yandex_reviews_public_url(self):
        organization_url = self.yandex_reviews_organization_url
        return f"{organization_url}reviews/" if organization_url else ""

    # Компактный блок «Как добраться» на странице дома — п. 4.1.6 ТЗ.
    # Текст общий для всех домов: маршрут до глэмпинга от выбора домика
    # не зависит, дублировать его на четырёх страницах смысла нет.
    directions_short = models.TextField(
        "Как добраться — краткий текст",
        blank=True,
        help_text=(
            "2–3 строки для компактного блока на странице дома. "
            "Полный маршрут — на отдельной странице «Как добраться»."
        ),
    )
    directions_page = models.ForeignKey(
        "wagtailcore.Page",
        verbose_name="Страница «Как добраться»",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Куда ведёт ссылка «Подробный маршрут» из блока на странице дома.",
    )

    legal_name = models.CharField("Наименование ИП", max_length=255, blank=True)
    inn = models.CharField("ИНН", max_length=16, blank=True)
    ogrnip = models.CharField("ОГРНИП", max_length=24, blank=True)
    legal_address = models.CharField("Юридический адрес", max_length=255, blank=True)

    consent_version = models.CharField(
        "Версия текста согласия",
        max_length=16,
        default="1.0",
        help_text="Меняется при правке текста согласия. Сохраняется вместе с каждой заявкой.",
    )
    consent_text = RichTextField(
        "Текст согласия на обработку ПД",
        blank=True,
        features=["bold", "italic", "link"],
    )
    cookie_text = models.TextField("Текст cookie-баннера", blank=True)
    personal_data_page = models.ForeignKey(
        Page, verbose_name="Согласие на обработку данных", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    privacy_page = models.ForeignKey(
        Page, verbose_name="Политика конфиденциальности", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    cookies_page = models.ForeignKey(
        Page, verbose_name="Политика cookie", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    marketing_page = models.ForeignKey(
        Page, verbose_name="Согласие на рассылку", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    # Виджет Контур.Отеля — раздел 5 ТЗ.
    #
    # hotelId держим здесь, а не только в переменных окружения, намеренно:
    # это не секрет (он и так уходит в браузер каждому посетителю), зато
    # правка в админке применяется сразу, без пересборки контейнера. Когда
    # заказчик пришлёт идентификатор, бронирование включится за минуту.
    kontur_hotel_id = models.CharField(
        "hotelId Контур.Отеля",
        max_length=64,
        blank=True,
        help_text=(
            "Идентификатор из личного кабинета Контур.Отеля. "
            "Пока поле пустое, все кнопки бронирования показывают резервную "
            "форму заявки — сайт остаётся рабочим."
        ),
    )
    booking_lead_text = models.TextField(
        "Подводящий текст над виджетом",
        blank=True,
        default=(
            "Выберите даты и количество гостей — система покажет свободные домики "
            "и стоимость. Бронь подтверждается после предоплаты."
        ),
        help_text="2–3 строки, объясняющие, что произойдёт дальше (п. 5.4.3 ТЗ).",
    )
    # Подписи под счётчиками гостей на странице дома. Условия размещения
    # одинаковы для всех домиков, поэтому живут в настройках сайта,
    # а не повторяются в каждой странице.
    guests_adults_note = models.CharField(
        "Подпись у счётчика «Взрослые»", max_length=120, blank=True,
        default="Возраст от 7 лет",
    )
    guests_children_note = models.CharField(
        "Подпись у счётчика «Дети»", max_length=120, blank=True,
        default="Бесплатно до 7 лет",
    )
    # --- Надбавки к цене домика (п. 30 правок 09.09) ---
    # Базовая цена своя у каждого домика, а надбавки одинаковые везде,
    # поэтому живут здесь, а не повторяются на четырёх страницах.
    guests_included = models.PositiveSmallIntegerField(
        "Гостей в базовой цене", default=2,
        help_text="Сколько платных гостей входит в цену домика без доплаты.",
    )
    extra_guest_fee = models.PositiveIntegerField(
        "Доплата за гостя сверх базы, ₽/сутки", default=1000,
        help_text="За каждого платного гостя сверх «Гостей в базовой цене».",
    )
    pet_small_fee = models.PositiveIntegerField(
        "Разовая доплата за питомца до 45 см, ₽", default=1000,
    )
    pet_large_fee = models.PositiveIntegerField(
        "Разовая доплата за питомца выше 45 см, ₽", default=1500,
    )
    child_free_max_age = models.PositiveSmallIntegerField(
        "Дети бесплатно до возраста включительно", default=7,
        help_text="Ребёнок этого возраста и младше не оплачивается. "
                  "Старше — считается обычным гостем.",
    )
    yandex_metrika_id = models.CharField(
        "Номер счётчика Яндекс.Метрики",
        max_length=16,
        blank=True,
        help_text="Только цифры. Пока пусто — цели бронирования не отправляются.",
    )

    form_reply_time = models.CharField(
        "Срок ответа на заявку", max_length=160, blank=True,
        help_text="например: в течение 30 минут с 9:00 до 21:00",
    )
    booking_show_hourly = models.BooleanField(
        "Показывать баню и беседки в окне бронирования", default=True,
    )
    booking_show_search_fields = models.BooleanField(
        "Показывать даты и гостей над кнопкой бронирования", default=False,
        help_text="Главная и «Размещение». Выбор в самом виджете остаётся доступным.",
    )

    @property
    def kontur_is_configured(self):
        return bool(self.kontur_hotel_id.strip())

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("phone"),
                FieldPanel("phone_display"),
                FieldPanel("email"),
                FieldPanel("work_hours"),
                FieldPanel("form_reply_time"),
            ],
            heading="Контакты",
        ),
        MultiFieldPanel(
            [
                FieldPanel("telegram_url"),
                FieldPanel("telegram_chat_url"),
                FieldPanel("whatsapp_url"),
                FieldPanel("vk_url"),
                FieldPanel("tiktok_url"),
                FieldPanel("instagram_url"),
            ],
            heading="Мессенджеры и соцсети",
        ),
        MultiFieldPanel(
            [
                FieldPanel("address"),
                FieldPanel("yandex_map_url"),
                FieldPanel("two_gis_map_url"),
                FieldPanel("map_coordinates"),
                FieldPanel("yandex_reviews_widget_url"),
                FieldPanel("directions_short"),
                FieldPanel("directions_page"),
            ],
            heading="Адрес и маршрут",
        ),
        MultiFieldPanel(
            [
                FieldPanel("legal_name"),
                FieldPanel("inn"),
                FieldPanel("ogrnip"),
                FieldPanel("legal_address"),
            ],
            heading="Реквизиты для подвала",
        ),
        MultiFieldPanel(
            [
                FieldPanel("consent_version"),
                FieldPanel("consent_text"),
                FieldPanel("cookie_text"),
                FieldPanel("personal_data_page"),
                FieldPanel("privacy_page"),
                FieldPanel("cookies_page"),
                FieldPanel("marketing_page"),
            ],
            heading="Юридические тексты",
        ),
        MultiFieldPanel(
            [
                FieldPanel("kontur_hotel_id"),
                FieldPanel("booking_lead_text"),
                FieldPanel("booking_show_hourly"),
                FieldPanel("booking_show_search_fields"),
                FieldPanel("guests_adults_note"),
                FieldPanel("guests_children_note"),
                FieldPanel("guests_included"),
                FieldPanel("extra_guest_fee"),
                FieldPanel("pet_small_fee"),
                FieldPanel("pet_large_fee"),
                FieldPanel("child_free_max_age"),
                FieldPanel("yandex_metrika_id"),
            ],
            heading="Бронирование и аналитика",
        ),
    ]

    class Meta:
        verbose_name = "Настройки сайта"


@register_setting(icon="mail")
class ContactSettings(SiteSettings):
    """Только контакты, соцсети, адрес и маршрут — для роли «Редактор».

    Прокси на ту же таблицу: данные одни, а права раздельные. П. 8.1 ТЗ
    требует, чтобы контакты правились без разработчика, а п. 3.4 закрывает
    от редактора hotelId, Метрику, реквизиты и юридические тексты — они
    остаются только в «Настройках сайта».
    """

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("phone"),
                FieldPanel("phone_display"),
                FieldPanel("email"),
                FieldPanel("work_hours"),
                FieldPanel("form_reply_time"),
            ],
            heading="Контакты",
        ),
        MultiFieldPanel(
            [
                FieldPanel("telegram_url"),
                FieldPanel("telegram_chat_url"),
                FieldPanel("whatsapp_url"),
                FieldPanel("vk_url"),
                FieldPanel("tiktok_url"),
                FieldPanel("instagram_url"),
            ],
            heading="Мессенджеры и соцсети",
        ),
        MultiFieldPanel(
            [
                FieldPanel("address"),
                FieldPanel("yandex_map_url"),
                FieldPanel("two_gis_map_url"),
                FieldPanel("map_coordinates"),
                FieldPanel("yandex_reviews_widget_url"),
                FieldPanel("directions_short"),
                FieldPanel("directions_page"),
            ],
            heading="Адрес и маршрут",
        ),
    ]

    class Meta:
        proxy = True
        verbose_name = "Контакты и соцсети"
        verbose_name_plural = "Контакты и соцсети"


class FooterSection(models.TextChoices):
    STAY = "stay", "Размещение"
    TERRITORY = "territory", "Территория"
    ABOUT = "about", "О нас"
    DOCUMENTS = "documents", "Документы"


@register_setting(icon="list-ul")
class FooterNavigation(BaseSiteSetting, ClusterableModel):
    use_custom_links = models.BooleanField(
        "Использовать этот список",
        default=False,
        help_text="Если выключено, показывается стандартный набор ссылок.",
    )

    panels = [
        FieldPanel("use_custom_links"),
        InlinePanel("links", label="Ссылки подвала"),
    ]

    class Meta:
        verbose_name = "Ссылки подвала"


class FooterNavigationLink(Orderable):
    navigation = ParentalKey(
        FooterNavigation, on_delete=models.CASCADE, related_name="links"
    )
    section = models.CharField("Колонка", max_length=16, choices=FooterSection.choices)
    label = models.CharField("Подпись", max_length=255, blank=True)
    page = models.ForeignKey(
        Page, verbose_name="Страница", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    external_url = models.URLField(
        "Внешняя ссылка", blank=True, validators=[URLValidator(schemes=["http", "https"])],
    )
    opens_booking = models.BooleanField("Открывает бронирование", default=False)
    is_visible = models.BooleanField("Показывать", default=True)

    panels = [
        FieldPanel("section"), FieldPanel("label"), FieldPanel("page"),
        FieldPanel("external_url"), FieldPanel("opens_booking"), FieldPanel("is_visible"),
    ]

    def clean(self):
        super().clean()
        destinations = (self.page_id, self.external_url, self.opens_booking)
        if sum(bool(value) for value in destinations) > 1 or (
            self.is_visible and not any(destinations)
        ):
            raise ValidationError("Выберите одну страницу, внешнюю ссылку или бронирование.")
        if self.opens_booking and self.section == FooterSection.DOCUMENTS:
            raise ValidationError({"opens_booking": "В колонке документов доступны только ссылки."})
        if (self.external_url or self.opens_booking) and not self.label:
            raise ValidationError({"label": "Введите подпись ссылки или кнопки."})


@register_snippet
class HeaderMenuItem(models.Model):
    class Visibility(models.TextChoices):
        INHERIT = "inherit", "По настройкам страницы"
        SHOW = "show", "Показывать"
        HIDE = "hide", "Скрыть"

    page = models.OneToOneField(Page, verbose_name="Страница", on_delete=models.CASCADE)
    label = models.CharField(
        "Подпись в меню", max_length=255, blank=True,
        help_text="Пустое поле использует заголовок страницы. Порядок берётся из дерева страниц.",
    )
    desktop = models.CharField(
        "На компьютере", max_length=8, choices=Visibility.choices, default=Visibility.INHERIT,
    )
    mobile = models.CharField(
        "На телефоне", max_length=8, choices=Visibility.choices, default=Visibility.INHERIT,
    )

    panels = [
        FieldPanel("page"), FieldPanel("label"), FieldPanel("desktop"), FieldPanel("mobile"),
    ]

    class Meta:
        verbose_name = "Пункт шапки"
        verbose_name_plural = "Пункты шапки"

    def __str__(self):
        return self.label or self.page.title


@register_snippet
class TerritoryItem(models.Model):
    """Плитка блока «Наша территория».

    Отдельным справочником, а не полями на главной: по макету этот же
    набор идёт и на отдельную страницу «Территория», а редактор не
    должен заводить одно и то же дважды.
    """

    title = models.CharField("Название", max_length=120)
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )
    description = models.CharField("Краткое описание", max_length=255, blank=True)
    link_url = models.URLField(
        "Ссылка «Подробнее»", blank=True,
        help_text="Адрес страницы карточки. Пусто — кнопка не показывается.",
    )
    detail_page = models.ForeignKey(
        Page, verbose_name="Страница карточки", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    linked_service = models.ForeignKey(
        "services.Service", verbose_name="Услуга и цена", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    reference_name = models.CharField(max_length=120, blank=True, editable=False)
    show_on_home = models.BooleanField("Показывать на главной", default=True)
    show_on_territory = models.BooleanField("Показывать на странице «Территория»", default=True)
    territory_order = models.PositiveSmallIntegerField("Порядок на странице «Территория»", null=True, blank=True)
    show_details_button = models.BooleanField("Показывать кнопку карточки", default=True)
    is_large = models.BooleanField(
        "Крупная плитка", default=False,
        help_text="Не используется в блоке «Наша территория»: по замерам "
                  "макета все плитки там строго квадратные, 295×295.",
    )
    spacer_before = models.BooleanField(
        "Пустая ячейка перед этим блоком", default=False,
        help_text="В макете мозаика намеренно разрежена — две ячейки "
                  "оставлены пустыми. Отметьте, чтобы сдвинуть этот блок "
                  "на одну ячейку вправо.",
    )
    GROUPS = [
        ("active", "Активный отдых"),
        ("kids", "С детьми"),
        ("warm", "Тепло и пар"),
        ("events", "События"),
        ("water", "Вода и события"),  # legacy CMS value; public filter uses separate categories
    ]
    group = models.CharField("Группа на странице «Территория»", max_length=8, choices=GROUPS, blank=True)
    is_published = models.BooleanField("Показывать на сайте", default=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)

    panels = [
        FieldPanel("title"),
        FieldPanel("image"),
        FieldPanel("description"),
        FieldPanel("link_url"),
        FieldPanel("detail_page"),
        FieldPanel("linked_service"),
        FieldPanel("show_details_button"),
        FieldPanel("group"),
        FieldPanel("spacer_before"),
        FieldPanel("is_published"),
        FieldPanel("show_on_home"),
        FieldPanel("show_on_territory"),
        FieldPanel("territory_order"),
        FieldPanel("sort_order"),
    ]

    class Meta:
        verbose_name = "Плитка территории"
        verbose_name_plural = "Наша территория"
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title

    @property
    def design_name(self):
        return self.reference_name or self.title

    def details_link(self, request, fallback=""):
        if not self.show_details_button:
            return ""
        if self.link_url:
            return self.link_url
        if self.detail_page_id:
            return self.detail_page.get_url(request) if self.detail_page.live else ""
        return fallback


@register_snippet
class NearbyPlace(models.Model):
    """Карточка блока «Интересное рядом».

    В макете их три, с номерами 01/02/03. Номер считается по порядку
    вывода, вручную его никто не проставляет — иначе при удалении
    средней карточки нумерация поедет.
    """

    title = models.CharField("Название", max_length=120)
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )
    description = models.TextField("Описание", blank=True)
    link_url = models.URLField(
        "Ссылка «Подробнее»", blank=True,
        help_text="Внешний адрес: сайт музея, статья. Пусто — кнопки не будет.",
    )
    # Страница «Интересное рядом» (docs/dop-stranicy/12-interesnoe-ryadom.md);
    # на главной эти поля не выводятся.
    SEASONS = [("spring", "Весна"), ("summer", "Лето"), ("autumn", "Осень"), ("winter", "Зима")]
    distance_label = models.CharField("Расстояние", max_length=40, blank=True, help_text="Например: 3 км или ≈30 мин на машине.")
    seasons = models.CharField(
        "Сезоны", max_length=40, blank=True,
        help_text="Через пробел: spring summer autumn winter. Пусто — круглый год.",
    )
    tags = models.CharField("Метки", max_length=120, blank=True, help_text="Через запятую, например: с детьми.")
    route_url = models.URLField("Маршрут", blank=True, help_text="Пусто — маршрут в Яндекс Картах строится по названию.")
    is_published = models.BooleanField("Показывать на сайте", default=True)
    show_on_home = models.BooleanField("Показывать на главной", default=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)

    panels = [
        FieldPanel("title"),
        FieldPanel("image"),
        FieldPanel("description"),
        FieldPanel("link_url"),
        MultiFieldPanel([FieldPanel("distance_label"), FieldPanel("seasons"), FieldPanel("tags"), FieldPanel("route_url")],
                        heading="Страница «Интересное рядом»"),
        FieldPanel("is_published"),
        FieldPanel("show_on_home"),
        FieldPanel("sort_order"),
    ]

    @property
    def season_codes(self):
        codes = [code for code in self.seasons.split() if code in dict(self.SEASONS)]
        return codes or [code for code, _ in self.SEASONS]

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]

    @property
    def route_link(self):
        from urllib.parse import quote
        return self.route_url or f"https://yandex.ru/maps/?rtext=~{quote(self.title)}"

    class Meta:
        verbose_name = "Место рядом"
        verbose_name_plural = "Интересное рядом"
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


@register_snippet
class FaqItem(models.Model):
    """Вопрос-ответ.

    По макету аккордеон стоит и на главной, и на отдельной странице FAQ,
    поэтому справочник общий. На главной показываются отмеченные галочкой.
    """

    question = models.CharField("Вопрос", max_length=255)
    TOPICS = [
        ("booking", "Бронь и оплата"),
        ("checkin", "Заезд"),
        ("houses", "Домики"),
        ("pets", "Животные"),
        ("road", "Дорога"),
        ("promo", "Акции"),
    ]
    topic = models.CharField("Тема", max_length=16, choices=TOPICS, blank=True,
                             help_text="Чип-фильтр на странице «Ответы на вопросы».")
    answer = RichTextField(
        "Ответ", features=["bold", "italic", "link", "ul", "ol"]
    )
    show_on_home = models.BooleanField(
        "Показывать на главной", default=True,
    )
    is_published = models.BooleanField("Показывать на сайте", default=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)

    panels = [
        FieldPanel("question"),
        FieldPanel("answer"),
        FieldPanel("topic"),
        FieldPanel("show_on_home"),
        FieldPanel("is_published"),
        FieldPanel("sort_order"),
    ]

    class Meta:
        verbose_name = "Вопрос и ответ"
        verbose_name_plural = "Ответы на вопросы"
        ordering = ["sort_order", "question"]

    def __str__(self):
        return self.question


def _consent_page(request=None):
    from core.context_processors import _legal_pages

    return _legal_pages(request).get("personal_data")


# =========================================================================
# Страницы второй очереди вёрстки (Фаза 6)
#
# Все типы страниц описаны структурными полями, а не свободным StreamField:
# по п. 8 ТЗ редактор физически не должен уметь сломать вёрстку. Он правит
# содержимое, а порядок и оформление блоков задаёт шаблон.
# =========================================================================


class ArchivePhotoImport(models.Model):
    """Последняя импортированная версия; позволяет сохранять замену редактора."""
    source_key = models.CharField(max_length=500, unique=True)
    sha256 = models.CharField(max_length=64)
    image = models.ForeignKey('wagtailimages.Image', null=True, on_delete=models.SET_NULL, related_name='+')


@register_snippet
class Event(models.Model):
    """Событие для страницы «Мероприятия» (docs/dop-stranicy/18).

    Ближайшие показываются лентой с записью, прошедшие сами уходят в
    «Как это было» на следующий день после окончания.
    """

    title = models.CharField("Название", max_length=120)
    date = models.DateField("Дата")
    end_date = models.DateField("Дата окончания", null=True, blank=True, help_text="Для событий на несколько дней.")
    time_label = models.CharField("Время", max_length=40, blank=True, help_text="Например: 13:00 или весь день.")
    description = models.TextField("Описание", blank=True)
    price = models.PositiveIntegerField("Цена, ₽", null=True, blank=True, help_text="Пусто — «стоимость по запросу».")
    places = models.PositiveSmallIntegerField("Мест", null=True, blank=True)
    image = models.ForeignKey("wagtailimages.Image", verbose_name="Фото", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="+")
    banner_photo = models.CharField("Фото из макета", max_length=24, blank=True,
                                    choices=[("new-year", "Зимний домик")])
    highlights = models.CharField("Условия на плашке", max_length=240, blank=True)
    show_on_home = models.BooleanField("Показывать баннер на главной", default=False)
    is_published = models.BooleanField("Показывать на сайте", default=True)

    panels = [
        FieldPanel("title"), FieldPanel("date"), FieldPanel("end_date"), FieldPanel("time_label"),
        FieldPanel("description"), FieldPanel("price"), FieldPanel("places"), FieldPanel("image"),
        FieldPanel("banner_photo"), FieldPanel("highlights"), FieldPanel("show_on_home"), FieldPanel("is_published"),
    ]

    class Meta:
        ordering = ["date"]
        verbose_name = "Событие"
        verbose_name_plural = "Мероприятия"

    def __str__(self):
        return f"{self.title} ({self.date:%d.%m.%Y})"

    @property
    def last_day(self):
        return self.end_date or self.date

    @classmethod
    def upcoming(cls, today):
        return cls.objects.filter(is_published=True).filter(
            models.Q(end_date__gte=today) | models.Q(end_date__isnull=True, date__gte=today)
        ).select_related("image")


@register_snippet
class EventArchive(models.Model):
    category = models.CharField("Раздел", max_length=16, choices=[*EVENT_CATEGORIES, ("all", "Все")], unique=True)
    tab_label = models.CharField("Название вкладки", max_length=120, blank=True)
    is_visible = models.BooleanField("Показывать вкладку", default=True)
    sort_order = models.IntegerField(
        "Порядок вкладки", null=True, blank=True,
        help_text="Пустое поле сохраняет исходное место вкладки.",
    )
    title = models.CharField("Заголовок", max_length=120, blank=True)
    description = models.TextField("Текст", blank=True)
    photo_1 = models.ForeignKey("wagtailimages.Image", verbose_name="Фото 1", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="+")
    photo_2 = models.ForeignKey("wagtailimages.Image", verbose_name="Фото 2", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="+")
    photo_3 = models.ForeignKey("wagtailimages.Image", verbose_name="Фото 3", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="+")

    panels = [
        FieldPanel("category"), FieldPanel("tab_label"), FieldPanel("is_visible"),
        FieldPanel("sort_order"), FieldPanel("title"), FieldPanel("description"),
        FieldPanel("photo_1"), FieldPanel("photo_2"), FieldPanel("photo_3"),
    ]

    class Meta:
        verbose_name = "Альбом мероприятий"
        verbose_name_plural = "Альбомы мероприятий"

    def __str__(self):
        return self.get_category_display()


@register_snippet
class EventArchiveEntry(models.Model):
    section = models.CharField("Вкладка", max_length=16, choices=EVENT_CATEGORIES, blank=True)
    event = models.ForeignKey(
        Event, verbose_name="Событие из календаря", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    title = models.CharField("Подпись карточки", max_length=120, blank=True)
    description = models.TextField("Описание", blank=True)
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото карточки", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    territory_item = models.ForeignKey(
        TerritoryItem, verbose_name="Взять фото из карточки территории", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    is_visible = models.BooleanField("Показывать", default=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)

    panels = [
        FieldPanel("section"), FieldPanel("event"), FieldPanel("title"), FieldPanel("description"),
        FieldPanel("image"), FieldPanel("territory_item"), FieldPanel("is_visible"), FieldPanel("sort_order"),
    ]

    class Meta:
        verbose_name = "Карточка архива мероприятий"
        verbose_name_plural = "Карточки архива мероприятий"
        ordering = ["sort_order", "pk"]

    def __str__(self):
        return self.title or (self.event.title if self.event_id else str(self.pk))

    def clean(self):
        super().clean()
        if not self.event_id and not self.title:
            raise ValidationError({"title": "Введите подпись или выберите мероприятие."})


@register_snippet
class VideoClip(models.Model):
    """Ролик для места под видео (docs/dop-stranicy/01-komponenty.md, K3).

    Пока ролика нет, на месте стоит заглушка. Загрузите файл MP4 в
    «Документы», выберите его здесь и место — заглушка сменится сама:
    обложка остаётся, видео грузится только по нажатию.
    """

    SLOTS = [
        ("about-hero", "О нас: первый экран"),
        ("about-hero-mobile", "О нас: первый экран на телефоне"),
        ("territory-walk", "Территория: прогулка по глэмпингу"),
        ("directions-road", "Как добраться: последний километр и въезд"),
        ("gallery-morning-1", "Галерея: «Утреннее» 1"),
        ("gallery-morning-2", "Галерея: «Утреннее» 2"),
        ("gallery-morning-3", "Галерея: «Утреннее» 3"),
        ("group-evening", "Выезды компаний: вечер в полном составе"),
        ("scenario-day", "Чем заняться: один день в «Лучшем сезоне»"),
        *((f"events-{key}", f"Мероприятия: {label}") for key, label in [*EVENT_CATEGORIES, ("all", "Все")]),
    ]
    slot = models.CharField("Место на сайте", max_length=32, choices=SLOTS, unique=True)
    file = models.ForeignKey("wagtaildocs.Document", verbose_name="Файл видео (MP4)", on_delete=models.PROTECT, related_name="+")
    poster = models.ForeignKey("wagtailimages.Image", verbose_name="Обложка", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="+")
    title = models.CharField("Подпись", max_length=120, blank=True)
    is_published = models.BooleanField("Показывать на сайте", default=True)

    panels = [FieldPanel("slot"), FieldPanel("file"), FieldPanel("poster"), FieldPanel("title"), FieldPanel("is_published")]

    class Meta:
        verbose_name = "Видео"
        verbose_name_plural = "Видео на сайте"

    def __str__(self):
        return self.get_slot_display()


class ChannelPost(models.Model):
    """Превью последних постов канала Telegram для «Рассылки» (docs/dop-stranicy/20).

    Заполняется командой fetch_telegram_preview из публичной страницы t.me/s/…;
    вручную не редактируется.
    """

    url = models.URLField(unique=True)
    published_at = models.DateTimeField()
    text = models.TextField(blank=True)
    image_url = models.URLField(blank=True, max_length=500)

    class Meta:
        ordering = ["-published_at"]
        verbose_name = "Пост канала"
        verbose_name_plural = "Посты канала"

    def __str__(self):
        return self.url

    @property
    def first_line(self):
        line = next((part.strip() for part in self.text.splitlines() if part.strip()), "")
        return line if len(line) <= 140 else line[:139].rstrip() + "…"

    @property
    def local_image_url(self):
        """Только фото, сохранённое у нас: ссылки CDN Telegram через несколько дней битые."""
        from django.conf import settings

        return self.image_url if self.image_url.startswith(settings.MEDIA_URL) else ""


class InterfaceText(models.Model):
    key = models.CharField(max_length=120, unique=True, editable=False)
    label = models.CharField('Где используется', max_length=255, editable=False)
    text = models.TextField('Текст (без HTML и стилей)', blank=True)
    panels = [FieldPanel('text')]

    class Meta:
        verbose_name = 'Подпись интерфейса'
        verbose_name_plural = 'Подписи интерфейса'
        ordering = ['label']

    def __str__(self):
        return self.label


register_snippet(InterfaceText, viewset="core.snippet_views.InterfaceTextViewSet")


@register_snippet
class PageGame(models.Model):
    scope_key = models.SlugField(max_length=80, editable=False)
    game_key = models.SlugField(max_length=80, editable=False)
    game_type = models.CharField(max_length=16, editable=False)
    title = models.TextField("Заголовок")
    lead = models.TextField("Подводка", blank=True)
    is_visible = models.BooleanField("Показывать", default=True)
    content = StreamField(GAME_BLOCKS, blank=True, max_num=1, use_json_field=True, verbose_name="Данные игры")

    panels = [
        FieldPanel("title"), FieldPanel("lead"), FieldPanel("is_visible"), FieldPanel("content"),
    ]

    class Meta:
        verbose_name = "Интерактивный блок"
        verbose_name_plural = "Интерактивные блоки"
        ordering = ["scope_key", "title"]
        constraints = [models.UniqueConstraint(
            fields=["scope_key", "game_key", "game_type"], name="unique_page_game_location",
        )]

    def __str__(self):
        return f"{self.scope_key} · {self.title}"

    def clean(self):
        super().clean()
        if self.game_type == "teams":
            if self.content:
                raise ValidationError({"content": "Разделение на команды использует только заголовок и подводку."})
        elif not self.content or self.content[0].block_type != self.game_type:
            raise ValidationError({"content": "Сохраните исходный тип интерактивного блока."})


@register_snippet
class PageSupplement(models.Model):
    scope_key = models.SlugField(max_length=80, unique=True, editable=False)
    page = models.ForeignKey(
        Page, verbose_name="Страница", null=True, on_delete=models.SET_NULL, related_name="+",
        editable=False,
    )
    top_sections = StreamField(SUPPLEMENT_BLOCKS, blank=True, use_json_field=True, verbose_name="Блоки до рассказа")
    stories = StreamField(
        [("story", StoryBlock(label="Рассказ"))], blank=True, use_json_field=True, verbose_name="Рассказы",
    )
    after_sections = StreamField(SUPPLEMENT_BLOCKS, blank=True, use_json_field=True, verbose_name="Блоки после рассказа")

    panels = [FieldPanel("top_sections"), FieldPanel("stories"), FieldPanel("after_sections")]

    class Meta:
        verbose_name = "Дополнительные материалы страницы"
        verbose_name_plural = "Дополнительные материалы страниц"
        ordering = ["scope_key"]

    def __str__(self):
        return self.page.title if self.page_id else self.scope_key


def image_titled(title):
    """Изображение из библиотеки по точному названию; None, если его нет."""
    from wagtail.images import get_image_model
    return get_image_model().objects.filter(title=title).first()


def home_hero_image():
    """Первый кадр первого экрана главной — временный фон «О нас» и заглушек (06.10)."""
    from home.models import HomeSlide
    slide = (HomeSlide.objects.filter(page__live=True, image__isnull=False)
             .select_related("image").order_by("page_id", "sort_order").first())
    return slide.image if slide else None


class InProgressMixin(models.Model):
    """Плашка «Раздел дополняется»: страница живая, но ещё растёт.

    Пока галочка стоит, гость видит плашку со ссылками на мессенджеры,
    а поисковики не индексируют страницу (docs/dop-stranicy/01-komponenty.md, K1).
    """

    in_progress = models.BooleanField(
        "Раздел дополняется", default=False,
        help_text="Показать плашку «Раздел дополняется» и закрыть страницу от поисковиков, пока она не готова.",
    )

    settings_panels = Page.settings_panels + [FieldPanel("in_progress")]

    class Meta:
        abstract = True


class ContentPage(InProgressMixin, Page):
    """Простая текстовая страница: «О нас», правовые, «Цены и условия»,
    «Партнёрам». Всё, что не требует особой структуры."""

    intro = models.CharField("Короткое вступление", max_length=255, blank=True)
    base_form_class = ContentPageEditorForm
    hero_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото в шапке страницы",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )
    body = RichTextField("Текст", blank=True, features=BODY_FEATURES)
    legal_body = StreamField(LEGAL_BLOCKS,
                             blank=True, use_json_field=True, verbose_name='Полный текст документа')
    legal_source_sha256 = models.CharField(max_length=64, blank=True, editable=False)
    legal_pdf = models.ForeignKey(
        "wagtaildocs.Document", verbose_name="PDF для скачивания", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    about_content = StreamField(
        [('content', AboutContentBlock())],
        blank=True, max_num=1, use_json_field=True, verbose_name='Содержимое «О нас»',
    )
    about_initialized = models.BooleanField(default=False, editable=False)
    about_show_hero_video = models.BooleanField("О нас: показывать ролик первого экрана", default=True)
    about_quiz = StreamField(
        [("quiz", AboutQuizBlock(label="Викторина"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Викторина «О нас»",
    )
    things_content = StreamField(
        [("things", ThingsContentBlock(label="Чем заняться"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Разделы «Чем заняться»",
    )
    events_editorial = StreamField(
        [("events", EventsEditorialBlock(label="Мероприятия"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Разделы мероприятий",
    )
    detail_editorial = StreamField(
        [("details", DetailEditorialBlock(label="Детальная страница"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Содержимое детальной страницы",
    )
    pet_profile = StreamField(
        [("profile", PetProfileBlock(label="Профиль питомца"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Профиль питомца",
    )
    guest_editorial = StreamField(
        [("group", GroupEditorialBlock(label="Выезды компаний")),
         ("partner", PartnerEditorialBlock(label="Партнёрам")),
         ("rules", RuleEditorialBlock(label="Правила бронирования")),
         ("newsletter", NewsletterEditorialBlock(label="Рассылка"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Содержимое раздела",
    )
    show_booking_cta = models.BooleanField(
        "Показывать кнопку бронирования внизу", default=True,
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("hero_image"),
        FieldPanel("body"),
        FieldPanel("legal_body", permission="core.change_sitesettings"),
        FieldPanel("legal_pdf", permission="core.change_sitesettings"),
        FieldPanel("about_content"),
        FieldPanel("about_show_hero_video"),
        FieldPanel("about_quiz"),
        FieldPanel("things_content"),
        FieldPanel("events_editorial"),
        FieldPanel("detail_editorial"),
        FieldPanel("pet_profile"),
        FieldPanel("guest_editorial"),
        FieldPanel("show_booking_cta"),
    ]

    def get_sitemap_urls(self, request=None):
        if self.slug == "razvlecheniya":
            return []
        return super().get_sitemap_urls(request=request)

    def get_template(self, request, *args, **kwargs):
        from core.dop_pages import TEMPLATES

        if self.slug == "o-nas":
            return "core/about_page.html"
        if self.slug in TEMPLATES:
            return TEMPLATES[self.slug]
        return super().get_template(request, *args, **kwargs)

    @property
    def awaiting_copy(self):
        """Текста ещё нет: пусто или служебная пометка из сида — показываем заглушку."""
        from core.dop_pages import TEMPLATES

        if self.slug == "o-nas" or self.slug in TEMPLATES or self.legal_body or self.about_content:
            return False
        text = " ".join(strip_tags(str(self.body or "")).split())
        return not text or "Текст ожидается от заказчика" in text

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        if self.awaiting_copy:
            context["placeholder_image"] = home_hero_image()
        from core.dop_pages import context_for

        context.update(context_for(self, request))
        if self.slug == "o-nas":
            if self.about_content:
                context['about'] = self.about_content[0].value
                context.update(about_pillars=context['about']['pillars'], about_values=context['about']['values'],
                               about_pets=[row for row in context['about']['pets'] if row["show"]],
                               about_diary=[row for row in context['about']['diary'] if row["show"]])
            quiz = self.about_quiz[0].value if self.about_quiz else QUIZ_DEFAULT
            context["about_quiz"] = quiz
            context["about_quiz_data"] = about_quiz_payload(quiz)
            # 06.10: пока нет ролика, первый экран берёт первый кадр первого экрана главной.
            context["about_hero_image"] = home_hero_image()
            from core.temp_pages import link_about

            link_about(context)
            context["about_contacts"] = Page.objects.live().descendant_of(self).filter(slug="kontakty").first()
            if context["about_contacts"]:
                context["about_contacts"] = context["about_contacts"].specific
        return context

    class Meta:
        verbose_name = "Текстовая страница"
        verbose_name_plural = "Текстовые страницы"


class DirectionsPage(InProgressMixin, Page):
    """«Как добраться» — п. 4.2 ТЗ.

    Страница закрывает главный барьер аудитории и не может быть сокращена
    в первой очереди. Состав полей повторяет требования п. 4.2 один в один,
    чтобы на приёмке было видно соответствие.
    """

    intro = models.CharField("Короткое вступление", max_length=255, blank=True)

    # 4.2.1 — маршрут на автомобиле
    car_distance = models.CharField(
        "Расстояние на авто", max_length=80, blank=True,
        help_text="Например: 100 км от Москвы.",
    )
    car_time = models.CharField("Время в пути на авто", max_length=80, blank=True)
    car_route = RichTextField("Описание маршрута на авто", blank=True, features=BODY_FEATURES)
    yandex_route_url = models.URLField(
        "Ссылка на маршрут в Яндекс.Картах", blank=True,
    )

    # 4.2.2 — маршрут без автомобиля
    transit_route = RichTextField(
        "Маршрут на электричке или автобусе", blank=True, features=BODY_FEATURES,
        help_text="С названиями станций и ориентировочным временем — требование п. 4.2.",
    )

    # Шаги на электричке (docs/dop-stranicy/13-kak-dobratsya.md). Если станция
    # заполнена, страница показывает шаги, иначе — текст маршрута выше.
    train_station = models.CharField("Станция", max_length=80, blank=True, help_text="Например: Тарусская.")
    train_time = models.CharField("Время в пути на электричке", max_length=80, blank=True)
    train_price = models.CharField("Стоимость электрички", max_length=80, blank=True)
    train_schedule_url = models.URLField("Ссылка на расписание", blank=True)

    # 4.2.3 — трансфер
    transfer_price = models.CharField("Стоимость трансфера", max_length=120, blank=True)
    transfer_note = RichTextField(
        "Порядок заказа трансфера", blank=True, features=BODY_FEATURES,
    )

    # 4.2.5 — карта
    map_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Превью карты",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Скриншот карты. Показывается вместо самой карты до клика — "
                  "так карта не тянет чужие скрипты при загрузке страницы.",
    )
    map_embed_url = models.URLField(
        "Адрес карты для встраивания", blank=True,
        help_text="Ссылка «Поделиться → Код для вставки» из Яндекс.Карт, только адрес из src.",
    )

    directions_editorial = StreamField(
        [("directions", DirectionsEditorialBlock(label="Маршруты"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Маршруты и советы",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        MultiFieldPanel(
            [
                FieldPanel("car_distance"),
                FieldPanel("car_time"),
                FieldPanel("car_route"),
                FieldPanel("yandex_route_url"),
            ],
            heading="На автомобиле (п. 4.2.1)",
        ),
        FieldPanel("transit_route"),
        MultiFieldPanel(
            [
                FieldPanel("train_station"),
                FieldPanel("train_time"),
                FieldPanel("train_price"),
                FieldPanel("train_schedule_url"),
            ],
            heading="Шаги на электричке",
        ),
        MultiFieldPanel(
            [
                FieldPanel("transfer_price"),
                FieldPanel("transfer_note"),
            ],
            heading="Трансфер (п. 4.2.3)",
        ),
        MultiFieldPanel(
            [
                FieldPanel("map_image"),
                FieldPanel("map_embed_url"),
            ],
            heading="Карта (п. 4.2.5)",
        ),
        FieldPanel("directions_editorial"),
    ]

    max_count = 1

    class Meta:
        verbose_name = "Страница «Как добраться»"

    def get_context(self, request):
        from forms.forms import TransferForm

        context = super().get_context(request)
        context["transfer_form"] = TransferForm()
        context["consent_page"] = _consent_page(request)
        context["route_facts"] = self.route_facts()
        from core.dop_content import DESTINATION
        from core.guide_content import directions_context, initial_directions

        copy = self.directions_editorial[0].value if self.directions_editorial else initial_directions()
        context.update(directions_context(copy, SiteSettings.for_request(request).address or DESTINATION))
        return context

    def route_facts(self):
        """Карточки-факты: крупное значение и подпись (K4). Служебные пометки пропускаются."""
        from core.templatetags.content_tags import filled

        facts = []
        distance = filled(self.car_distance)
        if distance:
            value, sep, rest = distance.partition(" от ")
            facts.append((value, f"от {rest}" if sep else "до глэмпинга"))
        if filled(self.car_time):
            facts.append((self.car_time, "на машине"))
        if filled(self.train_price):
            facts.append((self.train_price, "электричка с Курского вокзала"))
        return facts


class ContactsPage(InProgressMixin, Page):
    """Контакты. Телефон, почта и реквизиты берутся из настроек сайта,
    чтобы не расходиться с подвалом."""

    intro = models.CharField("Вступление", max_length=255, blank=True)
    body = RichTextField("Дополнительный текст", blank=True, features=BODY_FEATURES)
    map_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Превью карты",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )
    map_embed_url = models.URLField("Адрес карты для встраивания", blank=True)
    hosts_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото блока о хозяевах",
        null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )
    show_hero_photos = models.BooleanField("Показывать слайды первого экрана", default=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
        FieldPanel("show_hero_photos"),
        InlinePanel("hero_slides", label="Слайды первого экрана"),
        FieldPanel("hosts_image"),
        MultiFieldPanel([FieldPanel("map_image"), FieldPanel("map_embed_url")], heading="Карта"),
    ]

    max_count = 1

    class Meta:
        verbose_name = "Страница «Контакты»"

    def get_context(self, request):
        from .dop_content import SRC
        from forms.forms import FeedbackForm

        context = super().get_context(request)
        context["feedback_form"] = FeedbackForm()
        context["consent_page"] = _consent_page(request)
        context["contacts_hero"] = image_titled("BS Contacts hero")
        context["contacts_hosts"] = self.hosts_image or image_titled("BS Contacts hosts") or image_titled("BS About story-terrace")
        context["contacts_slides"] = list(self.hero_slides.select_related("image"))
        settings = SiteSettings.for_request(request)
        context["contacts_channel"] = settings.telegram_url or SRC["tg"][1]
        context["contacts_vk"] = settings.vk_url or SRC["vk"][1]
        return context


class ContactsHeroSlide(Orderable):
    page = ParentalKey(ContactsPage, on_delete=models.CASCADE, related_name="hero_slides")
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото", on_delete=models.CASCADE, related_name="+",
    )
    alt = models.CharField("Описание фото", max_length=255, blank=True)

    panels = [FieldPanel("image"), FieldPanel("alt")]


class TerritoryPage(InProgressMixin, Page):
    """«Наша территория». Плитки берутся из справочника TerritoryItem —
    того же, что выводится блоком на главной."""

    intro = models.CharField("Вступление", max_length=255, blank=True)
    body = RichTextField("Текст", blank=True, features=BODY_FEATURES)
    editorial = StreamField(
        [("territory", TerritoryEditorialBlock(label="Территория"))],
        max_num=1, blank=True, use_json_field=True, verbose_name="Разделы страницы",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"), FieldPanel("body"), FieldPanel("editorial"),
    ]
    max_count = 1

    class Meta:
        verbose_name = "Страница «Территория»"

    def get_context(self, request):
        context = super().get_context(request)
        from core import territory_content as tc

        all_items = list(TerritoryItem.objects.select_related("image", "linked_service", "detail_page")
                         .order_by("is_published", "sort_order", "title"))
        by_title = {tc.title_key(item.design_name): item for item in all_items}
        items = []
        selection_order = {}
        for title in tc.ACTIVITY_TITLES:
            item = by_title.get(tc.title_key(title))
            extra = tc.EXTRA_ACTIVITIES.get(title)
            if extra:
                tags, description, photo = extra
                if item is None:
                    item = TerritoryItem(title=title, group=tags.split()[0])
                if not item.description.strip():
                    item.description = description
                item.activity_photo = f"img/{photo}"
            if item is not None and item.is_published and item.show_on_territory:
                selection_order[id(item)] = len(items)
                items.append(item)
        for item in all_items:
            if id(item) not in selection_order and item.is_published and item.show_on_territory:
                selection_order[id(item)] = len(items)
                items.append(item)
        items.sort(key=lambda item: item.territory_order if item.territory_order is not None
                   else selection_order[id(item)])
        # Тот же запасной адрес, что и в блоке на главной: кнопка есть у
        # каждой карточки, даже если своя ссылка не заведена.
        own_url = self.get_url(request) or ""
        preview_titles = {title.casefold() for title in tc.EXTRA_ACTIVITIES}
        # Страница (docs/dop-stranicy/10-territoriya.md): цена-флажок из услуг
        # с тем же названием, у сауны — переход на Домик №1.
        from services.models import Service
        from wagtail.models import Page

        services = {" ".join(service.name.split()).lower(): service
                    for service in Service.objects.filter(is_published=True)}
        house_one = Page.objects.live().filter(slug="domik-1").first()
        from core.temp_pages import tile_page_url
        for item in items:
            # 09.10: у плитки есть своя временная страница — ведём туда, если в CMS нет ссылки.
            design_name = item.design_name
            page_url = "" if item.link_url or item.detail_page_id else tile_page_url(design_name)
            item.details_url = item.details_link(
                request, page_url or ("" if design_name.casefold() in preview_titles else own_url),
            )
            item.details_label = ""
            item.filter_tags = tc.activity_tags(design_name, item.group)
            if item.group == "water" or "events" in item.filter_tags.split():
                item.filter_tags += " water-events"
            service = item.linked_service or (services.get(" ".join(design_name.split()).lower())
                                              if not item.reference_name else None)
            item.service = service if service and service.is_published and service.price else None
            if (item.show_details_button and "сауна" in design_name.lower() and house_one
                    and not item.link_url and not item.detail_page_id and not page_url):
                item.details_url = house_one.get_url(request)
                item.details_label = "Домик №1 с сауной"
        context["territory"] = items
        context["groups"] = [(value, label) for value, label in TerritoryItem.GROUPS
                             if any(item.group == value for item in items)]
        # 25.10: остальное — по макету Territory.svg (core/territory_content.py).
        if self.editorial:
            content = self.editorial[0].value
            context["faq"] = [item for item in content["faq"] if item and item.is_published]
        else:
            content = tc.initial_editorial()
            faq = {item.question: item for item in FaqItem.objects.filter(
                is_published=True, question__in=tc.FAQ_QUESTIONS,
            )}
            context["faq"] = [faq[question] for question in tc.FAQ_QUESTIONS if question in faq]
        default_maps = {tab["code"]: tab for tab in tc.FOOD_TABS}
        context["territory_copy"] = content
        food_tabs = []
        used_keys = set()
        for index, tab in enumerate(content["food_tabs"], 1):
            code = tab["code"]
            key = code if code not in used_keys else f"{code}-{index}"
            used_keys.add(key)
            food_tabs.append({**default_maps.get(code, {}), **tab, "key": key})
        context["food_tabs"] = food_tabs
        context["things_page"] = Page.objects.live().filter(slug="chem-zanyatsya").first()
        context["houses_page"] = Page.objects.live().filter(slug="razmeshchenie").first()
        return context


class NearbyPage(InProgressMixin, Page):
    """«Интересное рядом». Карточки из справочника NearbyPlace."""

    intro = models.CharField("Вступление", max_length=255, blank=True)
    body = RichTextField("Текст", blank=True, features=BODY_FEATURES)
    facts = models.TextField(
        "Факты", blank=True,
        help_text="По строке на карточку: значение | подпись. Например: 44 из 170 | деревень мира в списке ООН.",
    )
    day_route = models.TextField(
        "Маршрут на день", blank=True,
        help_text="По строке на точку: время | место | одна строка о нём.",
    )
    nearby_editorial = StreamField(
        [("nearby", NearbyEditorialBlock(label="Путеводитель"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Путеводитель и маршруты",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"), FieldPanel("body"), FieldPanel("facts"),
        FieldPanel("day_route"), FieldPanel("nearby_editorial"),
    ]
    max_count = 1

    class Meta:
        verbose_name = "Страница «Интересное рядом»"

    @staticmethod
    def _rows(text, size):
        rows = []
        for line in (text or "").splitlines():
            parts = [part.strip() for part in line.split("|")]
            if parts[0]:
                rows.append(tuple((parts + [""] * size)[:size]))
        return rows

    def get_context(self, request):
        from django.utils import timezone

        context = super().get_context(request)
        month = timezone.localdate().month
        season = ["winter", "winter", "spring", "spring", "spring", "summer",
                  "summer", "summer", "autumn", "autumn", "autumn", "winter"][month - 1]
        places = list(NearbyPlace.objects.filter(is_published=True))
        # Сначала то, что хорошо сейчас; остальное ниже с пометкой «лучше …».
        places.sort(key=lambda place: season not in place.season_codes)
        for place in places:
            place.off_season = season not in place.season_codes
            place.best_label = ", ".join(label.lower() for code, label in NearbyPlace.SEASONS if code in place.season_codes)
        from core import dop_content as dc, nearby_content

        editorial = self.nearby_editorial[0].value if self.nearby_editorial else nearby_content.initial_editorial()
        context.update(places=places, season=season, seasons=NearbyPlace.SEASONS,
                       place_facts=self._rows(self.facts, 2), route_points=self._rows(self.day_route, 3),
                       travel_rows=nearby_content.editorial_travel_rows(editorial["travel"]),
                       children_route=nearby_content.editorial_child_route(editorial["children_route"]),
                       nearby_editorial=editorial,
                       guide=nearby_content.editorial_guide_rows(editorial["guide"]), guide_kinds=dc.GUIDE_KINDS,
                       nearby_faq=[{**row, "pk": row["key"]} for row in editorial["faq"]],
                       weekdays=["пн", "вт", "ср", "чт", "пт", "сб", "вс"])
        return context


class FaqPage(InProgressMixin, Page):
    """Страница вопросов. Берёт весь справочник, а не только отмеченное
    для главной."""

    intro = models.CharField("Вступление", max_length=255, blank=True)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    max_count = 1

    class Meta:
        verbose_name = "Страница «Ответы на вопросы»"

    def get_context(self, request):
        context = super().get_context(request)
        context["faq"] = FaqItem.objects.filter(is_published=True)
        groups = {value: [] for value, _ in FaqItem.TOPICS}
        groups["other"] = []
        for item in context["faq"]:
            groups.get(item.topic, groups["other"]).append(item)

        context["topics"] = [(value, label) for value, label in FaqItem.TOPICS if groups[value]]
        context["faq_groups"] = [
            (value, label, groups[value])
            for value, label in [*FaqItem.TOPICS, ("other", "Другие вопросы")]
            if groups[value]
        ]
        return context


class GalleryPage(InProgressMixin, Page):
    """Фотогалерея. Отдельный набор фото, не тот, что на главной."""

    intro = models.CharField("Вступление", max_length=255, blank=True)
    body = RichTextField("Текст", blank=True, features=BODY_FEATURES)
    display_heading = models.TextField(
        "Заголовок первого экрана", default="Так это выглядит.\nБез декораций и улучшений.",
    )
    hero_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Обложка", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    hero_alt = models.CharField("Описание обложки", max_length=255, blank=True)
    archive_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Снимок «Тогда»", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    archive_caption = models.CharField("Подпись «Тогда»", max_length=255, blank=True)
    today_image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Снимок «Сегодня»", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    today_caption = models.CharField("Подпись «Сегодня»", max_length=255, blank=True)
    show_history = models.BooleanField("Показывать сравнение «Тогда / сегодня»", default=True)
    include_house_photos = models.BooleanField("Добавлять фото из галерей домиков", default=True)
    include_illustrations = models.BooleanField("Дополнять пустые категории исходными фото", default=True)
    gallery_editorial = StreamField(
        [("gallery", GalleryEditorialBlock(label="Сезоны и локации"))],
        blank=True, max_num=1, use_json_field=True, verbose_name="Подборки галереи",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
        MultiFieldPanel([
            FieldPanel("display_heading"), FieldPanel("hero_image"), FieldPanel("hero_alt"),
        ], heading="Первый экран"),
        MultiFieldPanel([
            FieldPanel("show_history"),
            FieldPanel("archive_image"), FieldPanel("archive_caption"),
            FieldPanel("today_image"), FieldPanel("today_caption"),
        ], heading="Тогда и сегодня"),
        FieldPanel("include_house_photos"),
        FieldPanel("include_illustrations"),
        FieldPanel("gallery_editorial"),
        InlinePanel("photos", label="Фотографии"),
    ]
    max_count = 1

    class Meta:
        verbose_name = "Страница «Галерея»"

    HOUSE_PHOTOS = 6

    def get_context(self, request, *args, **kwargs):
        """Фото галереи и по шесть фото каждого домика (docs/dop-stranicy/14-galereya.md)."""
        from houses.models import HouseIndexPage, HousePage
        from .dop_content import SRC
        from .gallery_content import HOUSE_FILTERS, LOCATION_FILTERS, SEASONS, add_illustrations
        from .guide_content import gallery_sections, initial_gallery

        context = super().get_context(request, *args, **kwargs)
        photos = list(self.photos.select_related("image", "house"))
        items = [{"image": photo.image, "alt": photo.alt, "large": photo.is_large,
                  "category": photo.category or ("houses" if photo.house_id else "territory"),
                  "season": photo.season, "house": photo.house}
                 for photo in photos if photo.is_visible]
        linked = {(photo.house_id, photo.image_id) for photo in photos if photo.house_id}
        houses = HousePage.objects.live().order_by("path") if self.include_house_photos else ()
        for house in houses:
            winter = house.winter_mosaic_images.select_related("image").first()
            if winter and (house.pk, winter.image_id) not in linked:
                items.append({"image": winter.image, "alt": house.title, "large": False,
                              "category": "houses", "season": "winter", "house": house})
                linked.add((house.pk, winter.image_id))
            for item in house.gallery_images.select_related("image")[: self.HOUSE_PHOTOS]:
                if (house.pk, item.image_id) in linked:
                    continue
                items.append({"image": item.image, "alt": house.title, "large": False,
                              "category": "houses", "season": "", "house": house})
        used = {item["category"] for item in items}
        context["gallery_items"] = items
        context["gallery_categories"] = [(v, l) for v, l in GalleryPhoto.CATEGORIES if v in used]
        context["gallery_legacy_categories"] = [
            (key, label) for key, label in context["gallery_categories"]
            if key in {"territory", "animals", "around"}
        ]
        context["gallery_seasons"] = NearbyPlace.SEASONS
        context["gallery_filters"] = [
            ("season", "Сезоны", [(key, label) for key, label, _ in SEASONS]),
            ("what", "Локации", LOCATION_FILTERS),
            ("house", "Дома", HOUSE_FILTERS),
        ]
        if self.include_illustrations:
            add_illustrations(items)
        copy = self.gallery_editorial[0].value if self.gallery_editorial else initial_gallery()
        context["gallery_sections"] = gallery_sections(copy, items)
        for slot in ("hero", "archive", "today"):
            context[f"gallery_{slot}"] = getattr(self, f"{slot}_image") or image_titled(f"BS Gallery {slot}")
        context["houses_index"] = HouseIndexPage.objects.live().public().first()
        context["telegram_url"] = (SiteSettings.for_request(request).telegram_url if request else "") or SRC["tg"][1]
        return context


class GalleryPhoto(Orderable):
    page = ParentalKey(GalleryPage, on_delete=models.CASCADE, related_name="photos")
    image = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Фото",
        on_delete=models.CASCADE, related_name="+",
    )
    house = models.ForeignKey(
        "houses.HousePage", verbose_name="Дом", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    alt = models.CharField("Описание фото", max_length=200, blank=True)
    is_large = models.BooleanField("Крупная плитка", default=False)
    is_visible = models.BooleanField("Показывать", default=True)
    CATEGORIES = [
        ("houses", "Домики"), ("territory", "Территория"), ("animals", "Животные"),
        ("around", "Окрестности"), ("terrace", "Терраса"), ("banya", "Баня"),
        ("gazebo", "Беседка"), ("farm", "Ферма"), ("river", "Река"), ("clearing", "Поляна"),
    ]
    category = models.CharField("Что на фото", max_length=12, choices=CATEGORIES, blank=True)
    season = models.CharField("Сезон", max_length=8, choices=NearbyPlace.SEASONS, blank=True)

    panels = [FieldPanel("image"), FieldPanel("alt"), FieldPanel("category"), FieldPanel("season"),
              FieldPanel("house"), FieldPanel("is_large"), FieldPanel("is_visible")]

    class Meta(Orderable.Meta):
        verbose_name = "Фото"
        verbose_name_plural = "Фотографии"


class DiaryIndexPage(InProgressMixin, Page):
    """«Дневник Сезона» (/o-nas/dnevnik/) — индекс записей по макету News (20.10)."""

    PER_PAGE = 9

    intro = models.TextField("Подзаголовок", blank=True)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    parent_page_types = ["core.ContentPage"]
    subpage_types = ["core.DiaryEntryPage"]
    max_count = 1
    template = "core/diary_index_page.html"

    def entries(self):
        return (DiaryEntryPage.objects.live().public().child_of(self)
                .select_related("cover").order_by("-date", "path"))

    def get_context(self, request, *args, **kwargs):
        from django.core.paginator import Paginator

        context = super().get_context(request, *args, **kwargs)
        from django.core.paginator import InvalidPage
        from django.http import Http404
        from core.templatetags.media_tags import rendition_plan

        from core.diary_edition import EDITION_ORDER

        entries = self.entries()
        edition_date = entries.filter(slug__in=EDITION_ORDER).order_by("-date").values("date")[:1]
        entries = entries.alias(
            issue_date=models.Case(
                models.When(slug__in=EDITION_ORDER, then=models.Subquery(edition_date)),
                default=models.F("date"),
            ),
            issue_order=models.Case(
                *(models.When(slug=slug, then=position) for position, slug in enumerate(EDITION_ORDER, 1)),
                default=0,
            ),
        ).order_by("-issue_date", "issue_order", "path")
        paginator = Paginator(entries, self.PER_PAGE)
        # prepare_site_images рендерит индекс без ?page — пусть видит все карточки.
        if request.GET.get("page") == "all" or rendition_plan.get() is not None:
            context.update(entries=paginator.object_list, paginator=paginator, show_all=True,
                           page_numbers=paginator.page_range)
            return context
        try:
            page_obj = paginator.page(request.GET.get("page") or 1)
        except InvalidPage:
            raise Http404("Нет такой страницы дневника")
        context.update(entries=page_obj.object_list, page_obj=page_obj, paginator=paginator,
                       page_numbers=list(paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)))
        return context

    class Meta:
        verbose_name = "Дневник Сезона"
        verbose_name_plural = "Дневник Сезона"


class DiaryEntryPage(Page):
    """Запись «Дневника Сезона»: дата, обложка, лид, тело из разрешённых блоков."""

    date = models.DateField("Дата публикации", help_text="По ней записи сортируются в дневнике: новые сверху.")
    cover = models.ForeignKey(
        "wagtailimages.Image", verbose_name="Обложка", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="Фото в карточке дневника и в начале записи; из него же превью для соцсетей 1200×630.",
    )
    cover_alt = models.CharField("Описание обложки (alt)", max_length=200, blank=True,
                                 help_text="Что на фото. Пусто — подставится заголовок записи.")
    lead = models.TextField("Лид", max_length=400, help_text="Одно-два предложения под заголовком.")
    body = StreamField(DIARY_BLOCKS, blank=True, use_json_field=True, verbose_name="Текст записи")

    content_panels = Page.content_panels + [
        FieldPanel("date"),
        FieldPanel("cover"),
        FieldPanel("cover_alt"),
        FieldPanel("lead"),
        FieldPanel("body"),
    ]
    parent_page_types = ["core.DiaryIndexPage"]
    subpage_types = []
    template = "core/diary_entry_page.html"

    @property
    def hero_image(self):
        """Для общего тега social_image и подготовки превью."""
        return self.cover

    @property
    def cover_alt_text(self):
        return self.cover_alt or self.title

    @property
    def intro(self):
        """Запасное описание страницы (layout_tags.page_description) — лид."""
        return self.lead

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        diary = self.get_parent().specific
        entries = list(diary.entries())
        index = next((i for i, entry in enumerate(entries) if entry.pk == self.pk), None)
        context.update(diary=diary, others=diary.entries().exclude(pk=self.pk)[:3],
                       newer=entries[index - 1] if index else None,
                       older=entries[index + 1] if index is not None and index + 1 < len(entries) else None)
        return context

    class Meta:
        verbose_name = "Запись дневника"
        verbose_name_plural = "Записи дневника"
