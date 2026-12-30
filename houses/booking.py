"""Календарь и расчёт стоимости для блока бронирования на странице дома.

Цены берутся из админки (`HousePage.price_per_night` и сезонные правила).
Это предварительный расчёт, а не данные о доступности из PMS:
Контур подтвердил, что API бронирования не предоставляется. Реальную
доступность и итоговую стоимость гость проверяет в HotelWidget v2.

Считаем на сервере: сумма, которую видит гость, не должна зависеть от
того, что подставит в JS браузер.
"""

import calendar
from datetime import date, timedelta

from django.utils.dates import MONTHS
from django.utils.timezone import localdate

# Ограничиваем только горизонт предварительного расчёта.
MIN_NIGHTS = 1

# Сколько месяцев показывает панель. В макете их два, рядом.
MONTHS_SHOWN = 2

# Насколько далеко вперёд можно листать календарь.
MAX_MONTHS_AHEAD = 4


class NotConfigured(Exception):
    """Источник данных не настроен — работаем на локальных ценах."""


class LocalProvider:
    """Цены из админки, все даты свободны.

    Занятость сайту неоткуда взять без API PMS, и показывать
    выдуманную «занятость» хуже, чем не показывать никакой: гость
    поверит и уйдёт. Поэтому дни просто свободны, а окончательную
    доступность подтверждает виджет Контура.
    """

    def nightly_price(self, house, day):
        return house.nightly_price(day)

    def is_available(self, house, day):
        return True


class KonturProvider(LocalProvider):
    """Недоступный источник: Контур не предоставляет API бронирования."""

    def __init__(self, hotel_id):
        raise NotConfigured("Контур не предоставляет API бронирования; используйте виджет")


def get_provider(house=None):
    return LocalProvider()


def _today():
    return localdate()


def _parse(value):
    """Дата из строки `ГГГГ-ММ-ДД`. Мусор молча превращается в None:
    параметры приходят из адресной строки, и падать на них незачем."""
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def month_start(value=None):
    """Первое число месяца, с которого начинается календарь."""
    day = _parse(value) or _today()
    first = day.replace(day=1)
    today_first = _today().replace(day=1)
    # Назад в прошлое не листаем, слишком далеко вперёд — тоже
    if first < today_first:
        return today_first
    limit = _shift_month(today_first, MAX_MONTHS_AHEAD)
    return min(first, limit)


