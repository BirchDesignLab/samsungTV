// Gulf weather pages. ES5 only (the TV runs Chromium 63): no let/const, arrows,
// template strings or fetch.
// Remote: Left/Right = page, Up/Down = alternate view on Radar and Tropics,
// Back = Home. Preview: ?p=0..3 opens a page.
// Data: Open-Meteo forecast + marine (no key), api.weather.gov alerts,
// NWS radar loop images, NHC outlook images. Only the coordinates are sent.
(function () {
  'use strict';
  var LOC = (window.SHELL_CONFIG && window.SHELL_CONFIG.location) || { name: 'Corpus Christi, TX', lat: 27.8006, lon: -97.3964 };
  var RADARS = [
    { name: 'Local radar', url: 'https://radar.weather.gov/ridge/standard/KHDC_loop.gif' },
    { name: 'Regional radar', url: 'https://radar.weather.gov/ridge/standard/SOUTHMISSVLY_loop.gif' }
  ];
  var TROPICS = [
    { name: 'Atlantic outlook · 7 days', url: 'https://www.nhc.noaa.gov/xgtwo/two_atl_7d0.png' },
    { name: 'Atlantic outlook · 2 days', url: 'https://www.nhc.noaa.gov/xgtwo/two_atl_2d0.png' }
  ];
  var REFRESH_MS = 10 * 60 * 1000, IMG_MS = 5 * 60 * 1000;
  var page = +((/[?&]p=(\d)/.exec(location.search) || [0, 0])[1]) || 0, radarI = 0, tropI = 0;
  var F = null, M = null, imgAt = [0, 0];

  function $(id) { return document.getElementById(id); }
  function get(url, cb) {
    var x = new XMLHttpRequest(), done = false;
    function fin(v) { if (!done) { done = true; cb(v); } }
    x.open('GET', url);
    x.timeout = 15000;
    x.onload = function () { var d = null; try { d = JSON.parse(x.responseText); } catch (e) {} fin(d); };
    x.onerror = x.ontimeout = function () { fin(null); };
    x.send();
  }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function kind(c) { return c >= 95 ? 'storm' : c >= 51 ? 'rain' : c >= 45 ? 'fog' : c >= 3 ? 'cloud' : c >= 1 ? 'partly' : 'sun'; }
  var WORD = { sun: 'Clear', partly: 'Partly cloudy', cloud: 'Cloudy', fog: 'Fog', rain: 'Rain', storm: 'Thunderstorms' };
  function icon(k) {
    var cl = '<path d="M14 40h26a9 9 0 0 0 0-18 13 13 0 0 0-25 3 8 8 0 0 0-1 15z" fill="#c9d6e8"/>';
    var g = k === 'sun' ? '<circle cx="27" cy="27" r="11" fill="#ffd27a"/>' :
      k === 'partly' ? '<circle cx="36" cy="18" r="9" fill="#ffd27a"/>' + cl :
      k === 'fog' ? '<path d="M8 20h38M8 29h38M8 38h38" stroke="#c9d6e8" stroke-width="4" stroke-linecap="round"/>' :
      k === 'rain' ? cl + '<path d="M19 45l-3 7M28 45l-3 7M37 45l-3 7" stroke="#6fb7ff" stroke-width="3" stroke-linecap="round"/>' :
      k === 'storm' ? cl + '<path d="M29 40l-7 9h6l-3 8 9-11h-6z" fill="#ffd27a"/>' : cl;
    return '<svg class="ic" viewBox="0 0 54 54">' + g + '</svg>';
  }
  function compass(d) { return ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][Math.round(d / 45) % 8]; }
  function hhmm(iso) { var h = +iso.substr(11, 2), m = iso.substr(14, 2); return ((h + 11) % 12 + 1) + ':' + m + (h < 12 ? ' am' : ' pm'); }
  function nowIndex(times, cur) {
    var k = cur.substr(0, 13), i;
    for (i = 0; i < times.length; i++) if (times[i].substr(0, 13) === k) return i;
    return 0;
  }

  // ------------------------------------------------------------------ parts
  function days(d, n) {
    var s = '<div class="row">', i, nm = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    for (i = 0; i < n && i < d.time.length; i++) {
      var p = d.precipitation_probability_max[i];
      s += '<div class="day"><b>' + (i ? nm[new Date(d.time[i] + 'T12:00').getDay()] : 'Today') + '</b>' + icon(kind(d.weather_code[i])) +
        '<i>' + Math.round(d.temperature_2m_max[i]) + '°</i><s>' + Math.round(d.temperature_2m_min[i]) + '°</s><em>' + (p >= 20 ? p + '%' : '') + '</em></div>';
    }
    return s + '</div>';
  }
  function hours(f, w, h) {   // next 12 h: temperature line, rain-chance bars
    var t = f.hourly.time, a = nowIndex(t, f.current.time), i, s = '', pts = [];
    var T = f.hourly.temperature_2m.slice(a, a + 13), P = f.hourly.precipitation_probability.slice(a, a + 13);
    var lo = Math.min.apply(0, T), hi = Math.max.apply(0, T);
    for (i = 0; i < T.length; i++) {
      var x = 40 + i * (w - 80) / 12, y = 50 + (1 - (T[i] - lo) / ((hi - lo) || 1)) * (h - 150);
      pts.push(x.toFixed(0) + ',' + y.toFixed(0));
      s += '<rect x="' + (x - 14) + '" y="' + (h - 40 - P[i] * 0.6) + '" width="28" height="' + (P[i] * 0.6) + '" fill="rgba(111,183,255,.35)"/>';
      if (i % 2 === 0) s += '<text x="' + x + '" y="' + (y - 22) + '" text-anchor="middle" font-size="24" fill="#eef3fa">' + Math.round(T[i]) + '°</text>' +
        '<text x="' + x + '" y="' + (h - 8) + '" text-anchor="middle" font-size="20" fill="#7f97b5">' + hhmm(t[a + i]).replace(':00', '') + '</text>';
    }
    return '<svg width="' + w + '" height="' + h + '">' + s + '<polyline points="' + pts.join(' ') + '" fill="none" stroke="#ffd27a" stroke-width="3"/></svg>';
  }
  function tide(m, w, h) {   // modelled sea level, next 24 h, highs and lows labelled
    var t = m.hourly.time, a = nowIndex(t, m.current.time), i, pts = [], lab = '';
    var seg = m.hourly.sea_level_height_msl.slice(a, a + 25), lo = Math.min.apply(0, seg), hi = Math.max.apply(0, seg);
    function X(i) { return 40 + i * (w - 80) / 24; }
    function Y(v) { return h - 70 - (v - lo) / ((hi - lo) || 1) * (h - 130); }
    for (i = 0; i < seg.length; i++) pts.push(X(i).toFixed(0) + ',' + Y(seg[i]).toFixed(0));
    for (i = 1; i < seg.length - 1; i++) {
      var up = seg[i] > seg[i - 1] && seg[i] >= seg[i + 1], dn = seg[i] < seg[i - 1] && seg[i] <= seg[i + 1];
      if (up || dn) lab += '<circle cx="' + X(i) + '" cy="' + Y(seg[i]) + '" r="7" fill="#ffd27a"/><text x="' + X(i) + '" y="' + (Y(seg[i]) + (up ? -20 : 40)) +
        '" text-anchor="middle" font-size="26" fill="#eef3fa">' + (up ? 'High ' : 'Low ') + hhmm(t[a + i]) + ' · ' + seg[i].toFixed(1) + ' ft</text>';
    }
    return '<svg width="' + w + '" height="' + h + '"><polygon points="40,' + (h - 30) + ' ' + pts.join(' ') + ' ' + (w - 40) + ',' + (h - 30) + '" fill="rgba(111,183,255,.18)"/>' +
      '<polyline points="' + pts.join(' ') + '" fill="none" stroke="#6fb7ff" stroke-width="3"/>' + lab + '</svg>';
  }

  // ------------------------------------------------------------------ pages
  function drawNow() {
    if (!F) return;
    var c = F.current, k = kind(c.weather_code);
    $('now').innerHTML =
      '<div style="position:absolute;left:120px;top:170px"><div class="cap">' + esc(LOC.name) + '</div>' +
      '<div class="big" style="font-size:240px">' + Math.round(c.temperature_2m) + '°</div>' +
      '<div style="font-size:52px;margin-top:10px">' + WORD[k] + '</div>' +
      '<div class="dim" style="font-size:36px;margin-top:6px">Feels ' + Math.round(c.apparent_temperature) + '° · Wind ' + compass(c.wind_direction_10m) + ' ' + Math.round(c.wind_speed_10m) + ' mph</div></div>' +
      '<div style="position:absolute;left:820px;top:190px">' + hours(F, 1000, 380) + '</div>' +
      '<div class="p" style="left:120px;top:650px;width:1680px;height:270px"><div style="margin-top:26px">' + days(F.daily, 7) + '</div></div>';
  }
  function drawMarine() {
    if (!F || !M) return;
    var c = F.current, d = F.daily, mc = M.current;
    function val(v, digits, unit) { return v === null || v === undefined ? '–' : v.toFixed(digits) + unit; }
    $('marine').innerHTML =
      '<div class="p" style="left:120px;top:130px;width:700px;height:400px"><div style="margin-top:30px">' +
      '<div class="kv"><span>Water</span><span>' + val(mc.sea_surface_temperature, 0, '°F') + '</span></div>' +
      '<div class="kv"><span>Waves</span><span>' + val(mc.wave_height, 1, ' ft') + '</span></div>' +
      '<div class="kv"><span>Wind</span><span>' + compass(c.wind_direction_10m) + ' ' + Math.round(c.wind_speed_10m) + ' mph</span></div>' +
      '<div class="kv"><span>Gusts</span><span>' + Math.round(c.wind_gusts_10m) + ' mph</span></div>' +
      '<div class="kv"><span>Sun</span><span>' + hhmm(d.sunrise[0]) + ' – ' + hhmm(d.sunset[0]) + '</span></div></div></div>' +
      '<div class="p" style="left:860px;top:130px;width:940px;height:400px"><div class="cap" style="margin:30px 40px 0">Next days</div><div style="margin-top:30px">' + days(d, 5) + '</div></div>' +
      '<div class="p" style="left:120px;top:570px;width:1680px;height:440px"><div class="cap" style="margin:30px 40px 0">Tide · next 24 hours (modelled)</div>' + tide(M, 1680, 350) + '</div>';
  }
  function setImg(el, url, slot) {   // reload at most every IMG_MS; the loop GIFs are large
    var now = Date.now();
    if (el.getAttribute('data-u') === url && now - imgAt[slot] < IMG_MS) return;
    imgAt[slot] = now;
    el.setAttribute('data-u', url);
    el.style.backgroundImage = 'url(' + url + '?t=' + Math.floor(now / IMG_MS) + ')';
  }
  function show() {
    var i, tabs = $('tabs').children;
    for (i = 0; i < 4; i++) {
      tabs[i].className = i === page ? 'on' : '';
      $('p' + i).className = 'page' + (i === page ? ' on' : '');
    }
    // Images load only when their page is shown, and are dropped when it is left (GPU memory).
    if (page === 1) { setImg($('radar'), RADARS[radarI].url, 0); $('radarhint').innerHTML = RADARS[radarI].name + ' &nbsp;·&nbsp; ▲▼ switch'; }
    else { $('radar').style.backgroundImage = ''; $('radar').setAttribute('data-u', ''); }
    if (page === 2) { setImg($('tropics'), TROPICS[tropI].url, 1); $('tropicshint').innerHTML = TROPICS[tropI].name + ' &nbsp;·&nbsp; ▲▼ switch'; }
    else { $('tropics').style.backgroundImage = ''; $('tropics').setAttribute('data-u', ''); }
    $('msg').style.display = (F || page === 1 || page === 2) ? 'none' : 'block';
  }
  function tick() {
    var d = new Date(), h = d.getHours(), m = d.getMinutes();
    $('clock').innerHTML = ((h + 11) % 12 + 1) + ':' + (m < 10 ? '0' : '') + m;
  }

  // ------------------------------------------------------------------ data
  function refresh() {
    get('https://api.open-meteo.com/v1/forecast?latitude=' + LOC.lat + '&longitude=' + LOC.lon +
      '&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m' +
      '&hourly=temperature_2m,precipitation_probability&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset' +
      '&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=auto&forecast_days=7', function (f) {
      if (f && f.current) { F = f; drawNow(); drawMarine(); } else if (!F) $('msg').innerHTML = 'No weather data (no internet?)';
      show();
    });
    // The marine grid needs a point on open water: nudge south of the coast.
    get('https://marine-api.open-meteo.com/v1/marine?latitude=' + (LOC.lat - 0.1).toFixed(3) + '&longitude=' + LOC.lon +
      '&current=wave_height,sea_surface_temperature&hourly=sea_level_height_msl&length_unit=imperial&temperature_unit=fahrenheit&timezone=auto&forecast_days=3', function (m) {
      if (m && m.current && m.hourly) { M = m; drawMarine(); }
    });
    get('https://api.weather.gov/alerts/active?point=' + LOC.lat.toFixed(4) + ',' + LOC.lon.toFixed(4), function (a) {
      var f = a && a.features, el = $('alert');
      if (f && f.length) { el.innerHTML = '⚠ &nbsp;' + esc(f[0].properties.headline || f[0].properties.event) + (f.length > 1 ? ' &nbsp;(+' + (f.length - 1) + ' more)' : ''); el.style.display = 'block'; }
      else el.style.display = 'none';
    });
  }

  // ------------------------------------------------------------------ input
  document.addEventListener('keydown', function (e) {
    var k = e.keyCode;
    if (k === 37) page = (page + 3) % 4;
    else if (k === 39) page = (page + 1) % 4;
    else if (k === 38 || k === 40) { if (page === 1) radarI = 1 - radarI; else if (page === 2) tropI = 1 - tropI; }
    else if (k === 10009 || k === 27 || k === 8) { location.href = '../index.html'; return; }
    else return;
    e.preventDefault();
    show();
  });

  tick(); setInterval(tick, 10000);
  show(); refresh(); setInterval(refresh, REFRESH_MS);
  setInterval(function () { if (page === 1 || page === 2) show(); }, 60000);
})();
