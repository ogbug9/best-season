// Run: node --test core/tests_kontur.cjs
// A deterministic DOM/SDK boundary for script races; no network or reservations.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../config/static/js/kontur.js'), 'utf8');

function fixture(options = {}) {
  const events = {}, timers = new Map(), frames = [], scripts = [], added = [], goals = [];
  let timerId = 0, initCount = 0, hooks, reloads = 0, renderObserver, initConfig;
  const addConfigs = [];
  function node(id = '') {
    return { id, hidden: false, textContent: '', style: {}, attrs: {},
      setAttribute(k, v) { this.attrs[k] = v; },
      removeAttribute(k) { delete this.attrs[k]; },
      getAttribute(k) { return this.attrs[k] || ''; },
      hasAttribute(k) { return Object.hasOwn(this.attrs, k); },
      addEventListener(k, fn) { this[k] = fn; },
      getClientRects() { return modal.open && !this.hidden ? [{}] : []; },
      getBoundingClientRect() { return { width: modal.open && !this.hidden ? 1176 : 0 }; },
      focus() {}, remove() { this.removed = true; }, querySelector() { return null; },
    };
  }
  const modal = node(); modal.open = false;
  modal.showModal = () => { modal.open = true; };
  modal.close = () => { modal.open = false; modal.onclose(); };
  modal.addEventListener = (k, fn) => { modal['on' + k] = fn; };
  const nodes = {};
  const fallbackForm = node('fallback-form');
  nodes['[data-fallback-form] form, form[data-fallback-form]'] = fallbackForm;
  if (options.fields) nodes['[data-fallback-form] form'] = {elements: options.fields};
  for (const name of ['host', 'fallback', 'loading', 'note', 'retry', 'help', 'catalog', 'selection', 'online']) {
    nodes['[data-booking-' + name + ']'] = node(name);
  }
  const host = nodes['[data-booking-host]']; host.id = 'BookingFormWidget'; host.hidden = true;
  if (options.hourly !== false) {
    const shortcut = nodes['[data-hourly-shortcut]'] = node();
    shortcut.querySelector = () => node();
  }
  host.rendered = false;
  host.querySelector = () => host.rendered ? node('booking-control') : null;
  const fallback = nodes['[data-booking-fallback]']; fallback.hidden = true;
  nodes['[data-fallback-note-idle]'] = node();
  nodes['[data-fallback-note-error]'] = node();
  const containers = ['roomsList', 'hourlyObjectsList', 'availabilityCalendar'].filter(type => options.hourly !== false || type !== 'hourlyObjectsList').map(type => {
    const el = node(type); el.attrs['data-kontur-type'] = type; return el;
  });
  modal.querySelector = key => nodes[key] || null;
  const hourlyText = node();
  hourlyText.attrs['data-hourly-copy'] = '';
  nodes.hourlyText = hourlyText;
  nodes.houseText = node();
  modal.querySelectorAll = selector => selector.includes('data-hourly-copy')
    ? [nodes.houseText, hourlyText] : containers;
  const config = { hotelId: options.missing ? '' : 'configured-in-settings' };
  if (options.fetch) config.errorUrl = '/sboy-vidzheta/';
  const document = {
    // Отсчёт до резервного блока стоит на паузе, пока страница скрыта —
    // в тестах она всегда на экране, иначе таймаут не наступал бы вовсе.
    visibilityState: options.hidden ? 'hidden' : 'visible',
    body: node(), head: { appendChild(s) { scripts.push(s); } },
    querySelector: () => modal,
    // Кнопки Контура не перекрашиваются кодом сайта.
    querySelectorAll: () => options.buttons || [],
    getElementById: () => ({ textContent: JSON.stringify(config) }),
    createElement: () => node(),
    addEventListener: (k, fn) => { events[k] = fn; },
    dispatchEvent: event => {
      if (options.prepare) options.prepare(event);
      return !options.cancelPrepare;
    },
  };
  const window = { bsTrack(goal, params) { goals.push({goal, params}); }, scrollY: 123, scrollTo() {}, location: { reload() { reloads++; } },
    getComputedStyle: el => ({ backgroundColor: el.bg }) };
  const sdk = {
    init(config) {
      initConfig = config;
      initCount++; hooks = config.hooks;
      if (options.throwInit) throw new Error('init');
      if (options.failInit) { hooks.onError(new Error('init')); return; }
      if (!options.asyncInit) hooks.onInit();
    },
    add(config) {
      addConfigs.push(config);
      if (config.type === 'bookingForm') {
        assert.equal(config.inline, true, 'inline belongs to the widget, as in the supplied embed');
        assert.equal(config.appearance.inline, undefined);
      }
      if (config.type === 'availabilityCalendar') assert.equal(config.months, 2);
      assert.equal(modal.open, true, 'add must never run in a closed dialog');
      assert.equal(host.hidden, false, 'booking form must be visible before add');
      assert.equal(nodes['[data-booking-catalog]'].hidden, false);
      added.push(config.type);
      if (config.type === 'bookingForm' && !options.emptyRender) host.rendered = true;
      if (options.failAdd) hooks.onError({ message: 'private details' });
    },
  };
  vm.runInNewContext(source, {
    fetch: options.fetch, FormData: class { append(k, v) { this[k] = v; } },
    CustomEvent: class { constructor(type, options) { this.type = type; Object.assign(this, options); } },
    document, window, requestAnimationFrame(fn) { frames.push(fn); },
    // Отложенная на нулевой задержке работа (загрузка скрипта) раньше висела
    // на requestAnimationFrame и разбиралась через frame(). Кадр заменён на
    // setTimeout(…, 0), потому что в скрытой вкладке rAF не наступает вообще
    // и виджет не запрашивался ни разу. Здесь нулевые таймеры собираются
    // отдельно и по-прежнему разбираются через frame(), а в timers остаётся
    // только пятисекундный отсчёт до резервного блока — его гоняет timeout().
    setTimeout(fn, delay) { if (!delay) { frames.push(fn); return ++timerId; } timers.set(++timerId, fn); return timerId; },
    clearTimeout(id) { timers.delete(id); },
    MutationObserver: class {
      constructor(callback) { this.callback = callback; renderObserver = this; }
      observe() {}
      disconnect() { this.disconnected = true; }
    },
  });
  function click(selector, houseId, attributes = {}) {
    const target = node();
    target.closest = s => s === selector ? target : options.parents?.[s] || null;
    if (houseId !== undefined) target.attrs['data-house-id'] = houseId;
    Object.assign(target.attrs, attributes);
    events.click({ target, preventDefault() {} });
  }
  function frame() { while (frames.length) frames.shift()(); }
  function load() { window.HotelWidget = sdk; scripts.at(-1).onload(); frame(); }
  return { window, modal, nodes, host, fallback, scripts, added, click, frame, load,
    addConfigs, goals, events, fallbackForm, get initConfig() { return initConfig; },
    render() { host.rendered = true; if (renderObserver && !renderObserver.disconnected) renderObserver.callback(); },
    open() { click('[data-booking-open]'); frame(); },
    close() { click('[data-booking-close]'); },
    timeout() { const pending = [...timers.values()]; timers.clear(); pending.forEach(fn => fn()); },
    get initCount() { return initCount; }, get hooks() { return hooks; }, get reloads() { return reloads; },
  };
}

