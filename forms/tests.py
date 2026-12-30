"""Проверки форм — раздел 7 и раздел 11 ТЗ.

Каждая проверка привязана к требованию, которое смотрят на приёмке:
согласие без предзаполнения, honeypot и рейт-лимит вместо капчи,
уведомления, выгрузка в CSV, минимальный состав персональных данных.
"""

import csv
import io
import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from wagtail.models import Page, Site

from core.models import SiteSettings
from forms.forms import FallbackBookingForm, TransferForm
from forms.models import FormSubmission, FormType


class FormTestCase(TestCase):
    """Кеш живёт в памяти процесса и переживает отдельные тесты, поэтому
    счётчик рейт-лимита нужно сбрасывать перед каждым — иначе тесты
    начинают влиять друг на друга."""

    def setUp(self):
        cache.clear()


def payload(**extra):
    data = {
        "name": "Пётр",
        "phone": "+79990001122",
        "email": "",
        "message": "Заберите со станции",
        "consent_given": "on",
        "website": "",
        "source_url": "/kak-dobratsya/",
    }
    data.update(extra)
    return data


class BookingRegressionTests(FormTestCase):
    @patch("forms.views.notify")
    def test_retry_preserves_one_receipt_but_changed_or_new_request_is_saved(self, notify):
        url = reverse("forms:submit", args=["fallback"])
        data = payload(request_token=str(uuid.uuid4()), date_from="2099-01-01",
                       date_to="2099-04-01", source_url="/")
        first = self.client.post(url, data, follow=True)
        self.assertContains(first, 'data-form-success="fallback"')
        retry = self.client.post(url, data, follow=True)
        self.assertContains(retry, "Эту заявку уже получили")
        self.assertNotContains(retry, 'data-form-success="fallback"')
        for _ in range(5):
            retry = self.client.post(url, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(retry.json(), {"ok": True, "repeated": True})
        self.assertEqual(FormSubmission.objects.count(), 1)
        notify.assert_called_once()
        self.client.post(url, dict(data, date_to="2099-04-02"))
        self.client.post(url, dict(data, request_token=str(uuid.uuid4())))
        self.assertEqual(FormSubmission.objects.count(), 3)
        self.assertEqual(notify.call_count, 3)

    @patch("forms.views.notify")
    def test_form_token_is_rendered_and_survives_validation(self, notify):
        token = str(FallbackBookingForm()["request_token"].value())
        self.assertContains(self.client.get("/"), 'name="request_token"')
        url = reverse("forms:submit", args=["fallback"])
        bad = self.client.post(url, payload(request_token=token, phone="ошибка"))
        self.assertContains(bad, token, status_code=400)
        self.client.post(url, payload(request_token=token))
        notify.assert_called_once()
        self.assertTrue(FormSubmission.objects.get().request_key)

    def test_edited_weekend_uses_submitted_details_and_keeps_extras(self):
        from houses.models import HousePage
        from forms.notifications import _lines
        house = HousePage(title="Дом", slug="weekend-test", capacity=4, max_adults=4)
        Page.get_first_root_node().add_child(instance=house)
        form = FallbackBookingForm(payload(
            house=house.pk, guests=2, pets=0, date_from="2099-01-05", date_to="2099-01-08",
            calculation="Дом · Заезд: 03.01.2099 · Ночей: 2 · Гостей: 3 · Питомцев: 1 · Баня: 2 ч · Беседка «Корабль»: 3 ч",
        ))
        self.assertTrue(form.is_valid(), form.errors)
        body = "\n".join(_lines(form.save(commit=False)))
        for value in ("05.01.2099", "08.01.2099", "Гостей: 2", "Питомцев: 0", "Баня: 2 ч", "Корабль»: 3 ч"):
            self.assertIn(value, body)
        for stale in ("03.01.2099", "Ночей: 2", "Гостей: 3", "Питомцев: 1"):
            self.assertNotIn(stale, body)

    def test_hourly_date_survives_reload_as_visit(self):
        from forms.notifications import _lines
        form = FallbackBookingForm(payload(hourly="1", date_from="2099-01-05", calculation="Баня · 2 ч"))
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        saved.refresh_from_db()
        body = "\n".join(_lines(saved))
        self.assertIn("Дата посещения: 05.01.2099", body)
        self.assertNotIn("Заезд:", body)

    def test_invalid_dates_phone_and_guest_limits(self):
        from datetime import timedelta
        from django.utils.timezone import localdate
        cases = [
            ({"date_from": localdate() - timedelta(days=1)}, "date_from"),
            ({"guests": 0}, "guests"),
            ({"guests": 21}, "guests"),
            ({"phone": "не телефон"}, "phone"),
            ({"guests": 2, "children": 2}, "children"),
        ]
        for values, field in cases:
            with self.subTest(values=values):
                form = FallbackBookingForm(payload(**values))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_house_capacity_and_pet_limit(self):
        from houses.models import HousePage
        house = HousePage(title="Test house", slug="test-house", capacity=4,
                          max_adults=4, max_children=4, max_pets=1)
        Page.get_first_root_node().add_child(instance=house)
        form = FallbackBookingForm(payload(house=house.pk, guests=5, children=1, pets=2))
        self.assertFalse(form.is_valid())
        self.assertIn("guests", form.errors)
        self.assertIn("pets", form.errors)

    def test_children_and_pets_reach_notification(self):
        from forms.notifications import _lines
        form = FallbackBookingForm(payload(guests=3, children=1, pets=1, calculation="Русская баня · 2 ч"))
        self.assertTrue(form.is_valid(), form.errors)
        submission = form.save(commit=False)
        self.assertIn("Питомцев: 1", "\n".join(_lines(submission)))
        self.assertIn("Русская баня · 2 ч", "\n".join(_lines(submission)))
        self.assertIn("Детей: 1", submission.message)
        self.assertIn("Заберите со станции", submission.message)

    @patch("forms.views.notify")
    def test_invalid_post_preserves_data_and_shows_errors(self, notify):
        response = self.client.post(reverse("forms:submit", args=["fallback"]),
                                    payload(phone="ошибка", guests=0, pets=1))
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("Location", response)
        self.assertNotContains(response, "data-form-success", status_code=400)
        self.assertContains(response, 'value="ошибка"', status_code=400)
        self.assertEqual(response.context["form"]["pets"].value(), "1")
        self.assertIn("phone", response.context["form"].errors)
        self.assertContains(response, "Проверьте данные заявки", status_code=400)
        notify.assert_not_called()
        self.assertFalse(FormSubmission.objects.exists())

    @patch("forms.views.notify")
    def test_external_redirect_rejected_and_success_visible(self, notify):
        response = self.client.post(reverse("forms:submit", args=["fallback"]),
                                    payload(source_url="https://example.org/"))
        self.assertEqual(response["Location"], "/?form=ok&ft=fallback")
        page = self.client.get(response["Location"])
        body = page.content.decode()
        content, overlays = body.split("</main>", 1)
        self.assertNotIn("data-form-success-notice", content)
        self.assertIn("Заявка отправлена", overlays.split("data-form-success-notice", 1)[1])

    @patch("forms.views.notify")
    def test_redirect_keeps_query_and_fragment(self, notify):
        response = self.client.post(reverse("forms:submit", args=["fallback"]),
                                    payload(source_url="/?x=1#main"))
        self.assertEqual(response["Location"], "/?x=1&form=ok&ft=fallback#main")

    @patch("forms.views.notify")
    def test_success_replaces_stale_form_type(self, notify):
        response = self.client.post(reverse("forms:submit", args=["fallback"]),
                                    payload(source_url="/?form=error&ft=transfer&x=1#main"))
        self.assertEqual(response["Location"], "/?x=1&form=ok&ft=fallback#main")


class ConsentTests(FormTestCase):
    """Раздел 11 ТЗ: чекбокс без предзаполнения, факт согласия хранится
    с датой и версией текста."""

    def test_consent_is_not_pre_checked(self):
        form = TransferForm()
        self.assertFalse(form.fields["consent_given"].initial)
        self.assertNotIn("checked", str(form["consent_given"]))

    def test_submission_without_consent_is_rejected(self):
        response = self.client.post(
            reverse("forms:submit", args=["transfer"]),
            payload(consent_given=""),
        )
        self.assertEqual(FormSubmission.objects.count(), 0)
        self.assertContains(response, "Без согласия", status_code=400)
        self.assertContains(response, 'value="Пётр"', status_code=400)

    def test_consent_version_and_time_are_stored(self):
        site = Site.objects.first()
        settings_obj = SiteSettings.for_site(site)
        settings_obj.consent_version = "1.3"
        settings_obj.save()

        self.client.post(reverse("forms:submit", args=["transfer"]), payload())

        submission = FormSubmission.objects.get()
        self.assertTrue(submission.consent_given)
        self.assertEqual(submission.consent_version, "1.3")
        self.assertIsNotNone(submission.consent_at)


class BotProtectionTests(FormTestCase):
    """П. 7 ТЗ: honeypot и ограничение частоты вместо капчи."""

    def test_honeypot_blocks_bots(self):
        self.client.post(
            reverse("forms:submit", args=["transfer"]),
            payload(website="http://spam.example"),
        )
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_rate_limit_after_five_submissions(self):
        url = reverse("forms:submit", args=["feedback"])
        for _ in range(5):
            self.client.post(url, payload())
        self.assertEqual(FormSubmission.objects.count(), 5)

        response = self.client.post(url, payload())
        self.assertEqual(FormSubmission.objects.count(), 5, "Шестая заявка прошла")
        self.assertIn("form=rate", response["Location"])

    def test_ip_is_not_stored(self):
        """Адрес посетителя к заявке отношения не имеет, и по разделу 11
        мы храним минимум данных — в модели поля под IP просто нет."""
        field_names = {f.name for f in FormSubmission._meta.get_fields()}
        self.assertNotIn("ip", field_names)
        self.assertNotIn("ip_address", field_names)


class ValidationTests(FormTestCase):
    @patch("forms.views.notify")
    def test_inline_feedback_can_be_corrected_without_duplicate_submission(self, notify):
        url = reverse("forms:submit", args=["feedback"])
        headers = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
        data = payload(phone="123", source_url="/akcii/")
        invalid = self.client.post(url, data, **headers)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(set(invalid.json()["errors"]), {"phone"})
        notify.assert_not_called()
        data["phone"] = "+79990001122"
        result = self.client.post(url, data, **headers).json()
        self.assertEqual(result["redirect"], "/akcii/?form=ok&ft=feedback")
        self.assertEqual(self.client.session["bs_form_success"]["type"], "feedback")
        self.assertEqual(FormSubmission.objects.count(), 1)
        notify.assert_called_once()

    def test_contact_is_required(self):
        self.client.post(
            reverse("forms:submit", args=["feedback"]),
            payload(phone="", email=""),
        )
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_checkout_must_be_after_checkin(self):
        form = FallbackBookingForm(
            data=payload(date_from="2026-09-10", date_to="2026-09-08")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("date_to", form.errors)


class NotificationTests(FormTestCase):
    """П. 7 ТЗ: уведомление в Telegram и на почту не позже минуты."""

    @override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='test-chat')
    @patch('forms.notifications.requests.post')
    def test_service_message_requires_telegram_api_success(self, mocked):
        from forms.notifications import send_service_message
        mocked.return_value.json.return_value = {'ok': False}
        self.assertFalse(send_service_message('Тест'))
        mocked.return_value.json.return_value = {'ok': True}
        self.assertTrue(send_service_message('Тест'))

    @patch('forms.notifications.send_service_message', return_value=False)
    def test_widget_notification_failure_gets_short_retry_window(self, send):
        from forms.views import widget_error, WIDGET_ERROR_RETRY_WINDOW
        from django.test import RequestFactory
        with patch('forms.views.cache.set') as cache_set:
            widget_error(RequestFactory().post('/widget-error/', {'reason': 'test'}))
        send.assert_called_once()
        cache_set.assert_called_once_with('kontur-widget-error-notified', True, WIDGET_ERROR_RETRY_WINDOW)

    @patch('forms.notifications.send_service_message', return_value=True)
    def test_widget_log_distinguishes_accepted_and_skipped(self, send):
        from forms.views import widget_error
        from django.test import RequestFactory
        request = RequestFactory().post('/widget-error/', {'reason': 'private-text'})
        with patch('forms.views.cache') as cache, self.assertLogs('forms.delivery') as logs:
            cache.add.side_effect = [True, False]
            for _ in range(2):
                self.assertEqual(widget_error(request).status_code, 200)
        send.assert_called_once()
        self.assertEqual([r.getMessage() for r in logs.records], [
            'widget_alert telegram_accepted=True', 'widget_alert skipped=throttled',
        ])

    @override_settings(NOTIFY_EMAIL="vladelec@example.ru", TELEGRAM_BOT_TOKEN="", TELEGRAM_CHAT_ID="")
    def test_email_is_sent(self):
        self.client.post(reverse("forms:submit", args=["transfer"]), payload())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Пётр", mail.outbox[0].body)
        self.assertIsNotNone(FormSubmission.objects.get().notified_at)

    @override_settings(TELEGRAM_BOT_TOKEN="token", TELEGRAM_CHAT_ID="42", NOTIFY_EMAIL="")
    @patch("forms.notifications.requests.post")
    def test_telegram_is_called(self, mocked):
        mocked.return_value.raise_for_status.return_value = None
        self.client.post(reverse("forms:submit", args=["transfer"]), payload())
        self.assertTrue(mocked.called)
        url = mocked.call_args[0][0]
        self.assertIn("api.telegram.org/bottoken/sendMessage", url)

    @override_settings(TELEGRAM_BOT_TOKEN="token", TELEGRAM_CHAT_ID="42", NOTIFY_EMAIL="")
    @patch("forms.notifications.requests.post", side_effect=Exception("сеть недоступна"))
    def test_submission_survives_notification_failure(self, mocked):
        """Заявка сохраняется до отправки: если Telegram недоступен,
        данные гостя всё равно не теряются."""
        self.client.post(reverse("forms:submit", args=["transfer"]), payload())
        self.assertEqual(FormSubmission.objects.count(), 1)

    @override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='test-chat', NOTIFY_EMAIL='owner@example.test')
    @patch('forms.notifications.requests.post')
    def test_notification_matches_saved_fields_all_utm_and_time(self, mocked):
        from forms.notifications import _lines
        mocked.return_value.json.return_value = {'ok': True}
        data = payload(topic='Сертификат', utm_source='source', utm_medium='medium', utm_campaign='campaign', utm_content='content', utm_term='term')
        self.client.post(reverse('forms:submit', args=['feedback']), data)
        submission = FormSubmission.objects.get()
        body = '\n'.join(_lines(submission))
        self.assertEqual(mail.outbox[0].body, body)
        self.assertEqual(mocked.call_args.kwargs['data']['text'], body)
        for key in ('source', 'medium', 'campaign', 'content', 'term'):
            self.assertIn(f'utm_{key}: {key}', body)
        self.assertRegex(body, r'Получена: \d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}')
        self.assertIn(submission.topic, body)
        self.assertIsNotNone(submission.telegram_notified_at)
        self.assertIsNotNone(submission.email_notified_at)
        from forms.notifications import notify
        last_sent = submission.notified_at
        notify(submission)
        submission.refresh_from_db()
        self.assertEqual(submission.notified_at, last_sent)
        self.assertEqual(len(mail.outbox), 1)
        mocked.assert_called_once()

    @override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='test-chat', NOTIFY_EMAIL='owner@example.test')
    @patch('forms.notifications.requests.post')
    def test_telegram_api_failure_does_not_suppress_email_or_lose_saved_request(self, mocked):
        mocked.return_value.json.return_value = {'ok': False}
        response = self.client.post(reverse('forms:submit', args=['transfer']), payload())
        self.assertEqual(response.status_code, 302)
        submission = FormSubmission.objects.get()
        self.assertIsNone(submission.telegram_notified_at)
        self.assertIsNotNone(submission.email_notified_at)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='test-chat')
    @patch('forms.notifications.requests.post')
    def test_long_message_is_transmitted_without_truncation(self, mocked):
        from forms.notifications import _lines, send_telegram
        mocked.return_value.json.return_value = {'ok': True}
        submission = FormSubmission.objects.create(form_type='feedback',name='Тест',message='Длинный текст. '*800)
        self.assertTrue(send_telegram(submission))
        chunks = [call.kwargs['data']['text'] for call in mocked.call_args_list]
        self.assertTrue(all(len(chunk)<=4096 for chunk in chunks))
        self.assertEqual(''.join(chunks), '\n'.join(_lines(submission)))


