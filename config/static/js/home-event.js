(() => {
  const banner = document.querySelector('[data-home-event]');
  if (!banner) return;

  const storageKey = `home-event-dismissed:${banner.dataset.homeEvent}`;
  try {
    if (sessionStorage.getItem(storageKey)) {
      banner.hidden = true;
      return;
    }
  } catch {
    // Закрытие работает и при недоступном хранилище.
  }

  banner.classList.add('is-visible');
  const cookie = document.querySelector('[data-cookie-banner]');
  const cookieObserver = cookie && window.ResizeObserver
    ? new ResizeObserver(() => {
        const clearance = cookie.hidden ? 0 : window.innerHeight - cookie.getBoundingClientRect().top + 12;
        banner.style.setProperty('--home-event-cookie-clearance', clearance + 'px');
      })
    : null;
  cookieObserver?.observe(cookie);

  const close = banner.querySelector('.home-event__close');
  close.hidden = false;
  close.addEventListener('click', () => {
    banner.hidden = true;
    cookieObserver?.disconnect();
    try {
      sessionStorage.setItem(storageKey, '1');
    } catch {
      // Баннер уже закрыт на текущей странице.
    }
  });
})();
