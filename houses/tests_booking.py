"""Расчёт стоимости и календарь блока бронирования.

Считаем на сервере, поэтому проверяем именно серверный результат:
подставленное в браузере на сумму влиять не должно.
"""

from datetime import date, timedelta
from unittest.mock import patch

from django.test import TestCase
from wagtail.models import Site

from houses.booking import calendar_months, guests_label, nights_label, quote
from houses.models import HouseIndexPage, HousePage
from html.parser import HTMLParser


class HouseCtaTests(TestCase):
    def test_four_houses_have_no_cta_section_below_reviews(self):
        site = Site.objects.get(is_default_site=True)
        site.hostname = "testserver"
        site.save()
        index = HouseIndexPage(title="Размещение", slug="razmeshchenie")
        site.root_page.add_child(instance=index)

        class Buttons(HTMLParser):
            def __init__(self):
                super().__init__()
                self.matches = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "button" and attrs.get("data-entry-point") == "5":
                    self.matches.append(attrs)

        for number in range(1, 5):
            house = HousePage(title=f"Дом {number}", slug=f"domik-{number}", pms_name=f"Дом №{number}")
            index.add_child(instance=house)
            house.save_revision().publish()
            with self.subTest(house=house.slug):
                response = self.client.get(house.url)
                self.assertEqual(response.status_code, 200)
                parser = Buttons()
                parser.feed(response.content.decode())
                self.assertEqual(parser.matches, [])
                self.assertNotContains(response, 'data-house-booking-cta')
                self.assertNotContains(response, f"Забронировать {house.title}")
                self.assertContains(response, f'data-house-slug="{house.slug}"')


class QuoteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        site = Site.objects.get(is_default_site=True)
        site.hostname = "testserver"
        site.save()
        index = HouseIndexPage(title="Размещение", slug="razmeshchenie")
        site.root_page.add_child(instance=index)

        cls.house = HousePage(
            title="Первый домик",
            slug="domik-1",
            capacity=4,
            price_from=8000,
            price_per_night=8000,
            pet_fee=1000,
            max_adults=4,
            max_children=4,
            max_pets=2,
        )
        index.add_child(instance=cls.house)
        cls.house.save_revision().publish()

        cls.start = date.today() + timedelta(days=7)

    def _quote(self, nights=2, **kwargs):
        return quote(
            self.house,
            date_from=self.start,
            date_to=self.start + timedelta(days=nights),
            **kwargs,
        )

    def test_seasonal_prices_at_boundaries(self):
        for plan, base, expected in [
            ("sauna", 8000, [9000, 10000, 9000, 8000, 25000, 25000, 20000, 20000, 8000, 17000, 12000]),
            ("fireplace", 7000, [8000, 9000, 8000, 7000, 23000, 23000, 17000, 17000, 7000, 15000, 10500]),
        ]:
            self.house.seasonal_plan = plan
            self.house.price_per_night = base
            dates = ["2026-12-25", "2026-12-26", "2026-12-27", "2026-12-29", "2026-12-30",
                     "2027-01-02", "2027-01-03", "2027-01-10", "2027-01-11", "2027-02-23", "2027-07-03"]
            self.assertEqual([self.house.nightly_price(date.fromisoformat(d)) for d in dates], expected)

    @patch("houses.booking._today", return_value=date(2026, 12, 31))
    def test_calendar_horizon_is_not_a_stay_limit(self, _today):
        data = calendar_months(self.house, start="2027-04-01")
        self.assertEqual(len(data["months"]), 1)
        self.assertEqual(data["next_mobile"], "")
        long_stay = quote(self.house, "2027-01-20", "2027-04-30")
        self.assertEqual(long_stay["total"], 800000)
        later = quote(self.house, "2027-01-20", "2027-05-01")
        self.assertIsNone(later["total"])
        self.assertIn("четыре месяца", later["notice"])
        self.assertFalse(later["error"])

    @patch("houses.booking._today", return_value=date(2026, 12, 29))
    def test_one_night_window_is_possible_but_needs_confirmation(self, _today):
        for day in ("2027-01-05", "2027-01-15", "2027-01-16", "2027-02-23"):
            start = date.fromisoformat(day)
            result = quote(self.house, start, start + timedelta(days=1))
            self.assertIn("окно", result["notice"])
            self.assertFalse(result["error"])
        self.assertEqual(quote(self.house, "2027-01-17", "2027-01-18")["notice"], "")

    def test_missing_nightly_rate_does_not_show_partial_total(self):
        for missing in (None, 0, -1):
            with patch("houses.booking.LocalProvider.nightly_price", side_effect=[8000, missing]):
                result = self._quote(adults=3, pets=1)
                self.assertIsNone(result["total"])
                self.assertIn("у администратора", result["notice"])

    def test_pet_notice_does_not_promise_a_billing_period(self):
        result = self._quote(pets=1)
        self.assertIn("питомца", result["notice"])
        self.assertNotRegex(result["notice"], r"разово|один раз|за ночь|₽")

    def test_total_is_price_times_nights(self):
        result = self._quote(nights=2)
        self.assertEqual(result["nights"], 2)
        self.assertEqual(result["total"], 16000)
        self.assertEqual(result["error"], "")

    def test_pet_fee_is_added_per_pet(self):
        self.assertEqual(self._quote(pets=1)["total"], 17000)
        self.assertEqual(self._quote(pets=2)["total"], 18000)
        self.assertEqual(self._quote(nights=3, pets=1)["total"], 25000)

    def test_large_pet_has_own_rate(self):
        """Питомец выше 45 см — 1 500 ₽ разово, ниже — 1 000 ₽."""
        self.assertEqual(self._quote(pets=1, pets_large=1)["total"], 17500)
        self.assertEqual(self._quote(pets=2, pets_large=1)["total"], 18500)

    def test_one_and_two_guests_cost_the_same(self):
        """Базовая цена рассчитана на двоих: один гость платит столько же."""
        self.assertEqual(self._quote(adults=1)["total"], 16000)
        self.assertEqual(self._quote(adults=2)["total"], 16000)

    def test_third_and_fourth_guest_add_a_thousand(self):
        # 8 000 → 9 000 → 10 000 за сутки
        self.assertEqual(self._quote(nights=1, adults=3)["total"], 9000)
        self.assertEqual(self._quote(nights=1, adults=4)["total"], 10000)
        self.assertEqual(self._quote(nights=2, adults=4)["total"], 20000)

    def test_free_children_do_not_change_the_total(self):
        """Дети младше 7 лет место занимают, но не оплачиваются."""
        self.assertEqual(self._quote(adults=2, children=2)["total"], 16000)
        self.assertEqual(self._quote(adults=2, children=2)["guests"], 4)

    def test_child_over_free_age_counts_as_a_guest(self):
        """Ребёнок старше бесплатного возраста считается обычным гостем."""
        result = self._quote(nights=1, adults=2, children=1, paid_children=1)
        self.assertEqual(result["total"], 9000)

    def test_season_rule_overrides_base_price(self):
        """Сезонная цена перекрывает базовую только в свои даты."""
        self.house.price_rules.create(
            date_from=self.start,
            date_to=self.start,
            price_per_night=12000,
            sort_order=1,
        )
        self.house.save()
        # Первая ночь по сезонной цене, вторая по базовой
        self.assertEqual(self._quote(nights=2)["total"], 20000)

    def test_no_dates_means_no_total(self):
        """До выбора дат суммы нет — показывается цена «от»."""
        result = quote(self.house)
        self.assertIsNone(result["total"])
        self.assertEqual(result["price_from"], 8000)

    def test_checkout_must_be_after_checkin(self):
        result = quote(self.house, date_from=self.start, date_to=self.start)
        self.assertTrue(result["error"])
        self.assertIsNone(result["total"])

    def test_past_dates_are_rejected(self):
        past = date.today() - timedelta(days=3)
        result = quote(self.house, date_from=past, date_to=past + timedelta(days=1))
        self.assertTrue(result["error"])

    def test_guests_are_capped_by_capacity(self):
        result = self._quote(adults=4, children=4)
        self.assertTrue(result["error"])

    def test_capacity_is_checked_before_dates_are_complete(self):
        for start in (None, self.start):
            result = quote(self.house, date_from=start, adults=4, children=1)
            self.assertTrue(result["error"])
            self.assertIsNone(result["total"])

    def test_counters_are_clamped_to_house_limits(self):
        """Гость может подставить что угодно — сервер приводит к пределам."""
        result = self._quote(adults=99, children=-5, pets="ой")
        self.assertEqual(result["adults"], self.house.max_adults)
        self.assertEqual(result["children"], 0)
        self.assertEqual(result["pets"], 0)