test('lazy loading and all four visible containers are registered once across reopenings', () => {
  const f = fixture(); assert.equal(f.scripts.length, 0);
  f.open(); f.load(); f.close(); f.open();
  assert.equal(f.initCount, 1);
  assert.deepEqual(f.added, ['bookingForm', 'roomsList', 'hourlyObjectsList', 'availabilityCalendar']);
  assert.equal(f.fallback.hidden, true);
});
test('script arriving after close waits for reopening', () => {
  const f = fixture(); f.open(); f.close(); f.load();
  assert.equal(f.initCount, 0);
  f.open(); assert.equal(f.initCount, 1);
});
test('close before the layout frame does not load the script', () => {
  const f = fixture(); f.click('[data-booking-open]'); f.close(); f.frame();
  assert.equal(f.scripts.length, 0);
  f.open(); assert.equal(f.scripts.length, 1);
});
test('double open does not create extra scripts or timers', () => {
  const f = fixture(); f.open(); f.open();
  assert.equal(f.scripts.length, 1); f.load(); assert.equal(f.initCount, 1);
});
test('timeout is terminal for late script events', () => {
  const f = fixture(); f.open(); f.timeout(); f.load();
  assert.equal(f.initCount, 0); assert.equal(f.fallback.hidden, false); assert.equal(f.host.hidden, true);
});
test('a failed report does not silence a new widget attempt', () => {
  let reports = 0;
  const f = fixture({ fetch: async () => { reports++; return { ok: false }; } });
  f.open(); f.scripts[0].onerror();
  f.click('[data-booking-retry]'); f.frame();
  f.scripts[1].onerror();
  assert.equal(reports, 2);
});
test('script error can be retried while preserving the fallback DOM', () => {
  const f = fixture(); f.open(); f.scripts[0].onerror();
  f.fallback.draft = 'typed request'; f.click('[data-booking-retry]'); f.frame();
  assert.equal(f.scripts.length, 2); assert.equal(f.scripts[0].removed, true);
  f.load(); assert.equal(f.initCount, 1); assert.equal(f.fallback.draft, 'typed request');
});
test('callbacks from an abandoned attempt cannot poison the retry', () => {
  const f = fixture(); f.open(); const lateError = f.scripts[0].onerror;
  f.timeout(); f.click('[data-booking-retry]'); f.frame(); lateError(); f.load();
  assert.equal(f.fallback.hidden, true);
});
test('init exception exposes fallback and an explicit full reload, never a second init', () => {
  const f = fixture({ throwInit: true }); f.open(); f.load();
  assert.equal(f.fallback.hidden, false);
  assert.equal(f.nodes['[data-booking-retry]'].textContent, 'Перезагрузить страницу');
  f.click('[data-booking-retry]'); assert.equal(f.reloads, 1); assert.equal(f.initCount, 1);
});
test('provider error during add stops further registration', () => {
  const f = fixture({ failAdd: true }); f.open(); f.load();
  assert.equal(f.fallback.hidden, false); assert.deepEqual(f.added, ['bookingForm']);
});
test('synchronous init error does not call add on newly hidden containers', () => {
  const f = fixture({ failInit: true }); f.open(); f.load();
  assert.equal(f.fallback.hidden, false); assert.equal(f.added.length, 0);
});
test('late onInit cannot hide fallback after a timeout', () => {
  const f = fixture({ asyncInit: true }); f.open(); f.load(); f.timeout(); f.hooks.onInit();
  assert.equal(f.fallback.hidden, false); assert.equal(f.host.hidden, true);
});
test('reopening a pending init does not initialize again', () => {
  const f = fixture({ asyncInit: true }); f.open(); f.load(); f.close(); f.open(); f.hooks.onInit();
  assert.equal(f.initCount, 1); assert.equal(f.fallback.hidden, true);
});
test('empty configuration shows the working request form without network', () => {
  const f = fixture({ missing: true }); f.open();
  assert.equal(f.scripts.length, 0); assert.equal(f.fallback.hidden, false);
});
test('provider runtime/booking failure exposes fallback', () => {
  const f = fixture(); f.open(); f.load(); f.hooks.onError(new Error('booking'));
  assert.equal(f.fallback.hidden, false); assert.equal(f.host.hidden, true);
});

