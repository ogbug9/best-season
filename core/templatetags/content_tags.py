import json
from pathlib import Path
from django import template
from django.db import DatabaseError
from django.utils.html import conditional_escape, format_html, format_html_join, strip_tags
from django.utils.safestring import mark_safe

register = template.Library()
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULTS = {}
for filename in ("interface_text.json", "form_copy.json", "public_copy.json"):
    DEFAULTS.update(json.loads((DATA_DIR / filename).read_text(encoding="utf-8")))


def texts(request):
    if request is None:
        from core.models import InterfaceText
        try:
            return dict(InterfaceText.objects.values_list('key', 'text'))
        except DatabaseError:
            return {}
    if not hasattr(request, '_bs_interface_texts'):
        from core.models import InterfaceText
        try:
            request._bs_interface_texts = dict(InterfaceText.objects.values_list('key', 'text'))
        except DatabaseError:
            request._bs_interface_texts = {}
    return request._bs_interface_texts


def value(request, key, default=''):
    return texts(request).get(key, DEFAULTS.get(key, {}).get('text', default))


# Служебные пометки сида и админки, которые гость видеть не должен.
PLACEHOLDER_MARKERS = ('Текст ожидается от заказчика', 'берутся из настроек сайта')
PLACEHOLDER_VALUES = {'описание', 'уточняется'}


@register.filter
def filled(value):
    """Пустая строка вместо незаполненного поля или служебной пометки."""
    text = ' '.join(strip_tags(str(value or '')).split())
    if (not text or text.lower().rstrip('.') in PLACEHOLDER_VALUES
            or any(marker in text for marker in PLACEHOLDER_MARKERS)):
        return ''
    return value


@register.simple_tag(takes_context=True)
def cms_text(context, key):
    # Escape plain text; line breaks are the only supported formatting.
    # Без request (страница 500) тексты берутся из базы или из значений по умолчанию.
    return mark_safe(str(conditional_escape(value(context.get('request'), key))).replace('\n', '<br>'))


@register.simple_tag(takes_context=True)
def cms_label(context, key):
    """Render plain copy in the existing markup."""
    return value(context.get("request"), key)


@register.simple_tag(takes_context=True)
def form_copy(context, placement, field, fallback=""):
    request = context.get("request")
    if placement:
        return value(request, f"form-{placement}-{field}", fallback)
    return fallback


@register.simple_tag
def legal_table(value):
    """Plain cells, real spans and source column labels for mobile reflow."""
    rows = value.get('data', [])
    headers = rows[0] if rows and value.get('first_row_is_table_header') else []
    spans, covered = {}, set()
    for merge in value.get('mergeCells', []):
        row, col = merge['row'], merge['col']
        rowspan, colspan = merge['rowspan'], merge['colspan']
        spans[(row, col)] = (rowspan, colspan)
        covered.update((r, c) for r in range(row, row+rowspan) for c in range(col, col+colspan) if (r, c) != (row, col))
    rendered = []
    for row_index, row in enumerate(rows):
        cells = []
        for col_index, cell in enumerate(row):
            if (row_index, col_index) in covered:
                continue
            tag = 'th' if (headers and row_index == 0) or (value.get('first_col_is_header') and col_index == 0) else 'td'
            rowspan, colspan = spans.get((row_index, col_index), (1, 1))
            label = headers[col_index] if headers and col_index < len(headers) else ''
            text = mark_safe(str(conditional_escape(cell or '')).replace('\n', '<br>'))
            scope = format_html(' scope="{}"', 'col' if headers and row_index == 0 else 'row') if tag == 'th' else ''
            cells.append(format_html('<{}{} rowspan="{}" colspan="{}" data-label="{}">{}</{}>', mark_safe(tag), scope, rowspan, colspan, label, text, mark_safe(tag)))
        rendered.append(format_html('<tr>{}</tr>', format_html_join('', '{}', ((cell,) for cell in cells))))
    heading = format_html('<thead>{}</thead>', rendered[0]) if headers else ''
    body = rendered[1:] if headers else rendered
    caption = format_html('<caption>{}</caption>', value['table_caption']) if value.get('table_caption') else ''
    return format_html('<table>{}{}<tbody>{}</tbody></table>', caption, heading, format_html_join('', '{}', ((row,) for row in body)))


