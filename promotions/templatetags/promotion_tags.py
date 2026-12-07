"""Переносы стандартных предложений из макета Special Offers."""
import re

from django import template

register = template.Library()

DESCRIPTIONS = [
    'Дарим скидку в день рождения - 15%',
    'При бронировании 3-х дней:\nпятницы, субботы и воскресения,\nна пятницу действует скидка 50%',
    'От 3-х суток скидка 10%\nОт 5 суток - 15%\nОт 7 суток - 20%',
    'При бронировании русской бани\nот 3-х часов - баня рассчитывается\nпо тарифу 1 500Р/час',
    'При бронировании напрямую\nкомплимент от хозяев: набор\nфермерских продуктов или\nдополнительный час в бане',
    '4 дня по цене 3 в будние дни',
    'От 3-х суток скидка 10%\nОт 5 суток - 20%\nОт 7 суток - 25%',
]


def _break_spaces(text):
    """Скрытый на планшете <br> не должен склеивать соседние слова."""
    return re.sub(r'[ \t]*\n', ' \n', str(text))


def _key(text):
    """Ключ сравнения без пробелов.

    В базе описание лежит одной строкой без переносов — редактор их
    потерял («От 3-х суток скидка 10%От 5 суток - 20%…»), и сравнение по
    схлопнутым пробелам ничего не находило. Пробелы вырезаем целиком,
    тире всех начертаний приводим к дефису, «ё» к «е».
    """
    text = re.sub('[‐-―−]', '-', str(text))
    text = text.replace('ё', 'е').replace('Ё', 'Е')
    return re.sub(r'\s+', '', text).casefold()


DESCRIPTIONS_BY_KEY = {_key(text): text for text in DESCRIPTIONS}


@register.filter
def promotion_terms(value):
    return re.sub(r'\bпо\s+тарифу\b', 'по цене', str(value), flags=re.IGNORECASE)


@register.filter
def promotion_description(value):
    return _break_spaces(promotion_terms(DESCRIPTIONS_BY_KEY.get(_key(value), value)))


@register.filter
def mobile_promotion_description(value):
    text = DESCRIPTIONS_BY_KEY.get(_key(value), value)
    mobile_lines = {
        DESCRIPTIONS[1]: 'При бронировании 3-х дней: пятницы,\nсубботы и воскресения,\nна пятницу действует скидка 50%',
        DESCRIPTIONS[4]: 'При бронировании напрямую комплимент\nот хозяев: набор фермерских продуктов\nили дополнительный час в бане',
    }
    return _break_spaces(promotion_terms(mobile_lines.get(text, text)))