test("invalid panel selection prevents opening and loading", () => {
  const f = fixture({cancelPrepare: true}); f.open();
  assert.equal(f.modal.open, false); assert.equal(f.scripts.length, 0);
});

test('card house transfers and generic entry clears previous card context', () => {
  const fields = Object.fromEntries(['house','date_from','date_to','guests','children','pets'].map(k=>[k,{value:'old'}]));
  const f = fixture({fields});
  f.click('[data-booking-open]', '28');
  assert.equal(fields.house.value, '28'); assert.equal(fields.date_to.value, '');
  f.modal.scrollTop = 1200;
  f.close(); f.open();
  assert.equal(fields.house.value, '');
  assert.equal(f.modal.scrollTop, 0);
});

test('manual request closes with the booking shell and stays hidden on reopening', () => {
  const f = fixture(); f.open(); f.load();
  f.click('[data-booking-request]');
  assert.equal(f.fallback.hidden, false);
  f.close(); f.open();
  assert.equal(f.fallback.hidden, true);
  assert.equal(f.initCount, 1);
});

test('hidden hourly section is not registered with SDK', () => {
  const f = fixture({hourly:false}); f.open(); f.load();
  assert.deepEqual(f.added, ['bookingForm', 'roomsList', 'availabilityCalendar']);
});

