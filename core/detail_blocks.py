from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from core.dop_content import MONTHS


class DetailPairBlock(blocks.StructBlock):
    title = blocks.TextBlock(label="Название")
    text = blocks.TextBlock(label="Текст")


class DetailPairListBlock(blocks.ListBlock):
    def __init__(self, **kwargs):
        super().__init__(DetailPairBlock(), **kwargs)


class DetailSportBlock(DetailPairBlock):
    icon = blocks.CharBlock(label="Значок", max_length=12)


class DetailCraftBlock(DetailSportBlock):
    note = blocks.CharBlock(label="Примечание")


class DetailComparisonBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Характеристика")
    sauna = blocks.CharBlock(label="Сауна")
    banya = blocks.CharBlock(label="Баня")


class DetailSeasonBlock(blocks.StructBlock):
    month = blocks.IntegerBlock(min_value=1, max_value=12, label="Месяц")
    text = blocks.TextBlock(label="Описание")


class DetailRelatedBlock(blocks.StructBlock):
    page = blocks.PageChooserBlock(label="Страница")
    label = blocks.CharBlock(required=False, label="Подпись")
    image = ImageChooserBlock(required=False, label="Фото карточки")


class DetailEditorialBlock(blocks.StructBlock):
    tagline = blocks.CharBlock(required=False, label="Надзаголовок")
    use_custom_photos = blocks.BooleanBlock(required=False, label="Использовать свой набор фото")
    photos = blocks.ListBlock(ImageChooserBlock(), required=False, max_num=5, label="Фото галереи")
    related = blocks.ListBlock(DetailRelatedBlock(), required=False, label="Связанные страницы")
    linked_faq = blocks.ListBlock(
        SnippetChooserBlock("core.FaqItem"), required=False, label="Вопросы из справочника",
    )
    faq = DetailPairListBlock(required=False, label="Вопросы этой страницы")
    months = blocks.MultipleChoiceBlock(
        choices=[(str(index), month) for index, month in enumerate(MONTHS, 1)],
        required=False, label="Месяцы сезона",
    )
    sections = blocks.StreamBlock([
        ("facts", DetailPairListBlock(label="Факты")),
        ("route", DetailPairListBlock(label="Этапы маршрута")),
        ("evening", DetailPairListBlock(label="Расписание вечера")),
        ("animals", DetailPairListBlock(label="Животные: значок и название")),
        ("gifts", DetailPairListBlock(label="Варианты подарка")),
        ("crafts", blocks.ListBlock(DetailCraftBlock(), label="Мастер-классы")),
        ("sports", blocks.ListBlock(DetailSportBlock(), label="Виды спорта")),
        ("versus", blocks.ListBlock(DetailComparisonBlock(), label="Сравнение сауны и бани")),
        ("year", blocks.ListBlock(DetailSeasonBlock(), label="Описание по месяцам")),
        ("from_farm", blocks.ListBlock(blocks.CharBlock(), label="Продукты фермы")),
        ("occasions", blocks.ListBlock(blocks.CharBlock(), label="Поводы для подарка")),
        ("pack", blocks.ListBlock(blocks.CharBlock(), label="Что взять")),
        ("chips", blocks.ListBlock(blocks.CharBlock(), label="Особенности услуги")),
        ("steps", DetailPairListBlock(label="Шаги услуги")),
        ("season", blocks.CharBlock(label="Доступность по сезону")),
        ("capacity", blocks.IntegerBlock(min_value=1, label="Вместимость площадки")),
        ("sky", blocks.TextBlock(label="Текст про звёздное небо")),
    ], required=False, label="Материалы страницы")


class PetMeterBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Характеристика")
    level = blocks.IntegerBlock(min_value=1, max_value=5, label="Уровень от 1 до 5")


class PetProfileBlock(blocks.StructBlock):
    show_in_list = blocks.BooleanBlock(required=False, default=True, label="Показывать в списке питомцев")
    accusative = blocks.CharBlock(label="Имя в фразе «погладить …»")
    instrumental = blocks.CharBlock(label="Имя в фразе «познакомиться с …»")
    image = ImageChooserBlock(required=False, label="Фото")
    traits = blocks.ListBlock(blocks.CharBlock(), required=False, label="Черты характера")
    motto = blocks.CharBlock(label="Девиз")
    meters = blocks.ListBlock(PetMeterBlock(), required=False, label="Характеристики")
    likes = blocks.ListBlock(blocks.CharBlock(), required=False, label="Что любит")
    story = blocks.ListBlock(blocks.TextBlock(), required=False, label="История")
