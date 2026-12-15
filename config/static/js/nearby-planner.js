(function () {
  "use strict";

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function routePhotos(container, photo) {
    const cover = photo.getAttribute("src");
    const coverAlt = photo.alt;
    const label = photo.parentElement.querySelector(".pn-route-label");
    let rows = [];
    let active = 0;
    let useCover = true;
    let manual = false;
    let visible = false;

    function select(index) {
      active = index;
      const row = rows[index];
      const source = row?.dataset.photo || (useCover ? cover : "");
      rows.forEach((stop, position) => {
        stop.classList.toggle("is-route-active", position === active);
        stop.querySelector(".route-stop").setAttribute("aria-pressed", String(position === active));
      });
      photo.hidden = !source;
      if (label) {
        label.hidden = Boolean(source);
        if (!source) {
          label.querySelector("strong").textContent = row.dataset.title;
          label.querySelector("span").textContent = row.dataset.drive;
        }
      }
      if (source && photo.getAttribute("src") !== source) photo.src = source;
      photo.alt = row?.dataset.photo ? row.dataset.title || "" : useCover ? coverAlt : "";
      photo.dataset.place = row?.dataset.place || "";
    }

    container.classList.add("has-route-photos");
    container.addEventListener("click", event => {
      const button = event.target.closest(".route-stop");
      if (!button) return;
      const index = rows.indexOf(button.closest("li"));
      if (index < 0) return;
      manual = true;
      select(index);
    });

    if (window.IntersectionObserver) {
      const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
      observer.observe(container);
    } else {
      visible = true;
    }
    window.setInterval(() => {
      if (rows.length < 2 || !visible || document.hidden || manual || reducedMotion.matches
          || container.matches(":hover, :focus-within")) return;
      select((active + 1) % rows.length);
    }, 5000);

    return function refresh(list, defaultPhoto = true) {
      const previous = rows[active]?.dataset.place;
      useCover = defaultPhoto;
      rows = Array.from(list?.children || []);
      rows.forEach(row => {
        const title = row.querySelector("b");
        if (title.parentElement.matches(".route-stop")) return;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "route-stop";
        title.replaceWith(button);
        button.append(title);
      });
      const index = previous ? rows.findIndex(row => row.dataset.place === previous) : -1;
      if (index < 0) manual = false;
      select(Math.max(0, index));
    };
  }

  document.querySelectorAll("[data-route-slideshow]").forEach(card => {
    routePhotos(card, card.querySelector("img"))(card.querySelector("ol"));
  });

  const root = document.querySelector("[data-nearby-planner]");
  if (!root) return;

  const groups = Array.from(root.querySelectorAll("[data-guide-group]"), group => ({
    element: group,
    list: group.querySelector(".guide__list"),
    cards: Array.from(group.querySelectorAll("[data-guide-card]")),
  }));
  const cards = groups.flatMap(group => group.cards);
  const items = cards.map(card => card.querySelector("[data-plan-item]"));
  const categories = root.querySelector('[data-chips="kind"]');
  const distances = Array.from(root.querySelectorAll("[data-distance]"));
  const day = root.querySelector("[data-dayplan-day]");
  const empty = root.querySelector("[data-nearby-empty]");
  const example = root.querySelector("[data-ready-route-example]");
  const routeList = root.querySelector("[data-ready-route-list]");
  const photo = root.querySelector("[data-ready-route-photo]");
  const refreshRoutePhotos = routePhotos(photo.closest(".pn-ready-route"), photo);
  const summary = root.querySelector("[data-ready-route-summary]");
  const warning = root.querySelector("[data-ready-route-warning]");
  const emptySummary = summary.textContent;
  const wide = window.matchMedia("(min-width: 1101px)");
  const minutes = item => Number(item.dataset.minutes);
  const plan = items.filter(item => item.checked).sort((a, b) => minutes(a) - minutes(b));
  let manuallyOrdered = false;
  let showExample = plan.length === 0;

  function arrangeCards() {
    if (!wide.matches) return;
    groups.forEach(({ list, cards: groupCards }) => {
      const visible = groupCards.filter(card => !card.hidden);
      const heights = visible.map(card => Math.ceil(card.getBoundingClientRect().height));
      const gap = parseFloat(getComputedStyle(list).columnGap);
      const nextRow = [1, 1];
      visible.forEach((card, index) => {
        const column = index % 2;
        card.style.setProperty("--guide-column", column + 1);
        card.style.setProperty("--guide-row", nextRow[column] + " / span " + heights[index]);
        nextRow[column] += heights[index] + gap;
      });
      list.classList.add("guide__list--stacked");
    });
  }

  function filterCards() {
    const kind = categories.querySelector('[aria-pressed="true"]')?.dataset.chip;
    const bands = distances.find(button => button.getAttribute("aria-pressed") === "true").dataset.distance.split(" ");
    groups.forEach(({ element, cards: groupCards }) => {
      groupCards.forEach(card => {
        const { band, minutes } = card.dataset;
        const matchesDistance = bands.includes(band)
          || (bands.includes("outer") && band === "mid" && Number(minutes) === 30);
        card.hidden = Boolean(kind && kind !== card.dataset.tags)
          || !matchesDistance;
      });
      element.hidden = groupCards.every(card => card.hidden);
    });
    empty.hidden = groups.some(({ element }) => !element.hidden);
    arrangeCards();
  }

  function updateAvailability() {
    // All stops are on Moscow time, even when the guest is planning from abroad.
    const date = new Date(Date.now() + 3 * 3600000);
    const today = (date.getUTCDay() + 6) % 7;
    const weekday = day.value === "today" ? today : Number(day.value);
    date.setUTCDate(date.getUTCDate() + (weekday - today + 7) % 7);
    const month = date.getUTCMonth();
    date.setUTCDate(date.getUTCDate() + 7);
    const lastInMonth = date.getUTCMonth() !== month;
    items.forEach(item => {
      const { days, months, title } = item.dataset;
      const card = item.closest("[data-guide-card]");
      const museum = card.querySelector("[data-museum]")?.dataset.museum;
      const sanitary = lastInMonth && weekday === 2 && (museum === "rudnev" || museum === "dvoryaninovo");
      const closed = sanitary || (days && !days.split(",").includes(String(weekday)))
        || (months && !months.split(",").includes(String(month + 1)));
      card.classList.toggle("is-closed", !showExample && Boolean(closed));
      item.dataset.restriction = "";
      if (museum === "yasnaya" && lastInMonth) {
        if (weekday === 1) item.dataset.restriction = "Дом Толстого закрыт";
        if (weekday === 2) item.dataset.restriction = "Флигель Кузминских закрыт";
      }
      const label = item.checked ? "в плане · убрать" : "в план дня";
      item.nextElementSibling.textContent = label;
      item.setAttribute("aria-label", label + ": " + title);
    });
  }

  function moveButton(item, offset, index) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.move = offset;
    button.dataset.index = index;
    button.disabled = index + offset < 0 || index + offset >= plan.length;
    button.textContent = offset < 0 ? "↑" : "↓";
    button.setAttribute("aria-label", (offset < 0 ? "Поднять в маршруте: " : "Опустить в маршруте: ") + item.dataset.title);
    return button;
  }

  function renderPlan() {
    updateAvailability();

    routeList.replaceChildren(...plan.map((item, index) => {
      const row = document.createElement("li");
      row.dataset.place = item.dataset.key;
      row.dataset.photo = item.dataset.photo || "";
      row.dataset.title = item.dataset.title;
      row.dataset.drive = item.dataset.drive || "";
      const title = document.createElement("b");
      title.textContent = (index + 1) + " · " + item.dataset.title;
      row.append(title);
      if (item.closest(".is-closed") || item.dataset.restriction) {
        const status = document.createElement("span");
        status.textContent = item.dataset.restriction || "В этот день закрыто";
        row.append(status);
      }
      const buttons = document.createElement("div");
      buttons.className = "pn-ready-route__controls";
      if (plan.length > 1) {
        buttons.append(moveButton(item, -1, index), moveButton(item, 1, index));
      }
      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.remove = index;
      remove.textContent = "×";
      remove.setAttribute("aria-label", "Убрать из маршрута: " + item.dataset.title);
      buttons.append(remove);
      row.append(buttons);
      return row;
    }));
    routeList.hidden = !plan.length;
    example.hidden = !showExample;
    refreshRoutePhotos(showExample ? example : routeList, showExample || !plan.length);
    summary.hidden = showExample;
    warning.hidden = plan.length < 4;
    // Между локациями нет замеров. Оценка складывает поездки туда и обратно
    // от глэмпинга; для теплохода в исходных данных указано время рейса.
    const total = plan.reduce((sum, item) => sum + 2 * minutes(item), 0);
    const duration = [total >= 60 && Math.floor(total / 60) + " ч", total % 60 && total % 60 + " мин"].filter(Boolean).join(" ");
    summary.textContent = plan.length ? "В дороге примерно " + duration + " — не считая остановок" : emptySummary;
    arrangeCards();
  }

  categories.addEventListener("click", filterCards);
  distances.forEach(button => button.addEventListener("click", () => {
    distances.forEach(item => item.setAttribute("aria-pressed", String(item === button)));
    filterCards();
  }));
  day.addEventListener("change", () => {
    showExample = false;
    renderPlan();
  });
  function updatePlanItem(item) {
    showExample = false;
    if (item.checked) {
      plan.push(item);
      if (!manuallyOrdered) plan.sort((a, b) => minutes(a) - minutes(b));
    } else {
      plan.splice(plan.indexOf(item), 1);
      if (plan.length < 2) manuallyOrdered = false;
    }
    renderPlan();
  }
  items.forEach(item => item.addEventListener("change", () => updatePlanItem(item)));
  routeList.addEventListener("click", event => {
    const remove = event.target.closest("[data-remove]");
    if (remove) {
      const index = Number(remove.dataset.remove);
      const item = plan[index];
      item.checked = false;
      updatePlanItem(item);
      const nextRow = routeList.children[Math.min(index, plan.length - 1)];
      const nextControl = nextRow?.querySelector("[data-remove]")
        || (item.closest("[data-guide-card]").hidden ? day : item);
      nextControl.focus();
      return;
    }
    const button = event.target.closest("[data-move]");
    if (!button || button.disabled) return;
    const index = Number(button.dataset.index);
    const moved = index + Number(button.dataset.move);
    [plan[index], plan[moved]] = [plan[moved], plan[index]];
    manuallyOrdered = true;
    renderPlan();
    const row = routeList.children[moved];
    (row.querySelector('[data-move="' + button.dataset.move + '"]:enabled') || row.querySelector("button:enabled")).focus();
  });
  root.querySelector("[data-nearby-reset]").addEventListener("click", () => {
    day.value = "today";
    plan.length = 0;
    manuallyOrdered = false;
    showExample = true;
    items.forEach(item => { item.checked = false; });
    categories.querySelector('[data-chip=""]').click();
    distances.find(button => button.dataset.distance === "near").click();
    renderPlan();
  });

  if (window.ResizeObserver) {
    const observer = new ResizeObserver(arrangeCards);
    cards.forEach(card => observer.observe(card));
  }
  document.addEventListener("DOMContentLoaded", () => {
    filterCards();
    renderPlan();
  });
})();
