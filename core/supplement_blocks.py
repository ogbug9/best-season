from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from core.detail_blocks import DetailPairListBlock


class StoryBlock(blocks.StructBlock):
    kicker = blocks.CharBlock(required=False, label="Надзаголовок")
    title = blocks.TextBlock(label="Заголовок")
    lead = blocks.TextBlock(label="Вступление")
    paras = blocks.ListBlock(blocks.TextBlock(), min_num=1, label="Абзацы")
    facts = DetailPairListBlock(required=False, label="Факты")
    quote = blocks.TextBlock(required=False, label="Цитата")
    attribution = blocks.CharBlock(required=False, label="Автор цитаты")
    source_label = blocks.CharBlock(required=False, label="Подпись источника")
    source_url = blocks.URLBlock(required=False, label="Ссылка на источник")


class SupplementNoteBlock(blocks.StructBlock):
    title = blocks.TextBlock(label="Заголовок")
    text = blocks.TextBlock(required=False, label="Текст")


class SupplementHookBlock(SupplementNoteBlock):
    kicker = blocks.CharBlock(required=False, label="Надзаголовок")
    cta = blocks.BooleanBlock(required=False, label="Кнопка бронирования")
    guide_cta = blocks.BooleanBlock(required=False, label="Кнопка путеводителя")


class SupplementPhotoBlock(blocks.StructBlock):
    image = ImageChooserBlock(required=False, label="Фото из медиатеки")
    territory = SnippetChooserBlock("core.TerritoryItem", required=False, label="Фото карточки территории")


class SupplementCollageBlock(SupplementNoteBlock):
    kicker = blocks.CharBlock(required=False, label="Надзаголовок")
    photos = blocks.ListBlock(SupplementPhotoBlock(), min_num=1, max_num=3, label="Фото")
    flip = blocks.BooleanBlock(required=False, label="Обратный порядок колонок")


class SupplementCompareBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Заголовок")
    rows = DetailPairListBlock(label="Строки")


class SupplementPathBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Заголовок")
    steps = DetailPairListBlock(label="Шаги")


SUPPLEMENT_BLOCKS = [
    ("hook", SupplementHookBlock(label="Вводный блок")),
    ("numbers", DetailPairListBlock(label="Цифры")),
    ("collage", SupplementCollageBlock(label="Коллаж")),
    ("marquee", blocks.ListBlock(blocks.CharBlock(), min_num=1, label="Бегущая строка")),
    ("note", SupplementNoteBlock(label="Совет")),
    ("compare", SupplementCompareBlock(label="Сравнение")),
    ("path", SupplementPathBlock(label="Шаги")),
    ("now", blocks.StaticBlock(label="Что сейчас в сезоне")),
    ("radius", blocks.StaticBlock(label="Время в дороге")),
]
