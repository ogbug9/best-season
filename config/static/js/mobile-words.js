(() => {
  const body = document.body;
  if (body.matches('.page-home, .page-houses, .page-promotions, .page-house, .page-about')
    || body.querySelector('.legal-document')) return;

  const mobile = window.matchMedia('(max-width: 699px)');
  const compound = /[\p{L}\p{N}]+(?:[-\u2010\u2013][\p{L}\p{N}]+)+/gu;
  const skipped = 'script, style, noscript, template, svg, textarea, select, [contenteditable], .kontur-host, .react-ui';

  function protectCompounds() {
    if (!mobile.matches) return;
    mobile.removeEventListener('change', protectCompounds);
    const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        return /[-\u2010\u2013]/.test(node.data) && !node.parentElement.closest(skipped)
          ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      },
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);

    for (const node of nodes) {
      const matches = [...node.data.matchAll(compound)];
      if (!matches.length) continue;

      // Keep each original text run in a single item in flex and grid layouts.
      const run = document.createElement('span');
      let end = 0;
      for (const match of matches) {
        run.append(node.data.slice(end, match.index));
        const word = document.createElement('span');
        word.className = 'mobile-compound';
        word.textContent = match[0];
        run.append(word);
        end = match.index + match[0].length;
      }
      run.append(node.data.slice(end));
      node.replaceWith(run);
    }
  }

  mobile.addEventListener('change', protectCompounds);
  protectCompounds();
})();
