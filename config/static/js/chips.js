/* Д10 (docs/dop-stranicy/01-komponenty.md): чип-фильтр и поиск по списку.

   <div class="chips" data-chips="season" role="group" aria-label="Сезон">
     <button type="button" class="filter-chip" data-chip="">Всё</button>
     <button type="button" class="filter-chip" data-chip="summer">Лето</button>
   </div>
   <input type="search" data-chips-search="season">          — необязательно
   <ul data-chips-for="season"><li data-tags="summer autumn">…</li></ul>
   <p data-chips-empty="season" hidden>Ничего не нашли</p>   — необязательно

   Несколько имён в data-chips-for объединяют фильтры по И. Для отдельных
   наборов тегов используются data-tags-<имя>, для общего набора — data-tags.

   data-chips-multiple разрешает выбрать несколько чипов, объединённых по И.
   Пустой data-chip — «всё». Выбор пишется в адрес (?season=summer), чтобы
   ссылкой можно было поделиться. Лишние элементы гаснут 0,2 с и скрываются.
   Поиск без учёта регистра и «ё/е», работает вместе с чипом. */
(function () {
  "use strict";
  var FADE_MS = 200;
  var state = {};

  function norm(text) {
    return (text || "").toLowerCase().replace(/ё/g, "е").replace(/\s+/g, " ").trim();
  }

  function matchesQuery(item, query) {
    if (!query) return true;
    var text = norm(item.textContent);
    if (text.includes(query)) return true;
    if (!item.classList.contains("faq__item")) return false;
    if (/^(собак|питом|животн)/.test(query)) return /с животными|с питомцем/.test(text);
    if (query === "отмена") return text.includes("отмен");
    return false;
  }

  function apply(name, instant) {
    var current = state[name];
    var group = document.querySelector('[data-chips="' + name + '"]');
    if (group) {
      Array.prototype.forEach.call(group.querySelectorAll("[data-chip]"), function (chip) {
        var value = chip.getAttribute("data-chip");
        var pressed = value ? current.chips.includes(value) : !current.chips.length;
        chip.setAttribute("aria-pressed", pressed ? "true" : "false");
      });
    }
    var shown = 0;
    Array.prototype.forEach.call(document.querySelectorAll('[data-chips-for~="' + name + '"] [data-tags]'), function (item) {
      var names = item.closest("[data-chips-for]").getAttribute("data-chips-for").split(/\s+/);
      var filtered = names.some(function (key) {
        return state[key] && (state[key].chips.length || state[key].query);
      });
      var match = (!item.hasAttribute("data-filtered-only") || filtered) && names.every(function (key) {
        var filter = state[key];
        if (!filter) return true;
        var tags = item.getAttribute("data-tags-" + key);
        if (tags === null) tags = item.getAttribute("data-tags");
        var values = tags.split(/\s+/);
        return filter.chips.every(function (chip) { return values.includes(chip); }) && matchesQuery(item, filter.query);
      });
      clearTimeout(item._chipTimer);
      if (match) {
        // Пункты FAQ чередуют тёмный и оливковый фон — пересчитываем по видимым.
        if (item.classList.contains("faq__item")) {
          item.classList.toggle("faq__item--dark", shown % 2 === 0);
          item.classList.toggle("faq__item--olive", shown % 2 === 1);
        }
        if (item.classList.contains("place")) {
          item.classList.toggle("place--dark", shown % 2 === 0);
          item.classList.toggle("place--olive", shown % 2 === 1);
        }
        shown += 1;
        // Показанное по выбору чипа не ждёт прокрутки (reveal.js), иначе
        // карточки у низа экрана остаются прозрачными.
        if (!instant && item.hidden) {
          [item].concat(Array.prototype.slice.call(item.querySelectorAll("[data-reveal]"))).forEach(function (el) {
            if (el.hasAttribute("data-reveal")) el.classList.add("is-visible");
          });
        }
        item.hidden = false;
        item.classList.remove("is-fading");
      } else if (instant) {
        item.hidden = true;
      } else {
        item.classList.add("is-fading");
        item._chipTimer = setTimeout(function () { item.hidden = true; }, FADE_MS);
      }
    });
    var list = document.querySelector('[data-chips-for~="' + name + '"]');
    var result = list && list.getAttribute("data-chips-result") || name;
    var empty = document.querySelector('[data-chips-empty="' + result + '"]');
    if (empty) empty.hidden = shown > 0;
    var count = document.querySelector('[data-chips-count="' + result + '"]');
    if (count) {
      count.textContent = shown;
      var noun = count.nextElementSibling;
      if (noun && noun.dataset.forms) {
        var forms = noun.dataset.forms.split("|");
        var plural = new Intl.PluralRules("ru").select(shown);
        noun.textContent = forms[plural === "one" ? 0 : plural === "few" ? 1 : 2];
      }
    }
    if (list) list.querySelectorAll(".faq-page__group").forEach(function (section) {
      section.hidden = !section.querySelector("[data-tags]:not([hidden]):not(.is-fading)");
    });
  }

  function remember(name, value) {
    var next = new URLSearchParams(window.location.search);
    if (value) next.set(name, value); else next.delete(name);
    var query = next.toString();
    window.history.replaceState(null, "", window.location.pathname + (query ? "?" + query : "") + window.location.hash);
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-chips]"), function (group) {
    var name = group.getAttribute("data-chips");
    var known = Array.prototype.map.call(group.querySelectorAll("[data-chip]"), function (chip) {
      return chip.getAttribute("data-chip");
    });
    var multiple = group.hasAttribute("data-chips-multiple");
    var initial = new URLSearchParams(window.location.search).get(name);
    var selected = multiple && initial ? initial.split(",") : [initial];
    selected = selected.filter(function (value) { return known.includes(value); });
    if (!selected.length) selected = [group.getAttribute("data-chips-default")];
    state[name] = { chips: Array.from(new Set(selected.filter(Boolean))), query: "" };
    apply(name, true);

    group.addEventListener("click", function (event) {
      var chip = event.target.closest("[data-chip]");
      if (!chip || !group.contains(chip)) return;
      var value = chip.getAttribute("data-chip");
      var selected = state[name].chips;
      if (!value || !multiple) {
        state[name].chips = value ? [value] : [];
      } else if (selected.includes(value)) {
        state[name].chips = selected.filter(function (item) { return item !== value; });
      } else {
        selected.push(value);
      }
      apply(name, false);
      remember(name, state[name].chips.join(","));
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll("[data-chips-search]"), function (input) {
    var name = input.getAttribute("data-chips-search");
    state[name] = state[name] || { chips: [], query: "" };
    input.addEventListener("input", function () {
      state[name].query = norm(input.value);
      apply(name, true);
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll("[data-chips-reset]"), function (button) {
    button.addEventListener("click", function () {
      var names = button.getAttribute("data-chips-reset").split(/\s+/);
      names.forEach(function (name) {
        state[name].chips = [];
        state[name].query = "";
        var input = document.querySelector('[data-chips-search="' + name + '"]');
        if (input) input.value = "";
        remember(name, "");
      });
      names.forEach(function (name) { apply(name, false); });
    });
  });
})();
