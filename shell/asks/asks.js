// "What this TV asks": ES5 only (the TV runs Chromium 63).
(function () {
  var cfg = window.SHELL_CONFIG || {};
  var m = /[?&]brain=([^&]+)/.exec(location.search);
  var BRAIN = m ? decodeURIComponent(m[1]) : (cfg.brain || '');
  var dev = /[?&]device=([^&]+)/.exec(location.search);
  var URL = BRAIN + '/api/summary' + (dev ? '?device=' + dev[1] : '');
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var $ = function (id) { return document.getElementById(id); };
  var shown = 0, tickKey = '';

  function fmt(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }
  function day(iso) { var p = (iso || '').split('-'); return p.length === 3 ? MONTHS[+p[1] - 1] + ' ' + (+p[2]) : ''; }
  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }

  // Count up to the new value (a handful of frames on one small element).
  function countTo(el, to) {
    var from = shown, t0 = Date.now(), dur = 1200;
    shown = to;
    (function step() {
      var k = Math.min(1, (Date.now() - t0) / dur);
      k = 1 - Math.pow(1 - k, 3);
      el.textContent = fmt(Math.round(from + (to - from) * k));
      if (k < 1) setTimeout(step, 50);
    })();
  }

  function render(s) {
    $('msg').style.display = 'none';
    $('hero').style.display = 'block';
    $('label').textContent = s.label;
    countTo($('today'), s.today.queries);
    $('todayno').textContent = fmt(s.today.blocked);
    $('splitno').style.width = pct(s.today.blocked, s.today.queries) + '%';
    $('splitl').textContent = s.today.queries ? pct(s.today.blocked, s.today.queries) + '% told no today' : 'quiet so far today';
    $('all').innerHTML = !s.all.days ? 'Nothing logged yet. Questions show up here once this TV uses the DNS filter.' : 'Since ' + day(s.all.since) + ', across ' + s.all.days + ' days: <b>' + fmt(s.all.queries) +
      '</b> questions, <em>' + fmt(s.all.blocked) + '</em> told no (' + pct(s.all.blocked, s.all.queries) + '%).';

    var max = 1, i, html = '';
    for (i = 0; i < s.categories.length; i++) max = Math.max(max, s.categories[i].queries);
    for (i = 0; i < s.categories.length && i < 7; i++) {
      var c = s.categories[i], w = 100 * c.queries / max, wn = 100 * c.blocked / max;
      html += '<div class="cat"><div class="h"><span>' + esc(c.label) + '</span><span>' + fmt(c.queries) +
        (c.blocked ? ' · ' + fmt(c.blocked) + ' no' : '') + '</span></div><div class="bar">' +
        '<div class="ok" style="width:' + w + '%"></div><div class="no" style="width:' + wn + '%"></div></div></div>';
    }
    $('cats').innerHTML = html;

    // Ticker: rebuild only when the names change, so the scroll doesn't jump.
    var key = '', items = '';
    for (i = 0; i < s.named.length; i++) {
      key += s.named[i].name + ',';
      items += '<span><s>' + esc(s.named[i].name) + '</s><i>' + fmt(s.named[i].blocked) + '</i></span>';
    }
    if (key !== tickKey) {
      tickKey = key;
      var t = $('tickin');
      t.innerHTML = items + items;   // two copies: scrolling -50% loops seamlessly
      var secs = Math.max(40, s.named.length * 9);
      t.style.webkitAnimation = t.style.animation = 'run ' + secs + 's linear infinite';
    }
    var at = new Date(s.updated);
    $('upd').textContent = 'updated ' + (isNaN(at) ? '' : at.toTimeString().slice(0, 5));
  }

  function load() {
    var x = new XMLHttpRequest();
    x.open('GET', URL);
    x.timeout = 8000;
    x.onload = function () {
      if (x.status === 200) { try { render(JSON.parse(x.responseText)); return; } catch (e) {} }
      if (!shown) $('msg').textContent = x.status === 503 ? 'The Companion has no data yet.' : 'The Companion answered oddly (' + x.status + ').';
    };
    x.onerror = x.ontimeout = function () { if (!shown) $('msg').textContent = 'Can’t reach the Companion at ' + (BRAIN || '(not set)') + '.'; };
    x.send();
  }

  document.addEventListener('keydown', function (e) {
    var k = e.keyCode;
    if (k === 10009 || k === 27 || k === 8) { e.preventDefault(); location.href = '../index.html'; }
  });
  load();
  setInterval(load, 60000);
})();