test('submitting fallback DOM does not count as accepted request', () => {
  const f = fixture({missing:true}); f.open();
  if (f.fallbackForm.submit) f.fallbackForm.submit();
  if (f.events.submit) f.events.submit({target:f.fallbackForm});
  assert.equal(f.goals.some(e => e.goal === 'booking_fallback_submitted' || e.goal === 'form_submitted'), false);
});

test('booking hooks forward only totals and ids to shared analytics', () => {
  const f = fixture(); f.open(); f.load();
  const booking = {price:12300,id:'b-1',customer:{name:'Private'},fio:'Private',phone:'Private',email:'Private'};
  f.hooks.onBooking([booking]); f.hooks.onHourlyBooking([booking]);
  for(const name of ['booking_completed','hourly_booking_completed']) {
    const goal = f.goals.find(e => e.goal === name);
    assert.deepEqual(JSON.parse(JSON.stringify(goal.params)), {price:12300,currency:'RUB',bookings:'b-1',entry_point:''});
    assert.equal(JSON.stringify(goal).includes('Private'),false);
  }
  const purchases = (f.window.dataLayer || []).filter(e => e.ecommerce);
  assert.equal(purchases.length, 0, 'a reservation is not a payment');
});

test('booking goals ignore invalid callbacks and count each new reservation once', () => {
  const f = fixture(); f.open(); f.load();
  const a = {id:'a', price:123.1, prepayment:60, comment:'Private'};
  const b = {id:'b', price:0.2};
  for (const input of [null, [], {}, [null, {id:' ',price:80}, {price:2},
    {id:'a', price:Infinity}, {id:'b', price:-1}, {id:'c', price:'8'}]]) f.hooks.onBooking(input);
  f.hooks.onBooking([a, a, b]);
  f.hooks.onBooking([b, a]);
  f.hooks.onBooking([a, {id:'c',price:0}]);
  f.hooks.onHourlyBooking([b, b]);
  f.hooks.onHourlyBooking([b]);
  const events = f.goals.filter(e => e.goal.endsWith('booking_completed'));
  assert.deepEqual(events.map(e => [e.goal, e.params.bookings, e.params.price]), [
    ['booking_completed','a,b',123.3], ['booking_completed','c',0],
    ['hourly_booking_completed','b',0.2],
  ]);
  assert.doesNotMatch(JSON.stringify(f.goals), /Private|prepayment|booking_paid/);
});

test('diagnostic separates runtime errors and strips guest details', () => {
  let signal;
  const f = fixture({ fetch: async (_, req) => { signal = req.body; } });
  f.click('[data-booking-open]', undefined, {'data-booking-source':'home-search'});
  f.frame(); f.load();
  f.hooks.onError({status:503, message:'Private'});
  assert.equal(signal.phase, 'active');
  assert.equal(signal.source, 'home-search');
  assert.equal(signal.status, '503');
  assert.ok(!JSON.stringify(signal).includes('Private'));
});

