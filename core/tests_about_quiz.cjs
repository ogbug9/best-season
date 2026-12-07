const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

const script = fs.readFileSync(path.join(__dirname, '../config/static/js/about-quiz.js'), 'utf8');
const defaults = JSON.parse(fs.readFileSync(path.join(__dirname, 'data/about_quiz.json'), 'utf8'));

function createQuiz(config = defaults) {
  let focused;
  class Element {
    constructor(tag) {
      this.tagName = tag;
      this.children = [];
      this.attrs = {};
      this.events = {};
      this.disabled = false;
      this.className = '';
      this.classList = {add: name => { this.className = [this.className, name].filter(Boolean).join(' '); }};
    }
    setAttribute(name, value) { this.attrs[name] = value; }
    appendChild(child) { this.children.push(child); return child; }
    replaceChildren() { this.children = []; }
    get firstElementChild() { return this.children[0]; }
    querySelectorAll(selector) { return selector === 'button' ? this.children.filter(child => child.tagName === 'button') : []; }
    addEventListener(name, fn) { this.events[name] = fn; }
    focus() { focused = this; }
    click() { if (!this.disabled && this.events.click) this.events.click(); }
  }
  const content = new Element('div');
  const data = {...config, questions: config.questions.map(q => [
    q.prompt, q.options.map(option => option.label), q.options.findIndex(option => option.correct), q.explanation,
  ])};
  const root = { querySelector: selector => selector === '#about-quiz-data' ? {textContent: JSON.stringify(data)} : content };
  const document = { querySelector: () => root, createElement: tag => new Element(tag) };
  vm.runInNewContext(script, { document });
  return { content, get focused() { return focused; } };
}

for (const [name, correctCount] of [
  ['все правильные', 6], ['пять правильных', 5], ['четыре правильных', 4],
  ['три правильных', 3], ['два правильных', 2], ['один правильный', 1], ['без правильных', 0],
]) {
  test('викторина: ' + name, () => {
    const quiz = createQuiz();
    const correct = [1, 1, 2, 0, 1, 0];
    for (let i = 0; i < 6; i++) {
      assert.equal(quiz.content.children[0].textContent, `Вопрос ${i + 1} из 6`);
      const options = quiz.content.children[3].children;
      const selected = i < correctCount ? correct[i] : (correct[i] + 1) % 3;
      options[selected].click();
      assert.equal(quiz.content.children[4].className, 'about-quiz__story');
      assert.ok(options.every(option => option.disabled));
      assert.ok(options[selected].className.includes(i < correctCount ? 'about-quiz__answer--correct' : 'about-quiz__answer--incorrect'));
      options[selected].click();
      assert.equal(quiz.content.children.length, 6);
      const next = quiz.content.children[5];
      assert.equal(quiz.focused, next);
      next.click();
    }
    assert.equal(quiz.content.children[0].textContent, correctCount + '/6');
    assert.equal(quiz.content.children[1].textContent, correctCount === 6 ? defaults.perfect : defaults.result_title);
    assert.equal(quiz.content.children[2].textContent, defaults.result_text);
    const [book, reset] = quiz.content.children[3].children;
    assert.equal(book.textContent, 'Свободные даты');
    assert.ok(Object.hasOwn(book.attrs, 'data-booking-open'));
    assert.equal(book.attrs['data-entry-point'], '7');
    assert.equal(quiz.focused, book);
    reset.click();
    assert.equal(quiz.content.children[0].textContent, 'Вопрос 1 из 6');
  });
}

test('викторина читает редакторскую формулировку и порядок вариантов', () => {
  const quiz = createQuiz({...defaults, questions: [{
    prompt: 'Вопрос редактора',
    options: [{label: 'Первый', correct: false}, {label: 'Второй', correct: true}],
    explanation: 'Пояснение редактора',
  }]});
  assert.equal(quiz.content.children[2].textContent, 'Вопрос редактора');
  quiz.content.children[3].children[1].click();
  quiz.content.children[5].click();
  assert.equal(quiz.content.children[0].textContent, '1/1');
});
