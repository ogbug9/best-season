from django.core.exceptions import ValidationError
from django.db import models
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.fields import RichTextField
from wagtail.models import Page
from wagtail.snippets.models import register_snippet

from core.models import InProgressMixin


class ReviewSource(models.TextChoices):
    SITE = "site", "Форма на сайте"
    YANDEX = "yandex", "Яндекс.Карты"
    AVITO = "avito", "Авито"
    VK = "vk", "ВКонтакте"
    OTHER = "other", "Другое"


PRIMARY_THEMES = (
    ("nature", "Атмосфера", ("атмосфер",)),
    ("clean", "Чистота", ()),
    ("location", "Расположение", ("располож", "добрат", "местополож", "дорог")),
    ("cozy", "Уют", ()),
    ("hosts", "Отношение", ("отношени", "отзывчив", "забот", "гостеприим")),
    ("photo", "Соответствие фото", ("на фото", "фотограф", "на снимк", "соответств")),
)


@register_snippet
class ReviewTheme(models.Model):
    key = models.SlugField("Постоянный ключ", max_length=32, unique=True)
    label = models.CharField("Подпись темы", max_length=120)
    primary_label = models.CharField("Подпись основной кнопки фильтра", max_length=120, blank=True)
    is_visible = models.BooleanField("Показывать", default=True)
    show_in_highlights = models.BooleanField("Показывать среди упоминаемых тем", default=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)
    primary_order = models.PositiveSmallIntegerField("Порядок основной кнопки", default=100)

    panels = [
        FieldPanel("key"), FieldPanel("label"), FieldPanel("primary_label"),
        FieldPanel("is_visible"), FieldPanel("show_in_highlights"),
        FieldPanel("sort_order"), FieldPanel("primary_order"),
    ]

    class Meta:
        verbose_name = "Тема отзыва"
        verbose_name_plural = "Темы отзывов"
        ordering = ["sort_order", "pk"]

    def __str__(self):
        return self.label

    def clean(self):
        super().clean()
        if self.pk and type(self).objects.filter(pk=self.pk).exclude(key=self.key).exists():
            raise ValidationError({"key": "Ключ существующей темы используется в ссылках фильтра."})


@register_snippet
class Review(models.Model):
    """Отзыв.

    Публикация только ручная — по разделу 2 ТЗ модерация на стороне владельца.
    Отзыв без привязки к дому попадает в общий пул для страницы «Отзывы»,
    с привязкой — показывается ещё и на странице дома (п. 4.1.7).
    """

    author_name = models.CharField("Имя автора", max_length=120)
    # В макете страницы дома над каждым отзывом стоит фотография.
    # Необязательная: на странице «Отзывы» отзывы идут без фото.
    image = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name="Фото к отзыву",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    text = models.TextField("Текст отзыва")
    rating = models.PositiveSmallIntegerField(
        "Оценка",
        null=True,
        blank=True,
        choices=[(i, str(i)) for i in range(1, 6)],
    )
    visit_date = models.DateField("Дата поездки", null=True, blank=True)

    house = models.ForeignKey(
        "houses.HousePage",
        verbose_name="Дом",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviews",
        help_text="Пусто — отзыв идёт только в общий пул на страницу «Отзывы».",
    )
    source = models.CharField(
        "Источник", max_length=16, choices=ReviewSource.choices, default=ReviewSource.SITE
    )

    is_published = models.BooleanField(
        "Опубликован",
        default=False,
        help_text="Отзывы публикуются только вручную после проверки.",
    )
    use_manual_themes = models.BooleanField(
        "Задать темы вручную", default=False,
        help_text="Если выключено, темы подбираются по словам в отзыве.",
    )
    themes = models.ManyToManyField(ReviewTheme, verbose_name="Темы", blank=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=100)
    created_at = models.DateTimeField("Добавлен", auto_now_add=True)

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("author_name"),
                FieldPanel("text"),
                FieldPanel("image"),
                FieldPanel("rating"),
                FieldPanel("visit_date"),
            ],
            heading="Отзыв",
        ),
        MultiFieldPanel(
            [
                FieldPanel("house"),
                FieldPanel("source"),
                FieldPanel("is_published"),
                FieldPanel("use_manual_themes"),
                FieldPanel("themes"),
                FieldPanel("sort_order"),
            ],
            heading="Привязка и публикация",
        ),
    ]

    class Meta:
        verbose_name = "Отзыв"
        verbose_name_plural = "Отзывы"
        ordering = ["sort_order", "-created_at"]

    def __str__(self):
        target = self.house.title if self.house else "общий"
        return f"{self.author_name} ({target})"