def _shift_month(first, delta):
    month = first.month - 1 + delta
    return date(first.year + month // 12, month % 12 + 1, 1)


def last_priced_day(today):
    month = _shift_month(today, MAX_MONTHS_AHEAD)
    return month.replace(day=min(today.day, calendar.monthrange(month.year, month.month)[1]))


def calendar_months(house, start=None, months=MONTHS_SHOWN, selection=None):
    """Сетка календаря на несколько месяцев.

    Возвращает список месяцев; в каждом — недели по семь ячеек, неделя
    начинается с понедельника. Дни соседних месяцев не выбрасываем, а
    помечаем `outside`: в макете они показаны бледными, а не пустыми.
    """
    first = month_start(start)
    provider = get_provider(house)
    today = _today()
    date_from, date_to = _range(selection)

    end = last_priced_day(today)
    result = []
    for offset in range(months):
        current = _shift_month(first, offset)
        if current > end:
            break
        result.append(
            {
                "year": current.year,
                "month": current.month,
                "title": f"{MONTHS[current.month]} {current.year}",
                "iso": current.isoformat(),
                "weeks": _weeks(house, provider, current, today, date_from, date_to, end),
            }
        )

    prev_month = _shift_month(first, -1)
    next_month = _shift_month(first, months)
    return {
        "months": result,
        "start": first.isoformat(),
        "prev": prev_month.isoformat() if prev_month >= today.replace(day=1) else "",
        "next_mobile": (
            _shift_month(first, 1).isoformat()
            if _shift_month(first, 1) <= _shift_month(today.replace(day=1), MAX_MONTHS_AHEAD)
            else ""
        ),
        "next": (
            next_month.isoformat()
            if next_month <= _shift_month(today.replace(day=1), MAX_MONTHS_AHEAD)
            else ""
        ),
    }


def _weeks(house, provider, first, today, date_from, date_to, end):
    weeks = []
    # Календарь Python по умолчанию начинает неделю с понедельника —
    # это же и в макете («Пн Вт Ср Чт Пт Сб Вс»).
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(first.year, first.month):
        cells = []
        for day in week:
            cells.append(
                {
                    "date": day,
                    "iso": day.isoformat(),
                    "day": day.day,
                    "outside": day.month != first.month,
                    "past": day < today,
                    "today": day == today,
                    "available": today <= day <= end and provider.is_available(house, day),
                    "price": provider.nightly_price(house, day) if day <= end else None,
                    "selected": day in (date_from, date_to),
                    "in_range": bool(
                        date_from and date_to and date_from < day < date_to
                    ),
                    # Края полосы: по ним CSS скругляет подсветку
                    # диапазона, иначе она обрубается посреди ячейки.
                    "range_start": bool(date_to and day == date_from),
                    "range_end": bool(date_from and day == date_to),
                }
            )
        weeks.append(cells)
    return weeks


def _range(selection):
    """Пара дат из чего угодно: словаря, кортежа или None."""
    if not selection:
        return None, None
    if isinstance(selection, dict):
        return _parse(selection.get("date_from")), _parse(selection.get("date_to"))
    date_from, date_to = selection
    return _parse(date_from), _parse(date_to)


class Rates:
    """Надбавки к цене домика. Одни на весь сайт, редактируются в
    настройках; значения по умолчанию совпадают с прайсом на 09.09."""

    guests_included = 2
    extra_guest_fee = 1000
    pet_small_fee = 1000
    pet_large_fee = 1500
    child_free_max_age = 6


def rates():
    """Настройки сайта, если они заведены. Без них считаем по умолчанию:
    расчёт не должен падать на пустой базе (тесты, первый запуск)."""
    from core.models import SiteSettings

    try:
        settings = SiteSettings.objects.first()
    except Exception:  # база ещё не мигрирована
        settings = None
    return settings or Rates


def quote(
    house,
    date_from=None,
    date_to=None,
    adults=None,
    children=0,
    pets=0,
    paid_children=0,
    pets_large=0,
):
    """Итог для правой карточки: ночей, гостей, сумма.

    Что считается платным гостем: взрослые и дети старше бесплатного
    возраста (`paid_children`). Счётчик «Дети» на странице дома — это
    дети младше 7 лет, они занимают место, но не оплачиваются;
    ребёнок постарше вводится взрослым. Отдельный `paid_children`
    оставлен для будущего ввода возраста — расчёт к нему уже готов.

    `pets_large` — питомцы выше 45 см в холке, у них своя ставка.
    Как спрашивать рост и возраст в интерфейсе, пока не решено
    (ждёт разбора модуля Контура), поэтому оба параметра
    необязательные и по умолчанию нулевые.

    Пока даты не выбраны, суммы нет — показывается цена «от». Ошибку
    отдаём текстом, чтобы её можно было показать и в шаблоне, и в JSON,
    не расходясь формулировками.
    """
    date_from = _parse(date_from)
    date_to = _parse(date_to)
    adults = _clamp(adults, 1, house.max_adults, default=min(2, house.max_adults))
    children = _clamp(children, 0, house.max_children, default=0)
    pets = _clamp(pets, 0, house.max_pets, default=0)
    paid_children = _clamp(paid_children, 0, children, default=0)
    pets_large = _clamp(pets_large, 0, pets, default=0)

    price = rates()
    # Платные гости: взрослые плюс дети, которым бесплатный возраст
    # уже не положен. Бесплатные дети место занимают, но не считаются.
    billable = adults + paid_children

    result = {
        "date_from": date_from.isoformat() if date_from else "",
        "date_to": date_to.isoformat() if date_to else "",
        "adults": adults,
        "children": children,
        "pets": pets,
        "paid_children": paid_children,
        "pets_large": pets_large,
        "guests": adults + children,
        "nights": 0,
        "total": None,
        "price_from": house.price_per_night or house.price_from or 0,
        "error": "",
        "notice": "",
    }

    if adults + children > house.capacity:
        result["error"] = f"В домике размещается до {house.capacity} гостей."
        return result

    if not (date_from and date_to):
        return result

    nights = (date_to - date_from).days
    if nights < MIN_NIGHTS:
        result["error"] = "Дата выезда должна быть позже даты заезда."
        return result
    today = _today()
    if date_from < today:
        result["error"] = "Заезд не может быть в прошлом."
        return result
    if date_to > last_priced_day(today):
        result["notice"] = "Расчёт доступен на четыре месяца вперёд. Другие даты уточните у администратора."
        return result
    if nights == 1 and (date_from.weekday() in (4, 5) or house.holiday_rate(date_from)):
        result["notice"] = "Одна ночь возможна, если между бронями осталось окно. Обычно заезд от двух ночей."
    if pets:
        result["notice"] += (" " if result["notice"] else "") + "Доплату за питомца уточните у администратора до бронирования."

    provider = get_provider(house)
    # Дополнительные гости оплачиваются за ночь, питомцы — разово за проживание.
    extra_guests = max(0, billable - price.guests_included)
    surcharge = extra_guests * price.extra_guest_fee
    pet_surcharge = (pets - pets_large) * price.pet_small_fee + pets_large * price.pet_large_fee

    total = 0
    for offset in range(nights):
        day = date_from + timedelta(days=offset)
        if not provider.is_available(house, day):
            result["error"] = "Часть выбранных дат занята."
            return result
        nightly = provider.nightly_price(house, day)
        if not nightly or nightly < 0:
            result["notice"] = "Стоимость выбранных дат уточните у администратора."
            return result
        total += nightly + surcharge

    result["nights"] = nights
    result["total"] = total + pet_surcharge
    return result


def _clamp(value, low, high, default):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(number, high))


def nights_label(nights):
    """«1 ночь», «2 ночи», «5 ночей» — русские окончания."""
    return _plural(nights, "ночь", "ночи", "ночей")


def guests_label(guests):
    return _plural(guests, "гость", "гостя", "гостей")


def _plural(number, one, few, many):
    tail = number % 100
    if 11 <= tail <= 14:
        word = many
    elif number % 10 == 1:
        word = one
    elif 2 <= number % 10 <= 4:
        word = few
    else:
        word = many
    return f"{number} {word}"