class UtmTests(FormTestCase):
    @patch('forms.views.notify')
    def test_utm_survives_navigation_and_new_campaign_replaces_previous(self, notify):
        self.client.get('/', {'utm_source':'first', 'utm_medium':'social', 'utm_term':'old'})
        self.client.get('/kak-dobratsya/')
        self.client.post(reverse('forms:submit', args=['feedback']), payload(utm_source='',utm_medium=''))
        first = FormSubmission.objects.get()
        self.assertEqual(first.utm_source, 'first')
        self.assertEqual(first.utm_term, 'old')
        self.client.get('/', {'utm_source':'second','utm_campaign':'new'})
        self.client.post(reverse('forms:submit', args=['feedback']), payload())
        last = FormSubmission.objects.latest('pk')
        self.assertEqual(last.utm_source, 'second')
        self.assertEqual(last.utm_campaign, 'new')
        self.assertEqual(last.utm_term, '')

    def test_utm_is_captured(self):
        self.client.post(
            reverse("forms:submit", args=["feedback"]),
            payload(utm_source="instagram", utm_medium="stories"),
        )
        submission = FormSubmission.objects.get()
        self.assertEqual(submission.utm_source, "instagram")
        self.assertEqual(submission.utm_medium, "stories")
        self.assertEqual(submission.source_url, "/kak-dobratsya/")


