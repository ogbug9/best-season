from wagtail import blocks
from wagtail.rich_text import RichText
from wagtail.images.blocks import ImageChooserBlock
from wagtail.snippets.blocks import SnippetChooserBlock

from core.detail_blocks import DetailPairListBlock


class GroupOccasionBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Повод")
    text = blocks.TextBlock(label="Описание")
    territory = SnippetChooserBlock("core.TerritoryItem", required=False, label="Карточка территории")
    image = ImageChooserBlock(required=False, label="Фото")


class GroupEditorialBlock(blocks.StructBlock):
    facts = DetailPairListBlock(required=False, label="Цифры и факты")
    timeline = DetailPairListBlock(required=False, label="Пример программы")
    checklist = blocks.ListBlock(blocks.CharBlock(), required=False, label="Чек-лист")
    occasions = blocks.ListBlock(GroupOccasionBlock(), required=False, label="Поводы")
    faq = blocks.ListBlock(SnippetChooserBlock("core.FaqItem"), required=False, label="Вопросы из FAQ")
    video_poster = ImageChooserBlock(required=False, label="Обложка видео")


class PartnerDirectionBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Направление")
    paragraphs = blocks.ListBlock(blocks.TextBlock(), label="Описание")
    offer = blocks.TextBlock(label="Что предлагаем")
    expect = blocks.TextBlock(label="Что включить в заявку")
    cta = blocks.CharBlock(label="Кнопка")
    image = ImageChooserBlock(required=False, label="Фото")
    image_alt = blocks.CharBlock(required=False, label="Описание фото")
    original_image = blocks.ChoiceBlock(
        choices=[
            ("partner-companies.jpg", "Компании и команды"),
            ("partner-retreats.jpg", "Ретриты"),
            ("partner-commercial-shoot.jpg", "Съёмки"),
            ("partner-workshops.jpg", "Мастер-классы"),
            ("partner-bloggers.jpg", "Блогеры"),
        ], required=False, label="Фото из исходного набора",
    )


class PartnerQuestionBlock(blocks.StructBlock):
    question = blocks.CharBlock(label="Вопрос")
    answer = blocks.RichTextBlock(features=["bold", "italic", "link", "ul", "ol"], label="Ответ")
    key = blocks.RegexBlock(r"\A[a-z0-9-]+\Z", label="Ключ вопроса")

    def get_form_state(self, value):
        # Старые версии страницы содержат декоративный HTML-перенос без
        # закрывающего слеша. Draftail принимает здесь только XHTML.
        answer = value.get("answer")
        if answer:
            source = answer.source.replace(
                '<br class="partner-reference-break">', '<br class="partner-reference-break"/>'
            )
            value = {**value, "answer": RichText(source)}
        return super().get_form_state(value)


class PartnerEditorialBlock(blocks.StructBlock):
    directions = blocks.ListBlock(PartnerDirectionBlock(), required=False, label="Направления")
    faq = blocks.ListBlock(PartnerQuestionBlock(), required=False, label="Вопросы")
    activities_page = blocks.PageChooserBlock(required=False, label="Страница активностей")
    media_kit_message = blocks.TextBlock(required=False, label="Текст запроса медиакита")


class RuleEditorialBlock(blocks.StructBlock):
    steps = DetailPairListBlock(required=False, label="Шаги бронирования")
    faq = blocks.ListBlock(SnippetChooserBlock("core.FaqItem"), required=False, label="Вопросы из FAQ")
    documents = blocks.ListBlock(blocks.PageChooserBlock(), required=False, label="Страницы документов")


class NewsletterPostBlock(blocks.StructBlock):
    date = blocks.DateBlock(label="Дата")
    title = blocks.CharBlock(label="Заголовок")
    text = blocks.TextBlock(label="Текст")
    url = blocks.URLBlock(label="Ссылка на публикацию")


class NewsletterEditorialBlock(blocks.StructBlock):
    diary = blocks.PageChooserBlock(page_type="core.DiaryIndexPage", required=False, label="Дневник")
    posts_limit = blocks.IntegerBlock(min_value=0, max_value=12, label="Показывать последних постов канала")
    highlights = blocks.ListBlock(NewsletterPostBlock(), required=False, label="Избранное из канала")
    rubrics = DetailPairListBlock(required=False, label="Рубрики")
