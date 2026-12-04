// Shared helpers for the mockups: real feed + block count from the brain, stage scaling, clock.
function getJSON(url, cb) {
  var x = new XMLHttpRequest();
  x.open('GET', url);
  x.onload = function () { var d = null; try { d = JSON.parse(x.responseText); } catch (e) {} cb(d); };
  x.onerror = function () { cb(null); };
  x.send();
}
function loadAll(cb) {
  getJSON('/api/feed', function (feed) { getJSON('/api/stats', function (stats) { cb(feed, stats || {}); }); });
}
function fit() {
  var s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
  var st = document.getElementById('stage');
  st.style.transform = 'scale(' + s + ')';
  st.style.left = ((window.innerWidth - 1920 * s) / 2) + 'px';
  st.style.top = ((window.innerHeight - 1080 * s) / 2) + 'px';
}
window.addEventListener('resize', fit);
function now() {
  var d = new Date(), h = d.getHours(), m = d.getMinutes();
  var days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  return { time: ((h + 11) % 12 + 1) + ':' + (m < 10 ? '0' : '') + m, ampm: h < 12 ? 'AM' : 'PM',
           day: days[d.getDay()], date: months[d.getMonth()] + ' ' + d.getDate(),
           greeting: h < 5 ? 'Still up' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening' };
}
function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }
function svc(name) { return 'svc-' + name.toLowerCase().replace(/[^a-z0-9]+/g, '-'); }
function num(n) { return n == null ? '—' : String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
// One artwork tile. Items the TV would not serve art for get a typographic tile instead.
function tile(item, appName, cls, fontPx) {
  if (item.img) return '<div class="tile ' + (cls || '') + '" style="background-image:url(/' + item.img + ')"></div>';
  return '<div class="tile noart ' + svc(appName) + ' ' + (cls || '') + '"><div class="fallback" style="font-size:' + (fontPx || 26) + 'px">' + esc(item.title) + '</div></div>';
}
// All picks as one list, services interleaved.
function mixed(feed) {
  var out = [], i = 0, more = true;
  while (more) {
    more = false;
    feed.rows.forEach(function (r) { if (r.items[i]) { out.push({ item: r.items[i], app: r.app }); more = true; } });
    i++;
  }
  return out;
}
