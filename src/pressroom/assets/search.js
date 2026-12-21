// The search page: finds pages holding every word typed, titles first, with a line around the first word found.
(function () {
  'use strict';
  var pages = window.PRESSROOM_SEARCH || [];
  var box = document.getElementById('search-q');
  var list = document.getElementById('search-results');
  var count = document.getElementById('search-count');
  var me = (document.currentScript && document.currentScript.getAttribute('src')) || '/res/search.js';
  var root = me.split('?')[0].replace(/res\/search\.js$/, '');
  var disk = location.protocol === 'file:';
  if (!box || !list) return;

  function fold(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }
  pages.forEach(function (p) { p.ft = fold(p.t); p.fx = fold(p.x); });

  function line(p, words) {
    var at = -1;
    words.forEach(function (w) { var i = p.fx.indexOf(w); if (i >= 0 && (at < 0 || i < at)) at = i; });
    if (at < 0) return p.x.slice(0, 160);
    var start = Math.max(0, at - 70);
    var gap = p.x.indexOf(' ', start);
    if (start && gap >= 0 && gap < at) start = gap + 1;
    var end = Math.min(p.x.length, at + 110);
    return (start ? '… ' : '') + p.x.slice(start, end).trim() + (end < p.x.length ? ' …' : '');
  }

  function show() {
    var q = box.value.trim();
    var words = fold(q).split(/\s+/).filter(Boolean);
    list.textContent = '';
    if (!words.length) { count.textContent = ''; return; }
    var found = pages.filter(function (p) {
      return words.every(function (w) { return p.ft.indexOf(w) >= 0 || p.fx.indexOf(w) >= 0; });
    });
    found.sort(function (a, b) {
      var ta = words.every(function (w) { return a.ft.indexOf(w) >= 0; }) ? 0 : 1;
      var tb = words.every(function (w) { return b.ft.indexOf(w) >= 0; }) ? 0 : 1;
      return ta - tb || (b.d || '').localeCompare(a.d || '');
    });
    count.textContent = found.length === 1 ? '1 page' : found.length + ' pages';
    found.slice(0, 50).forEach(function (p) {
      var li = document.createElement('li');
      var a = document.createElement('a');
      a.href = root + p.u + (disk && /\/$/.test(p.u) ? 'index.html' : '');
      a.textContent = p.t;
      var meta = document.createElement('span');
      meta.className = 'search-meta';
      meta.textContent = [p.s, p.d].filter(Boolean).join(' · ');
      var text = document.createElement('p');
      text.textContent = line(p, words);
      li.appendChild(a);
      if (meta.textContent) li.appendChild(meta);
      li.appendChild(text);
      list.appendChild(li);
    });
    if (history.replaceState) history.replaceState(null, '', '?q=' + encodeURIComponent(q));
  }

  var given = new URLSearchParams(location.search).get('q');
  if (given) box.value = given;
  box.addEventListener('input', show);
  document.getElementById('search-form').addEventListener('submit', function (e) { e.preventDefault(); show(); });
  show();
})();