test('selection reminder uses prepared request values and never passes them to the SDK', () => {
  const fields = Object.fromEntries(['house','date_from','date_to','guests','children','pets'].map(k=>[k,{value:''}]));
  const f = fixture({ fields, prepare() {
    Object.assign(fields.date_from, {value:'2026-10-04'});
    Object.assign(fields.date_to, {value:'2026-10-06'});
    fields.guests.value = '3'; fields.children.value = '1'; fields.pets.value = '1';
  }});
  f.click('[data-booking-open]', '28', {'data-house-title':'Первый домик', 'data-pms-name':'Дом №1'});
  f.frame(); f.load();
  const reminder = f.nodes['[data-booking-selection]'];
  assert.equal(reminder.hidden, false);
  assert.match(reminder.textContent, /Первый домик.*Дом №1.*04\.10\.2026.*06\.10\.2026.*Гостей: 3.*Из них детей: 1.*Питомцев: 1/);
  assert.equal(fields.house.value, '28');
  for (const config of [f.initConfig, ...f.addConfigs]) {
    for (const key of ['house', 'roomId', 'categoryId', 'date_from', 'date_to', 'guests', 'children', 'pets']) {
      assert.equal(config[key], undefined, 'unsupported prefill must not be sent to HotelWidget');
    }
  }
  f.close();
});

test('standalone service calculator passes hours and estimate to fallback', () => {
  const fields = {calculation: {value: ''}};
  const f = fixture({fields, parents: {'.t-calc': {
    querySelector: key => ({textContent: key === '[data-hours-value]' ? '4 ч' : '8 000 ₽'}),
  }}});
  f.click('[data-booking-open]', undefined, {'data-hourly-service': 'Русская баня'});
  assert.match(fields.calculation.value, /Русская баня.*4 ч.*8 000 ₽/);
});

test('hourly reminder keeps the calculator estimate only for the current opening', () => {
  const fields = {calculation: {value: ''}, message: {value: 'Перезвоните'}};
  const f = fixture({fields, parents: {'.ref-calculator, .service-card': {
    querySelector: key => ({textContent: key === '[data-hours-value]' ? '2 ч' : '4 000 ₽'}),
  }}});
  f.click('[data-booking-open]', undefined, {'data-hourly-service': 'Русская баня'});
  const shortcut = f.nodes['[data-hourly-shortcut]'];
  assert.equal(shortcut.hidden, true);
  f.frame();
  assert.equal(f.scripts.length, 0);
  assert.equal(f.fallback.hidden, false);
  assert.equal(f.nodes['[data-booking-online]'].hidden, true);
  assert.match(f.nodes['[data-booking-selection]'].textContent, /Русская баня.*2 ч.*4 000 ₽/);
  assert.match(f.nodes['[data-booking-note]'].textContent, /Заявка на услугу/);
  assert.match(fields.calculation.value, /Русская баня.*2 ч/);
  assert.equal(f.nodes.hourlyText.hidden, false);
  assert.equal(f.nodes.houseText.hidden, true);
  f.close(); f.open();
  assert.equal(f.nodes['[data-booking-online]'].hidden, false);
  assert.equal(f.fallback.hidden, true);
  assert.equal(f.nodes.hourlyText.hidden, true);
  assert.equal(f.nodes.houseText.hidden, false);
  assert.equal(fields.calculation.value, '');
  assert.equal(fields.message.value, 'Перезвоните');
  assert.doesNotMatch(f.nodes['[data-booking-note]'].textContent, /вручную/);
  assert.equal(shortcut.hidden, true);
  assert.equal(f.nodes['[data-booking-selection]'].hidden, true);
});

test('weekend estimate keeps dates, guests and selected extras without the base price', () => {
  const elements = {house: {selectedOptions: [{textContent: 'Дом №2 — от 8 000 ₽', dataset: {houseId: '26'}}]}};
  for (const [name, value] of Object.entries({date_from:'2026-12-21', nights:'2', adults:'3', pets:'1', banya:'0', besedka:'3'})) {
    elements[name] = {value};
  }
  const fields = Object.fromEntries(['house','date_from','date_to','guests','children','pets','calculation'].map(k=>[k,{value:''}]));
  const f = fixture({fields, parents:{'[data-weekend-calc]': {elements}}});
  f.open();
  assert.equal(fields.house.value, '26');
  assert.equal(fields.date_from.value, '2026-12-21');
  assert.equal(fields.date_to.value, '2026-12-23');
  assert.equal(fields.guests.value, '3');
  assert.equal(fields.pets.value, '1');
  const text = f.nodes['[data-booking-selection]'].textContent;
  assert.match(text, /Дом №2.*21\.12\.2026.*Ночей: 2.*Гостей: 3.*Питомцев: 1.*Корабль.*3 ч/);
  assert.doesNotMatch(text, /8 000|Баня/);
  f.close();
  elements.date_from.value = '2026-12-31';
  f.open();
  assert.equal(fields.date_to.value, '2027-01-02');
});