class LabelTests(TestCase):
    def test_russian_endings(self):
        self.assertEqual(nights_label(1), "1 ночь")
        self.assertEqual(nights_label(2), "2 ночи")
        self.assertEqual(nights_label(5), "5 ночей")
        self.assertEqual(nights_label(11), "11 ночей")
        self.assertEqual(nights_label(21), "21 ночь")
        self.assertEqual(guests_label(3), "3 гостя")


class CalendarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        site = Site.objects.get(is_default_site=True)
        site.hostname = "testserver"
        site.save()
        index = HouseIndexPage(title="Размещение", slug="razmeshchenie")
        site.root_page.add_child(instance=index)
        cls.house = HousePage(
            title="Первый домик", slug="domik-1", capacity=4, price_from=8000
        )
        index.add_child(instance=cls.house)
        cls.house.save_revision().publish()

    def test_two_months_and_no_past_scroll(self):
        data = calendar_months(self.house)
        self.assertEqual(len(data["months"]), 2)
        # Назад в прошлое не листаем: стрелка отключена
        self.assertEqual(data["prev"], "")

    def test_selected_range_is_marked(self):
        start = date.today() + timedelta(days=2)
        data = calendar_months(
            self.house,
            selection={"date_from": start, "date_to": start + timedelta(days=3)},
        )
        cells = [cell for month in data["months"] for week in month["weeks"] for cell in week]
        self.assertTrue(any(cell["range_start"] for cell in cells))
        self.assertTrue(any(cell["range_end"] for cell in cells))
        self.assertTrue(any(cell["in_range"] for cell in cells))

    def test_calendar_endpoint_returns_markup(self):
        response = self.client.get(f"/api/domik/{self.house.slug}/kalendar/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("calendar__grid", response.content.decode())

    def test_price_endpoint_returns_labels(self):
        start = date.today() + timedelta(days=5)
        response = self.client.get(
            f"/api/domik/{self.house.slug}/raschet/",
            {"date_from": start.isoformat(), "date_to": (start + timedelta(days=2)).isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["nights"], 2)
        self.assertEqual(data["nights_label"], "2 ночи")

    def test_unknown_house_is_404(self):
        self.assertEqual(self.client.get("/api/domik/net-takogo/raschet/").status_code, 404)
