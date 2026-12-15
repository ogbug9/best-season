(function () {
  "use strict";

  var maps = document.querySelectorAll(".contact-map[data-yandex-map]");
  if (!maps.length) return;

  var apiPromise;

  function loadApi(key) {
    if (window.ymaps3) return Promise.resolve();
    if (apiPromise) return apiPromise;

    apiPromise = new Promise(function (resolve, reject) {
      var script = document.createElement("script");
      // Yandex checks the site's origin. Keep the page path and query private.
      script.referrerPolicy = "strict-origin";
      script.src = "https://api-maps.yandex.ru/v3/?apikey=" + encodeURIComponent(key) + "&lang=ru_RU";
      script.async = true;
      script.onload = resolve;
      script.onerror = reject;
      document.head.appendChild(script);
    });
    return apiPromise;
  }

  function addMarker(map, YMapDefaultFeaturesLayer, YMapMarker) {
    map.addChild(new YMapDefaultFeaturesLayer());
    var marker = document.createElement("div");
    marker.className = "contact-map__marker";
    marker.setAttribute("aria-label", "Лучший сезон — глэмпинг");
    marker.innerHTML = '<svg viewBox="0 0 36 44" fill="none" aria-hidden="true"><path d="M18 42S3 25.9 3 16.8a15 15 0 1 1 30 0C33 25.9 18 42 18 42Z" fill="#F7F1E8" stroke="currentColor" stroke-width="3.5"/><circle cx="18" cy="16.5" r="5" fill="currentColor"/></svg>';
    map.addChild(new YMapMarker({coordinates: [37.277633, 54.726804]}, marker));
  }

  function init(container) {
    var key = container.dataset.apiKey;
    var target = container.querySelector(".contact-map__api");
    var fallback = container.querySelector(".contact-map__frame");
    var phase = "загрузка API";

    loadApi(key)
      .then(function () {
        phase = "готовность API";
        return window.ymaps3.ready;
      })
      .then(function () {
        phase = "создание карты";
        var api = window.ymaps3;
        var map = new api.YMap(target, {
          location: {center: [37.277633, 54.726804], zoom: 16.5},
          mode: "vector",
          controls: []
        });

        map.addChild(new api.YMapDefaultSchemeLayer({
          customization: [
            {tags: {any: ["land"]}, elements: "geometry", stylers: [{color: "#f4f1e7"}]},
            {tags: {any: ["water"]}, elements: "geometry", stylers: [{color: "#9bc7dc"}]},
            {tags: {any: ["park", "landscape"]}, elements: "geometry", stylers: [{color: "#d2d9b2"}]},
            {tags: {any: ["road"]}, elements: "geometry", stylers: [{color: "#c6c7a8"}]},
            {tags: {any: ["building"]}, elements: "geometry", stylers: [{color: "#d9d5c6"}]},
            {tags: {any: ["poi"]}, elements: "label.icon", stylers: [{visibility: "off"}]}
          ]
        }));
        addMarker(map, api.YMapDefaultFeaturesLayer, api.YMapMarker);
        container.classList.add("contact-map--api-ready");
        if (fallback) fallback.hidden = true;
      })
      .catch(function (error) {
        if (window.console && window.console.error) {
          window.console.error("Яндекс Карты: сбой на этапе «" + phase + "» (" + ((error && error.name) || "ошибка") + ")");
        }
        container.classList.add("contact-map--api-error");
        if (fallback) fallback.hidden = false;
      });
  }

  function start() {
    maps.forEach(function (container) {
      if (!("IntersectionObserver" in window)) {
        init(container);
        return;
      }
      var observer = new IntersectionObserver(function (entries) {
        if (!entries.some(function (entry) { return entry.isIntersecting; })) return;
        observer.disconnect();
        init(container);
      }, {rootMargin: "250px"});
      observer.observe(container);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, {once: true});
  } else {
    start();
  }
}());
