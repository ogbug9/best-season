"""Подсказки для сверки обращений с календарём администратора."""

from django.db.models import OuterRef, Subquery

from .models import FormSubmission, FormType, SubmissionStatus


def can_view_submissions(user):
    return user.has_perm("forms.view_formsubmission") or user.has_perm("forms.change_formsubmission")


def with_related_request(queryset):
    # День выезда свободен для нового заезда. Заявки остаются заявками,
    # включая обработанные: занятость подтверждается только в Контуре.
    matches = (
        FormSubmission.objects.filter(
            form_type=FormType.FALLBACK,
            house_id=OuterRef("house_id"),
            date_from__lt=OuterRef("date_to"),
            date_to__gt=OuterRef("date_from"),
        )
        .exclude(pk=OuterRef("pk"))
        .exclude(status=SubmissionStatus.SPAM)
        .exclude(topic=FormSubmission.HOURLY_TOPIC)
        .order_by("-created_at", "-pk")
    )
    return queryset.annotate(related_request_id=Subquery(matches.values("pk")[:1]))


def review_hint(submission):
    if submission.form_type != FormType.FALLBACK or submission.status == SubmissionStatus.SPAM:
        return ""
    if submission.topic == FormSubmission.HOURLY_TOPIC:
        return "Сверить время"
    if not submission.house_id or not submission.date_from or not submission.date_to:
        return "Уточнить дом и даты"
    if submission.related_request_id:
        return f"Пересечение с заявкой №{submission.related_request_id}"
    return "Сверить с Контуром"
