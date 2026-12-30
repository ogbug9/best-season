const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function calculator() {
  const out = {};
  const elements = {
    arrival: {value:'2027-02-20'}, cancel_date: {value:'2027-02-13'},
    holiday: {checked:false}, paid: {value:'8000.50',validity:{valid:true}},
  };
  let update;
  const form = {elements, querySelector: () => out, addEventListener(_, fn) { update = fn; }};
  const document = {querySelectorAll: selector => selector === '[data-cancel-calc]' ? [form] : []};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../config/static/js/dop.js'), 'utf8'), {document});
  return {elements, result() { update(); return out.textContent.replace(/\u00a0/g,' '); }};
}

test('direct refund uses calendar days and keeps kopecks on each side of the cutoffs', () => {
  const {elements, result} = calculator();
  for (const [days, expected] of [[7,'100% предоплаты — 8 000,50 ₽'], [6,'50% предоплаты — 4 000,25 ₽'],
      [4,'50% предоплаты — 4 000,25 ₽'], [3,'0% предоплаты — 0 ₽'], [0,'0% предоплаты — 0 ₽']]) {
    elements.cancel_date.value = '2027-02-' + (20-days);
    assert.ok(result().endsWith(expected + '.'), result());
  }
  elements.holiday.checked = true;
  elements.cancel_date.value = '2027-02-06';
  assert.match(result(), /100% предоплаты — 8 000,50 ₽/);
  elements.cancel_date.value = '2027-02-07';
  assert.match(result(), / 0% предоплаты — 0 ₽/);
});

test('refund handles optional amount, invalid input, half kopeck and reversed dates', () => {
  const {elements, result} = calculator();
  elements.cancel_date.value = '2027-02-15';
  elements.paid.value = '';
  assert.match(result(), /50% предоплаты\.$/);
  elements.paid.value = '5.01';
  assert.match(result(), /50%.*округлением/);
  elements.paid.validity.valid = false;
  assert.match(result(), /точностью до копейки/);
  elements.paid.validity.valid = true;
  elements.cancel_date.value = '2027-02-21';
  assert.match(result(), /позже заезда/);
  elements.cancel_date.value = '';
  assert.match(result(), /Укажите даты/);
});