class ReviewsPage(InProgressMixin, Page):
    """Страница «Отзывы». Показывает общий пул: и отзывы без привязки
    к дому, и привязанные — по разделу 2 ТЗ публикация только ручная,
    так что сюда попадает лишь проверенное."""

    intro = models.CharField("Вступление", max_length=255, blank=True)
    body = RichTextField(
        "Текст", blank=True, features=["bold", "italic", "link", "ul", "ol"]
    )

    # Независимый рейтинг на первом экране (docs/dop-stranicy/15-otzyvy.md).
    # Цифры переносятся вручную с карточки организации; пусто — блок скрыт.
    yandex_rating = models.DecimalField("Рейтинг на Яндекс Картах", max_digits=2, decimal_places=1, null=True, blank=True)
    yandex_ratings_count = models.PositiveIntegerField("Оценок", null=True, blank=True)
    yandex_reviews_count = models.PositiveIntegerField("Отзывов", null=True, blank=True)
    yandex_tags = models.CharField("Что хвалят", max_length=160, blank=True, help_text="Через запятую, из сводки Яндекса.")
    yandex_url = models.URLField("Страница отзывов на Яндекс Картах", blank=True)
    sutochno_url = models.URLField("Страница отзывов на Суточно", blank=True)
    two_gis_review_url = models.URLField("Ссылка для отзыва в 2ГИС", blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
        MultiFieldPanel([
            FieldPanel("yandex_rating"), FieldPanel("yandex_ratings_count"), FieldPanel("yandex_reviews_count"),
            FieldPanel("yandex_tags"), FieldPanel("yandex_url"),
            FieldPanel("sutochno_url"), FieldPanel("two_gis_review_url"),
        ], heading="Рейтинг и площадки отзывов"),
    ]
    max_count = 1

    class Meta:
        verbose_name = "Страница «Отзывы»"

    @property
    def yandex_tag_list(self):
        return [tag.strip() for tag in self.yandex_tags.split(",") if tag.strip()]

    def get_context(self, request):
        context = super().get_context(request)
        reviews = list(Review.objects.filter(is_published=True).select_related("house", "image").prefetch_related("themes"))
        context["reviews"] = reviews
        # Чипы — только для домиков, о которых есть отзывы, по порядку каталога.
        houses = {review.house.pk: review.house for review in reviews if review.house}
        context["review_houses"] = sorted(houses.values(), key=lambda house: house.path)
        context["quote"] = next((review for review in reviews if review.image), None)
        # О чём пишут гости: темы по словам в текстах опубликованных отзывов.
        from core.dop_content import REVIEW_THEMES
        from core.models import SiteSettings

        # Карточки фильтруются по локальным опубликованным отзывам. Виджет
        # Яндекс.Карт не передаёт содержимое iframe фильтру сайта.
        stems_by_key = {key: stems for key, _, stems in REVIEW_THEMES}
        for key, _, stems in PRIMARY_THEMES:
            stems_by_key[key] = stems_by_key.get(key, ()) + stems
        definitions = list(ReviewTheme.objects.filter(is_visible=True))
        keys = {theme.key for theme in definitions}
        counts = {key: 0 for key in keys}
        for review in reviews:
            if review.use_manual_themes:
                review.theme_keys = [theme.key for theme in review.themes.all() if theme.key in keys]
            else:
                text = review.text.lower()
                review.theme_keys = [key for key, stems in stems_by_key.items()
                                     if key in keys and any(stem in text for stem in stems)]
            for key in review.theme_keys:
                counts[key] += 1
        themes = [
            {"key": theme.key, "label": theme.label, "count": counts[theme.key]}
            for theme in definitions if theme.show_in_highlights and counts[theme.key]
        ]
        context["review_themes"] = sorted(themes, key=lambda item: -item["count"])
        context["reviews_total"] = len(reviews)
        context["review_categories"] = [
            (theme.key, theme.primary_label)
            for theme in sorted(definitions, key=lambda item: item.primary_order) if theme.primary_label
        ]
        settings = SiteSettings.for_request(request)
        context["review_telegram_url"] = settings.telegram_chat_url or settings.telegram_url
        return context
