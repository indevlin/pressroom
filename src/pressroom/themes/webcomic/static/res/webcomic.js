// Arrow keys turn pages; Random picks from the section's pages.json.
(function () {
  'use strict';

  document.addEventListener('keydown', function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (/^(INPUT|TEXTAREA|SELECT|VIDEO|AUDIO)$/.test(document.activeElement.tagName)) return;
    var rel = { ArrowLeft: 'prev', ArrowRight: 'next' }[e.key];
    var link = rel && document.querySelector('.controls a[rel="' + rel + '"]');
    if (link) location.href = link.href;
  });

  document.querySelectorAll('[data-random]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey) return;
      e.preventDefault();
      fetch(link.dataset.random)
        .then(function (r) { return r.json(); })
        .then(function (pages) {
          var others = pages.filter(function (p) { return p !== location.pathname; });
          location.href = others[Math.floor(Math.random() * others.length)] || link.href;
        })
        .catch(function () { location.href = link.href; });
    });
  });
})();