class SubmissionAdminTests(FormTestCase):
    def setUp(self):
        super().setUp()
        self.submission = FormSubmission.objects.create(
            form_type=FormType.FALLBACK, name="Гость", message="Заезд вечером",
            request_key="a" * 64, date_from="2099-01-10", date_to="2099-01-12",
        )
        self.index_url = reverse("wagtailsnippets_forms_formsubmission:list")
        self.edit_url = reverse("wagtailsnippets_forms_formsubmission:edit", args=[self.submission.pk])

    def login_with(self, *permissions):
        from django.contrib.auth.models import Permission
        user = get_user_model().objects.create_user("staff", is_staff=True)
        user.user_permissions.add(*Permission.objects.filter(codename__in=["access_admin", *permissions]))
        self.client.force_login(user)

    def test_editor_can_open_from_list_and_process_only_the_status(self):
        self.login_with("view_formsubmission", "change_formsubmission")
        for query in ({}, {"q": "Заезд"}):
            index = self.client.get(self.index_url, query)
            self.assertContains(index, f'href="{self.edit_url}"')
        response = self.client.get(self.edit_url)
        self.assertContains(response, "Заезд вечером")
        self.assertContains(response, 'name="status"')
        self.assertNotContains(response, 'name="message"')
        self.assertNotContains(response, self.submission.request_key)
        saved = self.client.post(self.edit_url, {
            "status": "in_progress", "message": "Подмена", "name": "Чужое имя",
        })
        self.assertEqual(saved.status_code, 302)
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, "in_progress")
        self.assertEqual(self.submission.name, "Гость")
        self.assertEqual(self.submission.message, "Заезд вечером")

    def test_viewer_can_open_without_editing_or_seeing_the_request_key(self):
        self.login_with("view_formsubmission")
        inspect_url = reverse("wagtailsnippets_forms_formsubmission:inspect", args=[self.submission.pk])
        index = self.client.get(self.index_url)
        self.assertContains(index, f'href="{inspect_url}"')
        self.assertNotContains(index, f'href="{self.edit_url}"')
        detail = self.client.get(inspect_url)
        self.assertContains(detail, "Заезд вечером")
        self.assertNotContains(detail, self.submission.request_key)
        self.assertNotContains(detail, 'name="status"')
        self.client.post(self.edit_url, {"status": "done"})
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, "new")

    def test_no_guest_details_with_only_an_unrelated_permission(self):
        self.login_with("add_formsubmission")
        inspect_url = reverse("wagtailsnippets_forms_formsubmission:inspect", args=[self.submission.pk])
        for url in (self.index_url, inspect_url, self.edit_url):
            res = self.client.get(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(res.status_code, 403)

    def test_notification_evidence_is_consistent_for_both_roles(self):
        self.login_with("view_formsubmission", "change_formsubmission")
        inspect_url = reverse("wagtailsnippets_forms_formsubmission:inspect", args=[self.submission.pk])
        for url in (self.edit_url, inspect_url):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Нет отметки об отправке", count=3)
                self.assertContains(response, "Telegram принял сообщение")
                self.assertNotContains(response, "Доставлено в Telegram")
                self.assertNotRegex(response.content.decode(), r">\s*None\s*<")

        FormSubmission.objects.filter(pk=self.submission.pk).update(
            notified_at=self.submission.created_at, telegram_notified_at=self.submission.created_at,
        )
        for url in (self.edit_url, inspect_url):
            with self.subTest(url=url, telegram=True):
                self.assertContains(self.client.get(url), "Нет отметки об отправке", count=1)


class CsvExportTests(FormTestCase):
    """П. 7.5 ТЗ: заявки выгружаются в CSV."""

    def setUp(self):
        super().setUp()
        self.admin = get_user_model().objects.create_superuser(
            "admin", "a@e.ru", "pw12345678"
        )

    def test_export_contains_submissions(self):
        self.client.post(reverse("forms:submit", args=["transfer"]), payload())
        self.client.force_login(self.admin)

        response = self.client.get(reverse("forms_export_csv"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])

        body = response.content.decode("utf-8")
        self.assertTrue(body.startswith("﻿"), "Без BOM Excel испортит кириллицу")
        self.assertIn("Пётр", body)
        self.assertIn("Версия согласия", body)

    def test_spreadsheet_treats_guest_input_as_text(self):
        row = FormSubmission.objects.create(
            form_type=FormType.FALLBACK, name="  =1+2", phone="+79990001122",
            message="\t@note;\nстрока", utm_source="-2+5",
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("forms_export_csv"))
        rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Имя"], "'" + row.name)
        self.assertEqual(rows[0]["Телефон"], "'" + row.phone)
        self.assertEqual(rows[0]["Сообщение"], "'" + row.message)
        self.assertEqual(rows[0]["utm_source"], "'" + row.utm_source)
        self.assertEqual(FormSubmission.objects.get().name, row.name)

    def test_export_requires_login(self):
        response = self.client.get(reverse("forms_export_csv"))
        self.assertNotEqual(response.status_code, 200)

    def test_staff_without_submission_access_cannot_export_or_see_menu(self):
        from django.contrib.auth.models import Permission
        from django.test import RequestFactory
        from forms.wagtail_hooks import forms_export_menu
        staff = get_user_model().objects.create_user("restricted", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="access_admin"))
        self.client.force_login(staff)
        request = RequestFactory().get("/admin/")
        request.user = staff
        self.assertFalse(forms_export_menu().is_shown(request))
        url = reverse("forms_export_csv")
        self.assertRedirects(self.client.get(url), reverse("wagtailadmin_home"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code, 403)

    def test_date_review_is_limited_to_stays_in_the_same_house(self):
        from houses.models import HousePage
        from forms.reconciliation import with_related_request, review_hint
        from django.utils import timezone
        house = HousePage(title="Дом", slug="reconcile")
        other = HousePage(title="Другой дом", slug="other")
        for obj in (house, other):
            Page.get_first_root_node().add_child(instance=obj)

        def stay(**values):
            fields = dict(form_type=FormType.FALLBACK, name="Гость", house=house,
                          date_from="2099-01-04", date_to="2099-01-06")
            return FormSubmission.objects.create(**{**fields, **values})

        a = stay(telegram_notified_at=timezone.now())
        b = stay(date_from="2099-01-05")
        c = stay(date_from="2099-01-06", date_to="2099-01-07")
        stay(house=other)
        stay(status="spam")
        hourly = stay(topic=FormSubmission.HOURLY_TOPIC)
        incomplete = stay(date_to=None)
        stay(form_type=FormType.TRANSFER)
        with self.assertNumQueries(1):
            hints = {s.pk: review_hint(s) for s in with_related_request(FormSubmission.objects.all())}
        self.assertIn(f"№{b.pk}", hints[a.pk])
        self.assertIn(f"№{a.pk}", hints[b.pk])
        self.assertEqual(hints[c.pk], "Сверить с Контуром")
        self.assertEqual(hints[hourly.pk], "Сверить время")
        self.assertEqual(hints[incomplete.pk], "Уточнить дом и даты")
        self.client.force_login(self.admin)
        res = self.client.get(reverse("forms_export_csv"))
        self.assertIn("no-store", res["Cache-Control"])
        rows = csv.DictReader(io.StringIO(res.content.decode("utf-8-sig")), delimiter=";")
        row = next(r for r in rows if r["№ заявки"] == str(a.pk))
        self.assertEqual(row["Сверка дат"], hints[a.pk])
        self.assertTrue(row["Telegram принял сообщение"])
        self.assertEqual(row["Письмо отправлено"], "")
        index = self.client.get(reverse("wagtailsnippets_forms_formsubmission:list"))
        self.assertContains(index, hints[a.pk])


class FormTypesTests(FormTestCase):
    @patch('forms.views.notify')
    def test_all_form_types_save_and_notify_without_network(self, notify):
        from forms.forms import FORM_CLASSES
        for form_type in FORM_CLASSES:
            with self.subTest(form_type=form_type):
                cache.clear()
                response = self.client.post(reverse('forms:submit', args=[form_type]), payload())
                self.assertEqual(response.status_code, 302)
                self.assertTrue(FormSubmission.objects.filter(form_type=form_type, name='Пётр').exists())
        self.assertEqual(notify.call_count, len(FORM_CLASSES))

    def test_all_four_forms_plus_fallback_exist(self):
        """Раздел 7 ТЗ перечисляет четыре формы, п. 5.6 добавляет пятую —
        резервный сценарий бронирования."""
        from forms.forms import FORM_CLASSES

        self.assertLessEqual(
            {
                FormType.FEEDBACK,
                FormType.TRANSFER,
                FormType.CERTIFICATE,
                FormType.HOUSE_QUESTION,
                FormType.FALLBACK,
            },
            set(FORM_CLASSES),
        )


class PartnerAttachmentTests(FormTestCase):
    def test_saved_attachments_are_downloadable_only_with_submission_access(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        content = b"%PDF-test"
        with patch("forms.views.notify"):
            response = self.client.post(
                reverse("forms:submit", args=["partner"]),
                payload(attachments=[SimpleUploadedFile("project.pdf", content)]),
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )
        self.assertEqual(response.status_code, 200)
        attachment = FormSubmission.objects.get(form_type=FormType.PARTNER).attachments.get()
        url = reverse("forms_download_attachment", args=[attachment.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        editor = get_user_model().objects.create_superuser(username="partner-editor")
        self.client.force_login(editor)
        listing = self.client.get(reverse("wagtailsnippets_forms_formsubmission:list"))
        self.assertContains(listing, "project.pdf")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), content)

    def test_unsupported_files_do_not_create_a_submission(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = self.client.post(
            reverse("forms:submit", args=["partner"]),
            payload(attachments=[SimpleUploadedFile("project.pdf", b"<script>")]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("attachments", response.json()["errors"])
        self.assertFalse(FormSubmission.objects.exists())