@register.simple_tag
def video_clip(slot):
    """Опубликованный ролик для места или None — тогда выводится заглушка."""
    if not slot:
        return None
    from core.models import VideoClip
    try:
        return VideoClip.objects.select_related("file", "poster").filter(slot=slot, is_published=True).first()
    except DatabaseError:
        return None



@register.inclusion_tag('includes/page_story.html')
def page_story(key):
    """Тексты-рассказы страниц без макетов (core/dop_stories.py)."""
    from core.dop_content import SRC
    from core.dop_stories import STORIES
    from core.models import PageSupplement
    from core.supplement_content import editorial_stories

    record = PageSupplement.objects.filter(scope_key=key).first()
    if record is not None:
        return {"stories": editorial_stories(record)}
    stories = [{**story, 'link': SRC.get(story.get('source'))} for story in STORIES.get(key, [])]
    return {'stories': stories}


@register.inclusion_tag('includes/page_extras.html')
def page_extras(key, slot='after'):
    """Дополнительные блоки страницы без макета (core/dop_extras.py)."""
    from core.dop_extras import blocks_for
    from core.models import PageSupplement
    from core.supplement_content import editorial_extras

    try:
        record = PageSupplement.objects.filter(scope_key=key).first()
        if record is not None:
            stream = record.top_sections if slot == "top" else record.after_sections
            return {"blocks": editorial_extras(stream), "key": key, "slot": slot}
        return {'blocks': blocks_for(key, slot), 'key': key, 'slot': slot}
    except DatabaseError:
        return {'blocks': [], 'key': key, 'slot': slot}


@register.inclusion_tag('includes/page_play.html')
def page_play(key):
    """Игры 09.10 на прежних страницах без макета (core/temp_more.PLAY_OLD)."""
    from core.temp_pages import play_for

    return {'blocks': play_for(key)}


@register.inclusion_tag('includes/guest_quote.html')
def guest_quote(phrase, label='Говорят гости'):
    """Опубликованный отзыв целиком, фраза по теме страницы выделена.

    Нет такого отзыва (сняли с публикации, переписали) — блок не выводится.
    """
    from wagtail.models import Page
    from reviews.models import Review

    try:
        review = (Review.objects.filter(is_published=True, text__icontains=phrase)
                  .select_related('house').first())
    except DatabaseError:
        review = None
    if not review:
        return {'review': None}
    start = review.text.lower().find(phrase.lower())
    end = start + len(phrase)
    reviews_page = Page.objects.live().filter(slug='otzyvy').first()
    return {'review': review, 'label': label, 'before': review.text[:start],
            'match': review.text[start:end], 'after': review.text[end:],
            'reviews_url': reviews_page.url if reviews_page else ''}


@register.inclusion_tag('includes/ask_chips.html', takes_context=True)
def ask_chips(context, key, title='Спросите нас в Telegram'):
    """Готовые вопросы: нажатие открывает чат с уже набранным текстом."""
    from core.dop_content import ASK_QUESTIONS
    from core.models import SiteSettings
    from core.templatetags.marketing_tags import marketing_url

    request = context.get('request')
    try:
        settings = SiteSettings.for_request(request) if request else SiteSettings.objects.first()
    except DatabaseError:
        settings = None
    telegram = settings and (settings.telegram_chat_url or settings.telegram_url)
    if not telegram:
        return {'questions': []}
    questions = [(text, marketing_url(telegram, f'ask_{key}', f'Здравствуйте! {text}'))
                 for text in ASK_QUESTIONS.get(key, [])]
    return {'questions': questions, 'title': title}


@register.simple_tag
def house_teasers():
    """Опубликованные домики для страницы 404: название, фото, цена от."""
    from houses.models import HousePage

    try:
        return list(HousePage.objects.live().public().select_related('hero_image').order_by('path')[:4])
    except DatabaseError:
        return []
