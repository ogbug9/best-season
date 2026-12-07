from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock

from core.gallery_content import LOCATIONS, SEASONS
from core.things_blocks import PackingItemBlock


class EditorialLinkBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Подпись ссылки")
    url = blocks.URLBlock(label="Адрес")


class RouteOriginBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Подпись ссылки")
    origin = blocks.CharBlock(label="Откуда ехать")
    url = blocks.URLBlock(required=False, label="Свой адрес маршрута")


class TrainOptionBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Название")
    time = blocks.CharBlock(label="Время в дороге")
    price = blocks.CharBlock(label="Цена")
    then = blocks.TextBlock(label="Как продолжить путь")
    note = blocks.TextBlock(required=False, label="Примечание")
    links = blocks.ListBlock(EditorialLinkBlock(), required=False, label="Источники")


class DirectionsEditorialBlock(blocks.StructBlock):
    routes = blocks.ListBlock(RouteOriginBlock(), required=False, label="Из каких городов ехать")
    road_tips = blocks.ListBlock(blocks.TextBlock(), required=False, label="Советы автомобилистам")
    trains = blocks.ListBlock(TrainOptionBlock(), required=False, label="Варианты поездки на поезде")
    packing = blocks.ListBlock(PackingItemBlock(), required=False, label="Что взять с собой")


class GalleryEditorialCardBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Заголовок")
    description = blocks.TextBlock(label="Описание")
    image = ImageChooserBlock(required=False, label="Фото вместо первого подходящего кадра")


class GallerySeasonCardBlock(GalleryEditorialCardBlock):
    key = blocks.ChoiceBlock(choices=[(code, title) for code, title, _ in SEASONS], label="Сезон")


class GalleryLocationCardBlock(GalleryEditorialCardBlock):
    key = blocks.ChoiceBlock(choices=[(code, title) for code, title, _ in LOCATIONS], label="Локация")


class GalleryEditorialBlock(blocks.StructBlock):
    seasons_title = blocks.CharBlock(label="Заголовок сезонов")
    seasons_lead = blocks.TextBlock(label="Вступление к сезонам")
    seasons = blocks.ListBlock(GallerySeasonCardBlock(), required=False, label="Карточки сезонов")
    locations_title = blocks.CharBlock(label="Заголовок локаций")
    locations_lead = blocks.TextBlock(label="Вступление к локациям")
    locations = blocks.ListBlock(GalleryLocationCardBlock(), required=False, label="Карточки локаций")
