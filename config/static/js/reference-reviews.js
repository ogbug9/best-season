(function () {
  "use strict";

  const feed = document.querySelector("[data-review-feed]");
  const button = feed && feed.querySelector("[data-review-expand]");
  if (!button) return;

  if (feed.hasAttribute("data-review-expanded")) {
    button.hidden = true;
    return;
  }

  button.addEventListener("click", function () {
    feed.setAttribute("data-review-expanded", "");
    button.setAttribute("aria-expanded", "true");
    const firstFilter = feed.querySelector(".ref-reviews__filters button");
    if (firstFilter) firstFilter.focus();
    button.hidden = true;
  });
})();
