"""Приём заявок.

Одна вьюха на все типы форм: тип приходит в адресе, набор полей и правила
берутся из соответствующего класса формы. Так не расползается логика
сохранения, UTM и согласия — она описана в одном месте.
"""

import hashlib
import logging
import re

from django.core.cache import cache
from django.utils import timezone
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from django.views.decorators.http import require_POST
from wagtail.models import Site

from .forms import FORM_CLASSES
from .models import FormType
from .notifications import notify
from core.guest_content import published_topic_choices

logger = logging.getLogger(__name__)
delivery_log = logging.getLogger("forms.delivery")

# Ограничение частоты вместо капчи — п. 7 ТЗ.
RATE_LIMIT_COUNT = 5
RATE_LIMIT_WINDOW = 60 * 60  # час


def _client_key(request):
    """Ключ ограничения частоты.

    IP не сохраняется — только его хеш и только в кеше на час. По разделу 11
    ТЗ мы храним минимум персональных данных, а адрес посетителя к заявке
    отношения не имеет.

    Оговорка: стандартный кеш живёт в памяти процесса, а gunicorn запускает
    несколько воркеров, поэтому фактический лимит кратен их числу. Это
    осознанный размен: основную работу делает ловушка honeypot, а поднимать
    ради счётчика отдельное хранилище — лишняя точка отказа при передаче
    проекта (п. 10.15).
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")
    digest = hashlib.sha256(f"bs-form:{ip}".encode()).hexdigest()[:32]
    return f"form-rate:{digest}"


def _rate_limited(request):
    """Проверяет лимит, но НЕ увеличивает счётчик.

    Счётчик растёт только после успешно принятой заявки (см. _count_submission).
    Иначе гость, который трижды ошибся в поле и исправлял, выбирал бы свой
    лимит на ровном месте и упирался в отказ — а форма заявки на сайте
    для того и стоит, чтобы её отправляли.
    """
    return cache.get(_client_key(request), 0) >= RATE_LIMIT_COUNT


def _count_submission(request):
    key = _client_key(request)
    cache.set(key, cache.get(key, 0) + 1, RATE_LIMIT_WINDOW)


def _consent_version(request):
    """Версия текста согласия, действующая на момент отправки.

    Хранится вместе с заявкой: раздел 11 ТЗ требует, чтобы факт согласия
    фиксировался с датой и версией текста, под которым его дали.
    """
    try:
        from core.models import SiteSettings

        site = Site.find_for_request(request)
        return SiteSettings.for_site(site).consent_version
    except Exception:
        logger.exception("Не удалось определить версию текста согласия")
        return ""


@require_POST
def submit(request, form_type):
    if form_type not in FORM_CLASSES:
        raise Http404("Неизвестный тип формы")

    wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    back_to = request.POST.get("source_url") or "/"
    if not url_has_allowed_host_and_scheme(back_to, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        back_to = "/"
    def outcome_url(status):
        parts = urlsplit(back_to)
        query = [(k, v) for k, v in parse_qsl(parts.query) if k != "form" and (status != "ok" or k != "ft")]
        query.append(("form", status))
        if status == "ok":
            query.append(("ft", form_type))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))

    def fallback_response(form, status, message=""):
        return render(request, "forms/request_result.html", {
            "form": form, "form_type": form_type, "back_to": back_to,
            "result_message": message,
        }, status=status)

    if _rate_limited(request):
        message = "Слишком много заявок подряд. Позвоните нам — так быстрее."
        if wants_json:
            return JsonResponse({"ok": False, "error": message}, status=429)
        if form_type in (FormType.FALLBACK, FormType.CERTIFICATE):
            return fallback_response(FORM_CLASSES[form_type](request.POST), 429, message)
        return redirect(outcome_url("rate"))

    form_class = FORM_CLASSES[form_type]
    choices = {}
    if form_type in (FormType.GROUP, FormType.PARTNER):
        choices["topic_choices"] = published_topic_choices(form_type, request)
    form = form_class(request.POST, request.FILES, **choices)

    if not form.is_valid():
        if wants_json:
            return JsonResponse({"ok": False, "errors": form.errors}, status=400)
        return fallback_response(form, 400)

    save = form.save_once if form_type == FormType.FALLBACK else form.save
    submission = save(request=request, consent_version=_consent_version(request))
    repeated = submission is None
    if not repeated:
        _count_submission(request)
        notify(submission)

    if not wants_json or form_type != FormType.FALLBACK:
        request.session['bs_form_success'] = {
            'type': form_type, 'path': urlsplit(back_to).path or '/', 'repeated': repeated,
        }
    if wants_json:
        result = {"ok": True}
        if repeated:
            result["repeated"] = True
        if form_type != FormType.FALLBACK:
            result["redirect"] = outcome_url("ok")
        return JsonResponse(result)
    return redirect(outcome_url("ok"))


def form_types():
    return [choice[0] for choice in FormType.choices]


# Как часто владельцу может приходить сообщение о недоступности виджета.
# Час выбран не случайно: если Контур лежит, о нём сообщат все посетители
# сразу, и без этого ограничения владелец получит сотню одинаковых
# уведомлений вместо одного.
WIDGET_ERROR_NOTIFY_WINDOW = 60 * 60
WIDGET_ERROR_RETRY_WINDOW = 60


@require_POST
def widget_error(request):
    """Сбой виджета Контура — п. 5.6.4 ТЗ: событие логируется, владельцу
    приходит уведомление в Telegram.

    Отвечаем всегда успехом: это служебный сигнал, и никакая неполадка
    здесь не должна отражаться на госте — он в этот момент уже видит
    резервную форму заявки.
    """
    reason = request.POST.get("reason")
    if reason not in {"script_load_failed", "widget_error", "hotelwidget_undefined",
                      "container_not_visible", "init_exception", "hotel_id_missing", "timeout_5s"}:
        reason = "unknown"
    page = request.POST.get("page", "")
    if page != "/":
        from wagtail.models import Site

        # Принимаем только опубликованный путь. В произвольном slug могут
        # оказаться имя или номер телефона даже без строки запроса.
        site = Site.find_for_request(request) if re.fullmatch(r"/[a-z0-9/_-]{1,198}/", page) else None
        if not site or not site.root_page.get_descendants().live().public().filter(
            url_path=site.root_page.url_path + page[1:]
        ).exists():
            page = "—"
    entry_point = request.POST.get("entry_point", "")
    if entry_point not in {"1", "2", "3", "4", "5", "6", "7", "8", "events"}:
        entry_point = "—"
    source = {"home-search": "поиск на главной", "home-cta": "кнопка под блоком на главной"}.get(
        request.POST.get("source"), "")
    phase = {"loading": "загрузка", "init": "запуск", "render": "отрисовка",
             "active": "после открытия"}.get(request.POST.get("phase"), "неизвестно")
    status = request.POST.get("status", "")
    if reason != "widget_error" or not re.fullmatch(r"[45][0-9]{2}", status):
        status = "—"
    logger.error("Контур: %s page=%s entry=%s source=%s phase=%s status=%s",
                 reason, page, entry_point, source, phase, status)

    if cache.add("kontur-widget-error-notified", True, WIDGET_ERROR_NOTIFY_WINDOW):
        from .notifications import send_service_message

        sent = send_service_message(
            "[Сайт] ⚠️ Сбой виджета бронирования\n"
            f"Время сигнала: {timezone.localtime():%d.%m.%Y %H:%M:%S %Z}\n"
            f"Причина: {reason}\nЭтап: {phase}\nСтатус виджета: {status}\n"
            f"Страница: {page}\nТочка входа: {entry_point} {source}\n\n"
            "Открыта резервная форма заявки. Если сбой произошёл при оформлении, "
            "проверьте наличие брони в Контуре до повторного создания."
        )
        cache.set("kontur-widget-error-notified", True,
                  WIDGET_ERROR_NOTIFY_WINDOW if sent else WIDGET_ERROR_RETRY_WINDOW)
        delivery_log.info("widget_alert telegram_accepted=%s", sent)
    else:
        delivery_log.info("widget_alert skipped=throttled")

    return JsonResponse({"ok": True})
