"""Выгрузка заявок в CSV — п. 7.5 ТЗ.

Отдельной вьюхой, а не готовым плагином: набор колонок должен точно
совпадать с тем, что мы храним, включая версию согласия и UTM. Файл
отдаётся с BOM, иначе Excel открывает кириллицу кракозябрами, а заказчик
будет смотреть заявки именно в нём.
"""

import csv
from io import BytesIO

from django.core.exceptions import PermissionDenied
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import FormSubmission, PartnerAttachment
from .reconciliation import can_view_submissions, review_hint, with_related_request


def download_attachment(request, pk):
    if not can_view_submissions(request.user):
        raise PermissionDenied
    attachment = get_object_or_404(PartnerAttachment, pk=pk)
    response = FileResponse(BytesIO(attachment.content), as_attachment=True, filename=attachment.name,
                            content_type="application/octet-stream")
    response["Cache-Control"] = "private, no-store"
    return response

COLUMNS = [
    ("created_at", "Получена"),
    ("form_type", "Тип формы"),
    ("status", "Статус"),
    ("name", "Имя"),
    ("phone", "Телефон"),
    ("email", "Почта"),
    ("house", "Дом"),
    ("date_from", "Заезд"),
    ("date_to", "Выезд"),
    ("guests", "Гостей"),
    ("message", "Сообщение"),
    ('topic', 'Тема заявки'),
    ("source_url", "Страница"),
    ("utm_source", "utm_source"),
    ("utm_medium", "utm_medium"),
    ("utm_campaign", "utm_campaign"),
    ("consent_given", "Согласие"),
    ("consent_version", "Версия согласия"),
    ("consent_at", "Дата согласия"),
    ("notified_at", "Уведомление отправлено"),
    ("pk", "№ заявки"),
    ("review", "Сверка дат"),
    ("telegram_notified_at", "Telegram принял сообщение"),
    ("email_notified_at", "Письмо отправлено"),
]


def _csv_cell(value):
    # Табличные редакторы могут выполнить текст гостя как формулу.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value if value is not None else ""


def export_csv(request):
    if not can_view_submissions(request.user):
        raise PermissionDenied
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Cache-Control"] = "private, no-store"
    stamp = timezone.localtime().strftime("%Y-%m-%d")
    response["Content-Disposition"] = f'attachment; filename="zayavki-{stamp}.csv"'
    response.write("﻿")  # BOM для Excel

    writer = csv.writer(response, delimiter=";")
    writer.writerow([title for _, title in COLUMNS])

    queryset = with_related_request(FormSubmission.objects.select_related("house")).order_by("-created_at")
    for item in queryset:
        row = []
        for field, _ in COLUMNS:
            value = getattr(item, field, "")
            if field == "form_type":
                value = item.get_form_type_display()
            elif field == "status":
                value = item.get_status_display()
            elif field == "house":
                value = item.house.title if item.house else ""
            elif field == "review":
                value = review_hint(item)
            elif field == "consent_given":
                value = "да" if item.consent_given else "нет"
            elif hasattr(value, "strftime"):
                value = timezone.localtime(value).strftime("%d.%m.%Y %H:%M") if field.endswith("_at") else value.strftime("%d.%m.%Y")
            row.append(_csv_cell(value))
        writer.writerow(row)

    return response