test('generic entry removes the previous house reminder', () => {
  const fields = Object.fromEntries(['house','date_from','date_to','guests','children','pets'].map(k=>[k,{value:''}]));
  const f = fixture({fields});
  f.click('[data-booking-open]', '28', {'data-house-title':'Первый домик'});
  assert.equal(f.nodes['[data-booking-selection]'].hidden, false);
  f.close(); f.open();
  assert.equal(f.nodes['[data-booking-selection]'].hidden, true);
  assert.equal(f.nodes['[data-booking-selection]'].textContent, '');
});

test('cancelled preparation preserves the previous request context', () => {
  const fields = Object.fromEntries(['house','date_from','date_to','guests','children','pets'].map(k=>[k,{value:'saved'}]));
  const f = fixture({fields, cancelPrepare:true});
  f.click('[data-booking-open]', '28');
  assert.equal(f.modal.open, false);
  for (const field of Object.values(fields)) assert.equal(field.value, 'saved');
});

// Свёрнутая вкладка: гость нажал «Забронировать» и переключился в другое
// приложение. Раньше загрузка скрипта висела на requestAnimationFrame, кадр
// в скрытой вкладке не наступал, и виджет не запрашивался ни разу — зато
// пятисекундный таймер шёл и подменял бронирование резервной формой с
// текстом «онлайн-бронирование временно недоступно», а владельцу уходило
// ложное уведомление о сбое. Проверено на живом виджете: сам скрипт
// Контура поднимается за ~55 мс и на скрытой странице тоже.
test('hidden tab still requests the widget and does not fall back while away', () => {
  const f = fixture({ hidden: true });
  f.open();
  assert.equal(f.scripts.length, 1, 'скрипт должен быть запрошен и в скрытой вкладке');
  f.timeout();
  assert.equal(f.fallback.hidden, true, 'пока страница скрыта, отсчёт до резервного блока не идёт');
  f.load();
  assert.equal(f.initCount, 1);
  assert.equal(f.host.hidden, false);
});
test('onInit without a rendered booking form falls back after five seconds', () => {
  const f = fixture({ emptyRender: true }); f.open(); f.load();
  assert.equal(f.fallback.hidden, true);
  f.timeout();
  assert.equal(f.fallback.hidden, false); assert.equal(f.host.hidden, true);
  f.render();
  assert.equal(f.fallback.hidden, false, 'late rendering must not undo the fallback');
});
test('booking form rendered after onInit becomes ready before timeout', () => {
  const f = fixture({ emptyRender: true }); f.open(); f.load();
  f.render(); f.timeout();
  assert.equal(f.fallback.hidden, true); assert.equal(f.host.hidden, false);
});
test('provider default theme is used and buttons are not recolored by the site', () => {
  const pay = { bg: 'rgb(155, 80, 38)', dataset: {} };
  const more = { bg: 'rgb(255, 255, 255)', dataset: {} };
  const book = { bg: 'rgb(230, 223, 209)', dataset: {}, disabled: true };
  const f = fixture({ buttons: [pay, more, book] });
  f.open(); f.load(); f.timeout();
  assert.equal(f.initConfig.theme, undefined, 'HotelWidget получает стандартную тему провайдера');
  for (const button of [pay, more, book]) {
    assert.equal(button.dataset.bsKind, undefined, 'скрипт сайта не добавляет маркеры пользовательской темы');
  }
});
