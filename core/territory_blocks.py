from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock


class TerritoryNoteBlock(blocks.StructBlock):
    title = blocks.TextBlock(label="Заголовок")
    text = blocks.TextBlock(label="Текст")


class TerritoryFoodPlaceBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Место")
    text = blocks.TextBlock(label="Описание")
    url = blocks.URLBlock(label="Ссылка на карту")


class TerritoryFoodTipBlock(TerritoryNoteBlock):
    accent = blocks.CharBlock(required=False, label="Выделенный текст")
    after = blocks.TextBlock(required=False, label="Заключение")
    button = blocks.CharBlock(required=False, label="Подпись кнопки")
    url = blocks.URLBlock(required=False, label="Ссылка кнопки")
    telegram_text = blocks.CharBlock(required=False, label="Текст обращения в Telegram")


class TerritoryFoodTabBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Название вкладки")
    code = blocks.ChoiceBlock(choices=[
        ("shops", "Продуктовые"), ("cafes", "Кафе"), ("delivery", "Доставка"),
        ("other", "Дополнительная вкладка"),
    ], label="Вариант карты по умолчанию")
    intro = blocks.TextBlock(required=False, label="Подводка")
    image = ImageChooserBlock(required=False, label="Своя карта")
    places = blocks.ListBlock(TerritoryFoodPlaceBlock(), required=False, label="Места")
    tips = blocks.ListBlock(TerritoryFoodTipBlock(), required=False, label="Советы")


class TerritoryFactBlock(blocks.StructBlock):
    value = blocks.CharBlock(label="Значение")
    label = blocks.CharBlock(label="Подпись")


class TerritoryEditorialBlock(blocks.StructBlock):
    hero_before = blocks.CharBlock(required=False, label="Над заголовком")
    hero_prefix = blocks.CharBlock(required=False, label="До названия")
    hero_suffix = blocks.CharBlock(required=False, label="После названия")
    hero_text = blocks.TextBlock(label="Подводка первого экрана")
    hero_primary = ImageChooserBlock(required=False, label="Большое фото первого экрана")
    hero_secondary = ImageChooserBlock(required=False, label="Малое фото первого экрана")
    care = TerritoryNoteBlock(label="Уход за территорией")
    stats = blocks.ListBlock(TerritoryFactBlock(), required=False, label="Цифры")
    cta_title = blocks.CharBlock(label="Заголовок блока бронирования")
    food_title = blocks.CharBlock(label="Заголовок блока «Еда»")
    food_lead = blocks.TextBlock(required=False, label="Подводка блока «Еда»")
    food_tabs = blocks.ListBlock(TerritoryFoodTabBlock(), required=False, label="Вкладки «Еда»")
    request_note = TerritoryNoteBlock(label="Просьба гостям")
    activities_title = blocks.CharBlock(label="Заголовок блока занятий")
    faq = blocks.ListBlock(
        SnippetChooserBlock("core.FaqItem"), required=False, label="Вопросы из справочника",
    )
