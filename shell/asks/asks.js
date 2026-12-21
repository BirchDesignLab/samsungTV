// "What this TV asks": ES5 only (the TV runs Chromium 63).
(function () {
  var cfg = window.SHELL_CONFIG || {};
  var BRAIN = cfg.base, slug = cfg.device, devices = [], pending, counter;
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var $ = function (id) { return document.getElementById(id); };
  var shown = 0, tickKey = '';

  function fmt(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }
  function day(iso) { var p = (iso || '').split('-'); return p.length === 3 ? MONTHS[+p[1] - 1] + ' ' + (+p[2]) : ''; }
  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }

  // Count up to the new value (a handful of frames on one small element).
  function countTo(el, to) {
    clearTimeout(counter);
    var from = shown, t0 = Date.now(), dur = 1200;
    shown = to;
    (function step() {
      var k = Math.min(1, (Date.now() - t0) / dur);
      k = 1 - Math.pow(1 - k, 3);
      el.textContent = fmt(Math.round(from + (to - from) * k));
      if (k < 1) counter = setTimeout(step, 50);
    })();
  }

  function render(s) {
    slug = s.device;
    $('switch').textContent = devices.length > 1 ? '◀  Switch TV  ▶' : '';
    $('msg').style.display = 'none';
    $('results').style.display = 'block';
    $('label').textContent = s.label;
    countTo($('today'), s.today.queries);
    $('todayno').textContent = fmt(s.today.blocked);
    $('splitno').style.width = pct(s.today.blocked, s.today.queries) + '%';
    $('splitl').textContent = s.today.queries ? pct(s.today.blocked, s.today.queries) + '% blocked today' : 'quiet so far today';
    var tracked = 0;
    s.categories.forEach(function (c) { if (c.id === 'ads' || c.id === 'telemetry') tracked += c.queries; });
    $('all').innerHTML = !s.all.days ? 'Nothing logged yet. Requests show up here once this TV uses the DNS filter.' :
      'Since ' + day(s.all.since) + ', <b>' + fmt(s.all.queries) + '</b> requests and <em>' + fmt(s.all.blocked) +
      '</em> blocked.<br>Ads and telemetry accounted for <b>' + fmt(tracked) + '</b> (' + pct(tracked, s.all.queries) + '%) of those requests.';

    var max = 1, i, html = '';
    for (i = 0; i < s.categories.length; i++) max = Math.max(max, s.categories[i].queries);
    for (i = 0; i < s.categories.length && i < 7; i++) {
      var c = s.categories[i], w = 100 * c.queries / max, wn = 100 * c.blocked / max;
      html += '<div class="cat"><div class="h"><span>' + esc(c.label) + '</span><span>' + fmt(c.queries) +
        (c.blocked ? ' · ' + fmt(c.blocked) + ' blocked' : '') + '</span></div><div class="bar">' +
        '<div class="ok" style="width:' + w + '%"></div><div class="no" style="width:' + wn + '%"></div></div></div>';
    }
    $('cats').innerHTML = html;

    // Ticker: rebuild only when the names change, so the scroll doesn't jump.
    var key = '', items = '';
    for (i = 0; i < s.named.length; i++) {
      var host = s.named[i];
      key += host.name + '/' + host.queries + '/' + host.blocked + ',';
      items += '<span>' + esc(host.name) + '<i>' + fmt(host.queries) + ' requests' + (host.blocked ? ' · ' + fmt(host.blocked) + ' blocked' : '') + '</i></span>';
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
    if (pending) pending.abort();
    var x = new XMLHttpRequest();
    pending = x;
    x.open('GET', cfg.summary(slug));
    x.timeout = 8000;
    x.onload = function () {
      if (x.status === 200) { try { render(JSON.parse(x.responseText)); return; } catch (e) {} }
      failure(x.status === 503 ? 'The Companion has no data yet.' : 'Summary unavailable.');
    };
    x.onerror = x.ontimeout = function () { failure('Can’t reach the Companion.'); };
    x.send();
  }

  function failure(message) {
    if ($('results').style.display === 'none') $('msg').textContent = message;
    else $('upd').textContent = 'Offline · last known counts';
  }
  function switchTV(step) {
    if (devices.length < 2) return;
    slug = devices[(devices.indexOf(slug) + step + devices.length) % devices.length];
    $('results').style.display = 'none';
    $('msg').style.display = 'block';
    $('msg').textContent = 'Loading…';
    $('label').textContent = slug;
    $('upd').textContent = '';
    shown = 0;
    load();
  }
  document.addEventListener('keydown', function (e) {
    var k = e.keyCode;
    if (k === 37 || k === 39) { e.preventDefault(); switchTV(k === 37 ? -1 : 1); }
    if (k === 10009 || k === 27 || k === 8) { e.preventDefault(); cfg.navigate('../index.html'); }
  });
  $('switch').onclick = function () { switchTV(1); };
  var list = new XMLHttpRequest();
  list.open('GET', BRAIN + '/api/devices');
  list.onload = function () {
    if (list.status !== 200) return;
    try { devices = Object.keys(JSON.parse(list.responseText)); } catch (e) {}
    if (devices.length > 1) $('switch').textContent = '◀  Switch TV  ▶';
  };
  list.send();
  load();
  setInterval(load, 60000);
  cfg.appReady = true;
})();
