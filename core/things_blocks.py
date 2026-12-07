from wagtail import blocks
from django.core.exceptions import ValidationError
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from core import things_content as defaults


def asset_choices(items):
    return [(key, title.replace("\n", " ")) for key, title in items]


class ScenarioStepBlock(blocks.StructBlock):
    time = blocks.CharBlock(label="Время дня")
    title = blocks.TextBlock(label="Заголовок")
    text = blocks.TextBlock(label="Описание")
    image = ImageChooserBlock(required=False, label="Фотография")
    photo = blocks.ChoiceBlock(
        choices=asset_choices((photo, title) for scenario in defaults.SCENARIOS
                              for _, title, _, photo, _ in scenario["steps"]),
        required=False, label="Фото из исходного набора",
    )
    service = SnippetChooserBlock("services.Service", required=False, label="Услуга и цена")


class ScenarioBlock(blocks.StructBlock):
    code = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ вкладки (a–z, 0–9, дефис)")
    label = blocks.CharBlock(label="Название вкладки")
    title = blocks.CharBlock(label="Заголовок сценария")
    lead = blocks.TextBlock(label="Вступление")
    note = blocks.TextBlock(required=False, label="Примечание")
    house_page = blocks.PageChooserBlock(page_type="houses.HousePage", required=False, label="Домик")
    house_label = blocks.CharBlock(required=False, label="Подпись кнопки домика")
    steps = blocks.ListBlock(ScenarioStepBlock(), label="Шаги")


class PackingItemBlock(blocks.StructBlock):
    key = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ для сохранения отметки")
    text = blocks.TextBlock(label="Что взять")


class ComparisonBlock(blocks.StructBlock):
    city = blocks.CharBlock(label="В городе")
    here = blocks.CharBlock(label="В глэмпинге")


class RainCardBlock(blocks.StructBlock):
    icon = blocks.ChoiceBlock(
        choices=asset_choices((key, title) for key, title, _ in defaults.RAINY),
        label="Вариант оформления и исходное фото",
    )
    title = blocks.TextBlock(label="Заголовок")
    text = blocks.TextBlock(label="Описание")
    image = ImageChooserBlock(required=False, label="Фотография")


class ThingsDiceIdeaBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Идея")
    text = blocks.TextBlock(label="Описание")


class ThingsDiceBlock(blocks.StructBlock):
    show = blocks.BooleanBlock(required=False, default=True, label="Показывать")
    title = blocks.TextBlock(label="Заголовок")
    lead = blocks.CharBlock(label="Подводка")
    button = blocks.CharBlock(label="Кнопка")
    again = blocks.CharBlock(label="Повторный бросок")
    initial = ThingsDiceIdeaBlock(label="Идея до первого броска")
    options = blocks.ListBlock(ThingsDiceIdeaBlock(), min_num=6, max_num=6, label="Шесть граней")


class ThingsStayCardBlock(blocks.StructBlock):
    title = blocks.TextBlock(label="Заголовок")
    text = blocks.TextBlock(label="Описание")
    image = ImageChooserBlock(required=False, label="Фотография")
    photo = blocks.ChoiceBlock(
        choices=asset_choices((photo, title) for panel in defaults.STAY_LONGER
                              for title, _, photo, _ in panel["cards"]),
        required=False, label="Фото из исходного набора",
    )
    map_url = blocks.URLBlock(required=False, label="Ссылка на карту")


class ThingsStayTabBlock(blocks.StructBlock):
    code = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ вкладки")
    title = blocks.CharBlock(label="Заголовок")
    lead = blocks.TextBlock(required=False, label="Подводка")
    cards = blocks.ListBlock(ThingsStayCardBlock(), required=False, label="Карточки")
    destination = blocks.PageChooserBlock(required=False, label="Куда ведёт «Больше активностей»")
    fragment = blocks.RegexBlock(r"\A[a-zA-Z0-9_-]+\Z", required=False, label="Якорь без #")


class ThingsQuestionBlock(blocks.StructBlock):
    key = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ вопроса")
    question = blocks.CharBlock(label="Вопрос")
    answer = blocks.RichTextBlock(features=["bold", "italic", "link", "ul", "ol"], label="Ответ")
    telegram_phrase = blocks.CharBlock(required=False, label="Фраза-ссылка для обращения в Telegram")


class ThingsContentBlock(blocks.StructBlock):
    hook_title = blocks.TextBlock(label="Заголовок первого экрана")
    hook_text = blocks.TextBlock(label="Вступление")
    hook_button = blocks.CharBlock(label="Кнопка сценариев")
    compare_title = blocks.CharBlock(label="Заголовок сравнения")
    compare = blocks.ListBlock(ComparisonBlock(), required=False, label="Пары сравнения")
    tip_title = blocks.CharBlock(label="Заголовок совета")
    tip_text = blocks.TextBlock(label="Совет")
    scenarios_title = blocks.CharBlock(label="Заголовок сценариев")
    scenarios = blocks.ListBlock(ScenarioBlock(), required=False, label="Вкладки сценариев")
    ask_text = blocks.CharBlock(label="Текст обращения в Telegram")
    rainy_title = blocks.CharBlock(label="Заголовок блока про дождь")
    rainy_lead = blocks.TextBlock(label="Подводка блока про дождь")
    rainy = blocks.ListBlock(RainCardBlock(), required=False, label="Карточки на случай дождя")
    packing_title = blocks.CharBlock(label="Заголовок списка вещей")
    packing = blocks.ListBlock(PackingItemBlock(), required=False, label="Что взять")
    dice = ThingsDiceBlock(label="Кубик")
    stay_title = blocks.CharBlock(label="Заголовок блока длительного отдыха")
    stay_lead = blocks.TextBlock(label="Подводка блока длительного отдыха")
    stay = blocks.ListBlock(ThingsStayTabBlock(), required=False, label="Вкладки длительного отдыха")
    faq = blocks.ListBlock(ThingsQuestionBlock(), required=False, label="Вопросы об активностях")

    def clean(self, value):
        cleaned = super().clean(value)
        errors = {}
        for field, key in (("scenarios", "code"), ("packing", "key"), ("stay", "code"), ("faq", "key")):
            codes = [row[key] for row in cleaned[field]]
            if len(codes) != len(set(codes)):
                errors[field] = ValidationError("Ключи в одном списке должны различаться.")
        if errors:
            raise blocks.StructBlockValidationError(block_errors=errors)
        return cleaned
