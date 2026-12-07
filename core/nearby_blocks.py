from django.core.exceptions import ValidationError
from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from core.dop_content import GUIDE_KINDS, MONTHS


class NearbyGuideBlock(blocks.StructBlock):
    key = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Постоянный ключ для сохранённого маршрута")
    place = SnippetChooserBlock("core.NearbyPlace", required=False, label="Место из каталога")
    title = blocks.CharBlock(label="Название для маршрута")
    display_title = blocks.TextBlock(required=False, label="Название в карточке с переносами")
    kind = blocks.ChoiceBlock(choices=GUIDE_KINDS, label="Категория")
    band = blocks.ChoiceBlock(
        choices=[("near", "До 15 минут"), ("mid", "До 30 минут"),
                 ("outer", "Дальше 30 минут"), ("far", "Дальний круг")],
        label="Подборка по расстоянию",
    )
    minutes = blocks.IntegerBlock(min_value=0, label="Минут в дороге")
    drive = blocks.CharBlock(label="Подпись времени в дороге")
    days = blocks.MultipleChoiceBlock(
        choices=[(str(index), day) for index, day in enumerate(
            ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")
        )], required=False, label="Открыто в эти дни",
    )
    months = blocks.MultipleChoiceBlock(
        choices=[(str(index), month) for index, month in enumerate(MONTHS, 1)],
        required=False, label="Доступно в эти месяцы",
    )
    hours = blocks.TextBlock(required=False, label="Расписание")
    price = blocks.TextBlock(required=False, label="Цена и условия посещения")
    text = blocks.TextBlock(required=False, label="Описание путеводителя")
    tip = blocks.TextBlock(required=False, label="Совет")
    route = blocks.URLBlock(required=False, label="Ссылка на маршрут")
    image = ImageChooserBlock(required=False, label="Фотография")


class NearbyTravelBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Куда")
    minutes = blocks.IntegerBlock(min_value=0, label="Минут в дороге")
    time = blocks.CharBlock(label="Подпись времени")


class NearbyStopBlock(blocks.StructBlock):
    time = blocks.CharBlock(label="Время")
    title = blocks.CharBlock(label="Место")
    description = blocks.TextBlock(label="Что сделать")


class NearbyQuestionBlock(blocks.StructBlock):
    key = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ вопроса")
    question = blocks.CharBlock(label="Вопрос")
    answer = blocks.RichTextBlock(features=["bold", "italic", "link", "ul", "ol"], label="Ответ")


class NearbyEditorialBlock(blocks.StructBlock):
    travel = blocks.ListBlock(NearbyTravelBlock(), required=False, label="Время в дороге")
    children_route = blocks.ListBlock(NearbyStopBlock(), required=False, label="Маршрут с детьми")
    children_image = ImageChooserBlock(required=False, label="Фото маршрута с детьми")
    route_cover = ImageChooserBlock(required=False, label="Обложка маршрута в планировщике")
    guide = blocks.ListBlock(NearbyGuideBlock(), required=False, label="Места в планировщике")
    faq = blocks.ListBlock(NearbyQuestionBlock(), required=False, label="Вопросы")

    def clean(self, value):
        cleaned = super().clean(value)
        errors = {}
        for field in ("guide", "faq"):
            keys = [row["key"] for row in cleaned[field]]
            if len(keys) != len(set(keys)):
                errors[field] = ValidationError("Ключи в одном списке должны различаться.")
        if errors:
            raise blocks.StructBlockValidationError(block_errors=errors)
        return cleaned
