/* Интерактив доп. страниц (docs/dop-stranicy): чек-лист,
   калькуляторы выходных, отмены, питомца и компании. Каждый виджет
   ищется по своему data-атрибуту; без JS страница остаётся читаемой. */
(function () {
  "use strict";

  function money(value) {
    var parts = value.toFixed(2).split(".");
    return parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ") +
      (parts[1] === "00" ? "" : "," + parts[1]) + " ₽";
  }
  function plural(n, one, few, many) {
    var m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return few;
    return many;
  }
  function isoDate(date) {
    var tz = date.getTimezoneOffset() * 60000;
    return new Date(date - tz).toISOString().slice(0, 10);
  }
  function store(key, value) {
    try {
      if (value === undefined) return JSON.parse(window.localStorage.getItem(key) || "null");
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (_) { return null; }
  }

  /* ---------- Чек-лист «что взять» (запоминается в браузере) ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-checklist]"), function (list) {
    var key = "bs-checklist-" + list.getAttribute("data-checklist");
    var saved = store(key) || {};
    var counter = list.querySelector("[data-checklist-count]");
    var inputs = list.querySelectorAll("input[type=checkbox]");
    function count() {
      var done = Array.prototype.filter.call(inputs, function (i) { return i.checked; }).length;
      if (counter) counter.textContent = done + " из " + inputs.length;
    }
    Array.prototype.forEach.call(inputs, function (input) {
      input.checked = !!saved[input.value];
      input.addEventListener("change", function () {
        saved[input.value] = input.checked;
        store(key, saved);
        count();
      });
    });
    count();
  });

  /* ---------- Калькулятор выходных: «Доп. услуги» ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-weekend-calc]"), function (form) {
    var out = form.querySelector("[data-weekend-out]");
    var start = form.elements.date_from;
    if (start && !start.value) {
      var friday = new Date();
      friday.setDate(friday.getDate() + ((5 - friday.getDay() + 7) % 7 || 7));
      start.value = isoDate(friday);
      start.min = isoDate(new Date());
    }
    var timer = null;
    var revision = 0;
    var book = form.querySelector("[data-booking-open]");
    function serviceTotal(name) {
      var hours = Number(form.elements[name].value) || 0;
      var rate = Number(form.getAttribute("data-" + name)) || 0;
      var shortRate = Number(form.getAttribute("data-" + name + "-short-rate")) || rate;
      return hours * (hours < (Number(form.getAttribute("data-" + name + "-threshold")) || 3) ? shortRate : rate);
    }

    function render() {
      clearTimeout(timer);
      var current = ++revision;
      var house = form.elements.house.value;
      var valid = house && start.value && start.validity.valid;
      book.disabled = !valid;
      if (!valid) {
        out.textContent = start.value ? "Выберите дату заезда не раньше сегодняшнего дня." : "Выберите дату заезда для расчёта.";
        return;
      }
      out.textContent = "Считаем…";
      timer = setTimeout(function () {
        var nights = parseInt(form.elements.nights.value, 10) || 1;
        var to = new Date(start.valueAsNumber + nights * 86400000);
        var params = new URLSearchParams({
          date_from: start.value, date_to: to.toISOString().slice(0, 10),
          adults: form.elements.adults.value, children: 0, pets: form.elements.pets.value,
        });
        fetch("/api/domik/" + house + "/raschet/?" + params, { headers: { Accept: "application/json" } })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (current !== revision) return;
            if (data.error || !Number.isFinite(data.total) || data.total <= 0) {
              out.textContent = data.error || data.notice || "Уточните стоимость у администратора.";
              return;
            }
            var banya = serviceTotal("banya");
            var besedka = serviceTotal("besedka");
            var total = data.total + banya + besedka;
            out.innerHTML = "<span>Домик: " + money(data.total) + " за " + data.nights_label + "</span>" +
              (banya ? "<span>Баня: " + money(banya) + "</span>" : "") +
              (besedka ? "<span>Беседка: " + money(besedka) + "</span>" : "") +
              "<b>Итого ≈ " + money(total) + "</b><span>Предоплата 50%: " + money(total / 2) + "</span>";
            if (data.notice) {
              var note = document.createElement("span");
              note.textContent = data.notice;
              out.appendChild(note);
            }
          })
          .catch(function () {
            if (current === revision) out.textContent = "Не получилось посчитать — откройте окно брони или напишите нам.";
          });
      }, 250);
    }
    form.addEventListener("input", render);
    form.addEventListener("submit", function (event) { event.preventDefault(); render(); });
    render();
  });

  /* ---------- Калькулятор отмены и питомца: «Правила бронирования» ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-cancel-calc]"), function (form) {
    var out = form.querySelector("[data-cancel-out]");
    if (!form.elements.cancel_date.value) form.elements.cancel_date.value = isoDate(new Date());
    function render() {
      var arrival = new Date(form.elements.arrival.value);
      var cancel = new Date(form.elements.cancel_date.value);
      var paid = form.elements.paid;
      var kopecks = Math.round(Number(paid.value) * 100);
      if (isNaN(arrival) || isNaN(cancel)) { out.textContent = "Укажите даты заезда и отмены."; return; }
      if (!paid.validity.valid || !Number.isSafeInteger(kopecks) || kopecks < 0) {
        out.textContent = "Укажите предоплату в рублях с точностью до копейки.";
        return;
      }
      var days = Math.round((arrival - cancel) / 86400000);
      if (days < 0) { out.textContent = "Дата отмены позже заезда — проверьте даты."; return; }
      var holiday = form.elements.holiday.checked;
      var share = holiday ? (days >= 14 ? 1 : 0) : days >= 7 ? 1 : days >= 4 ? 0.5 : 0;
      var text = "До заезда " + days + " " + plural(days, "день", "дня", "дней") + ": расчётный возврат " + share * 100 + "% предоплаты";
      if (paid.value !== "") {
        var refund = kopecks * share;
        text += Number.isInteger(refund) ? " — " + money(refund / 100) :
          ". Точную сумму с округлением до копейки уточните у администратора";
      }
      out.textContent = text + ".";
    }
    form.addEventListener("input", render);
    render();
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-pet-calc]"), function (form) {
    var out = form.querySelector("[data-pet-out]");
    function render() {
      var small = form.elements.small, large = form.elements.large;
      var amount = small.valueAsNumber * Number(small.dataset.petPrice) +
          large.valueAsNumber * Number(large.dataset.petPrice);
      out.textContent = small.validity.valid && large.validity.valid && Number.isSafeInteger(amount)
        ? "За всех питомцев за всю поездку — " + money(amount) + "."
        : "Укажите количество питомцев каждого размера целым числом от нуля.";
    }
    form.addEventListener("input", render);
    render();
  });

  /* ---------- Сколько домиков нужно: «Выезды компаний» ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-group-calc]"), function (form) {
    var out = form.querySelector("[data-group-out]");
    function render() {
      var guests = parseInt(form.elements.guests.value, 10) || 0;
      if (guests < 1) { out.textContent = ""; return; }
      var houses = Math.ceil(guests / 4);
      var text;
      if (houses <= 4) {
        text = guests + " " + plural(guests, "гость", "гостя", "гостей") + " — " + houses + " " + plural(houses, "домик", "домика", "домиков") + " на ночь.";
        text += houses === 4 ? " Это весь глэмпинг — тариф «Только свои»." : " Можно занять и весь глэмпинг, чтобы рядом никого не было.";
      } else {
        text = "На ночь размещаем до 16 гостей (4 домика по 4). Днём в беседке «Корабль» — до 80 человек: остальные могут приехать на праздник без ночёвки.";
      }
      out.textContent = text;
    }
    form.addEventListener("input", render);
    render();
  });
})();

/* ---------- «Когда едете?»: приглушить то, что не работает в выбранный месяц ---------- */
(function () {
  "use strict";
  Array.prototype.forEach.call(document.querySelectorAll("[data-month-dim]"), function (select) {
    var hint = select.parentElement.querySelector("[data-month-out]");
    function render() {
      var tag = "m" + select.value, off = 0;
      Array.prototype.forEach.call(document.querySelectorAll("[data-months]"), function (item) {
        var available = (" " + item.getAttribute("data-months") + " ").indexOf(" " + tag + " ") !== -1;
        item.classList.toggle("is-off-season", !available);
        if (!available) off += 1;
      });
      if (hint) hint.textContent = off ? "Приглушено то, что в этом месяце не работает." : "В этом месяце доступно всё.";
    }
    select.addEventListener("change", render);
    render();
  });
})();
