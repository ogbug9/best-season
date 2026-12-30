from django.db.models import Prefetch
from django.urls import path, reverse
from django.utils.html import format_html_join
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.admin.ui.tables import Column
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import IndexView, InspectView, SnippetViewSet

from .admin_views import download_attachment, export_csv

from .models import FormSubmission, PartnerAttachment
from .reconciliation import can_view_submissions, review_hint, with_related_request


def attachment_links(submission):
    return format_html_join(
        ", ", '<a href="{}">{}</a>',
        ((reverse("forms_download_attachment", args=[attachment.pk]), attachment.name)
         for attachment in submission.attachments.all()),
    )


class SubmissionIndexView(IndexView):
    any_permission_required = ("view", "change")


NOTIFICATION_LABELS = {
    "notified_at": "Уведомление отправлено",
    "telegram_notified_at": "Telegram принял сообщение",
    "email_notified_at": "Письмо отправлено",
}


def missing_value(field_name):
    # В старых заявках отметка может отсутствовать даже после отправки.
    return "Нет отметки об отправке" if field_name in NOTIFICATION_LABELS else "—"


class SubmissionReadOnlyPanel(FieldPanel):
    def format_value_for_display(self, value):
        if value is None:
            return missing_value(self.field_name)
        return super().format_value_for_display(value)


class SubmissionInspectView(InspectView):
    any_permission_required = ("view", "change")

    def get_field_label(self, field_name, field):
        return NOTIFICATION_LABELS.get(field_name) or super().get_field_label(field_name, field)

    def get_field_display_value(self, field_name, field):
        if field is not None and field.null and field.value_from_object(self.object) is None:
            return missing_value(field_name)
        return super().get_field_display_value(field_name, field)


class FormSubmissionViewSet(SnippetViewSet):
    """Список заявок в админке — п. 7.5 ТЗ.

    Заявки приходят с сайта, поэтому создавать их руками не нужно:
    редактор только просматривает и меняет статус. Данные отправителя
    доступны на чтение, редактирование полей ПД не предполагается.
    """

    model = FormSubmission
    icon = "mail"
    menu_label = "Заявки"
    menu_order = 200
    add_to_admin_menu = True
    index_view_class = SubmissionIndexView
    inspect_view_class = SubmissionInspectView
    inspect_view_enabled = True
    inspect_view_fields_exclude = ["request_key"]
    copy_view_enabled = False

    list_display = [
        # Wagtail строит ссылку с учётом прав только для имени поля в первой колонке.
        "id", "created_at", "form_type",
        Column("review", label="Сверка дат", accessor=review_hint),
        "topic", "name", "phone", "status",
        Column("attachments", label="Файлы", accessor=attachment_links),
    ]
    list_filter = ["form_type", "status", "created_at"]
    search_fields = ["name", "phone", "email", "topic", "message"]
    ordering = ["-created_at"]

    def get_queryset(self, request):
        return with_related_request(FormSubmission.objects.all()).prefetch_related(
            Prefetch("attachments", queryset=PartnerAttachment.objects.only("submission_id", "name")),
        )

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("status"),
                FieldPanel("form_type", read_only=True),
                FieldPanel("created_at", read_only=True),
                *(
                    SubmissionReadOnlyPanel(name, read_only=True, heading=label)
                    for name, label in NOTIFICATION_LABELS.items()
                ),
            ],
            heading="Обработка",
        ),
        MultiFieldPanel(
            [
                FieldPanel("name", read_only=True),
                FieldPanel("phone", read_only=True),
                FieldPanel("email", read_only=True),
                FieldPanel("message", read_only=True),
                FieldPanel("topic", read_only=True),
            ],
            heading="Контакт",
        ),
        MultiFieldPanel(
            [
                SubmissionReadOnlyPanel("house", read_only=True),
                SubmissionReadOnlyPanel("event", read_only=True),
                SubmissionReadOnlyPanel("date_from", read_only=True),
                SubmissionReadOnlyPanel("date_to", read_only=True),
                SubmissionReadOnlyPanel("guests", read_only=True),
            ],
            heading="Детали заявки",
        ),
        MultiFieldPanel(
            [
                FieldPanel("source_url", read_only=True),
                FieldPanel("utm_source", read_only=True),
                FieldPanel("utm_medium", read_only=True),
                FieldPanel("utm_campaign", read_only=True),
            ],
            heading="Источник",
        ),
        MultiFieldPanel(
            [
                FieldPanel("consent_given", read_only=True),
                FieldPanel("consent_version", read_only=True),
                SubmissionReadOnlyPanel("consent_at", read_only=True),
            ],
            heading="Согласие на обработку ПД",
        ),
    ]


register_snippet(FormSubmissionViewSet)


@hooks.register("register_admin_urls")
def forms_admin_urls():
    return [
        path("zayavki/export/", export_csv, name="forms_export_csv"),
        path("zayavki/attachment/<int:pk>/", download_attachment, name="forms_download_attachment"),
    ]


class SubmissionExportMenuItem(MenuItem):
    def is_shown(self, request):
        return can_view_submissions(request.user)


@hooks.register("register_admin_menu_item")
def forms_export_menu():
    """Отдельный пункт меню: выгрузка заявок в CSV — требование п. 7.5 ТЗ."""
    return SubmissionExportMenuItem(
        "Выгрузить заявки",
        reverse("forms_export_csv"),
        icon_name="download",
        order=210,
    )
