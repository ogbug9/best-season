(function () {
  "use strict";
  var root = document.querySelector("[data-about-quiz]");
  if (!root) return;
  var content = root.querySelector("[data-quiz-content]");
  var data = root.querySelector("#about-quiz-data");
  if (!content || !data) return;
  var config = JSON.parse(data.textContent);
  var questions = config.questions;
  var praise = config.praise;
  if (!questions.length) return;
  var index = 0, score = 0;
  function scoreText() {
    return score + "/" + questions.length;
  }
  function element(tag, text, cls) {
    var node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function render(moveFocus) {
    content.replaceChildren();
    if (index === questions.length) {
      content.appendChild(element("p", scoreText(), "about-quiz__score about-quiz__score--final"));
      content.appendChild(element("h3", score === questions.length ? config.perfect : config.result_title, "about-quiz__question"));
      content.appendChild(element("p", config.result_text, "about-quiz__story"));
      var actions = element("div", "", "about-quiz__actions");
      var book = element("button", config.book, "btn btn--primary");
      book.type = "button";
      book.setAttribute("data-booking-open", "");
      book.setAttribute("data-entry-point", "7");
      actions.appendChild(book);
      var reset = element("button", config.reset, "btn btn--outline");
      reset.type = "button";
      reset.addEventListener("click", function () { index = 0; score = 0; render(true); });
      actions.appendChild(reset);
      content.appendChild(actions);
      if (moveFocus) book.focus();
      return;
    }
    var question = questions[index];
    content.appendChild(element("p", "Вопрос " + (index + 1) + " из " + questions.length));
    var counter = element("p", "Правильных ответов: " + scoreText(), "about-quiz__score");
    content.appendChild(counter);
    content.appendChild(element("h3", question[0], "about-quiz__question"));
    var options = element("div", "", "about-quiz__options");
    question[1].forEach(function (label, i) {
      var button = element("button", label, "btn btn--outline");
      button.type = "button";
      button.addEventListener("click", function () {
        if (button.disabled) return;
        var correct = i === question[2];
        if (correct) {
          score++;
          counter.textContent = "Правильных ответов: " + scoreText();
        }
        button.classList.add(correct ? "about-quiz__answer--correct" : "about-quiz__answer--incorrect");
        button.setAttribute("aria-label", label + (correct ? " — верно" : " — неверно"));
        options.querySelectorAll("button").forEach(function (b) { b.disabled = true; });
        var feedback = correct ? praise[Math.floor(Math.random() * praise.length)] : question[3];
        content.appendChild(element("p", feedback, "about-quiz__story"));
        var next = element("button", index === questions.length - 1 ? config.finish : config.next, "btn btn--primary");
        next.type = "button";
        next.addEventListener("click", function () { index++; render(true); });
        content.appendChild(next);
        next.focus();
      }, { once: true });
      options.appendChild(button);
    });
    content.appendChild(options);
    if (moveFocus && options.firstElementChild) options.firstElementChild.focus();
  }
  render();
}());
