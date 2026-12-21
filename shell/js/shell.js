// Living Sky home shell. ES5 only (the TV runs Chromium 63): no let/const, arrows,
// template strings, modules or fetch. The sky itself is in sky.js.
// Browser preview overrides: ?t=17.5 (fake hour), ?wx=rain|storm|drizzle|overcast|partly|fog|clear,
// ?heavy=1, ?still=1 (rain without motion), ?remote=1 (OK really opens the app on the TV).
(function () {
  'use strict';
  var CFG = window.SHELL_CONFIG;
  // A failed download of the optional picker must not blank the published dock.
  var source = window.HomeSource || {
    hosting: function () { return false; },
    enabled: function () { return false; },
    preferred: function () { return false; },
    start: function (repo) { repo(); }
  };
  var onTV = !!(window.tizen && window.tizen.application);
  // Inside TizenBrew the page is proxied at 127.0.0.1:8081 and gets no tizen API.
  var inBrew = location.host === '127.0.0.1:8081';
  var BRAIN = CFG.base;
  // TizenBrew's proxy answers any non-module path with the TV's LAN address.
  var tvIp = '';
  if (inBrew) (function () {
    var x = new XMLHttpRequest();
    x.open('GET', 'http://127.0.0.1:8081/');
    x.onload = function () { var m = /\d+\.\d+\.\d+\.\d+/.exec(x.responseText || ''); if (m && m[0] !== '127.0.0.1') tvIp = m[0]; };
    x.send();
  })();
  function param(k) { var m = new RegExp('[?&]' + k + '=([^&]+)').exec(location.search); return m ? decodeURIComponent(m[1]) : null; }
  var REMOTE = param('remote') === '1';
  var EDIT_COLS = 4;
  var KEYS = { 37: 'left', 38: 'up', 39: 'right', 40: 'down', 13: 'ok', 10009: 'back', 27: 'back', 8: 'back' };

  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }
  function load(key) { try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; } }
  function save(key, val) { try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) {} }
  function clamp(n, lo, hi) { return n < lo ? lo : n > hi ? hi : n; }
  // TizenBrew autolaunch: open Home as soon as TizenBrew starts. Its service
  // takes settings over a local websocket (event 4 = module list, 10 = ModuleAction).
  // The setting must name the module exactly as it was added on the TV (with or
  // without @main), so look our module up in the list instead of guessing, and
  // re-assert it on every start: TizenBrew updates/resets can drop it
  // (2026-12-10: TV landed on the module list). Down on the dock toggles it;
  // pressing Up while TizenBrew is loading skips the autolaunch once.
  var AUTO_KEY = 'brew.autolaunch';
  function setAutolaunch(on, cb) {
    var ws, done = false;
    function fin(ok) { if (done) return; done = true; if (ok) save(AUTO_KEY, on ? 1 : 0); try { ws.close(); } catch (e) {} if (cb) cb(ok); }
    try {
      ws = new WebSocket('ws://127.0.0.1:8081');
      ws.onopen = function () { ws.send(JSON.stringify(on ? { type: 4 } : { type: 10, payload: { action: 'autolaunch', module: '' } })); if (!on) setTimeout(function () { fin(true); }, 400); };
      ws.onmessage = function (ev) {
        var m = null, i, name = '';
        try { m = JSON.parse(ev.data); } catch (e) {}
        if (!on || !m || m.type !== 4 || !m.payload || done) return;
        for (i = 0; i < m.payload.length; i++) if (/birchdesignlab\/samsungtv/i.test(m.payload[i].fullName)) name = m.payload[i].fullName;
        if (!name) return fin(false);
        ws.send(JSON.stringify({ type: 10, payload: { action: 'autolaunch', module: name } }));
        setTimeout(function () { fin(true); }, 400);
      };
      ws.onerror = function () { fin(false); };
      setTimeout(function () { fin(false); }, 5000);
    } catch (e) { fin(false); }
  }
  // Open another TizenBrew module (e.g. TizenTube) the way TizenBrew's own menu
  // does: ask its service for the module list (event 4), tell it which module
  // is starting (event 5, so it injects that module's script), then go to the
  // module's page. fail() runs if TizenBrew does not answer or lacks the module.
  function brewLaunch(fullName, fail) {
    var ws, done = false;
    function bail() { if (done) return; done = true; try { ws.close(); } catch (e) {} fail(); }
    try {
      ws = new WebSocket('ws://127.0.0.1:8081');
      ws.onopen = function () { ws.send(JSON.stringify({ type: 4 })); };
      ws.onmessage = function (ev) {
        var m = null, i, mod = null;
        try { m = JSON.parse(ev.data); } catch (e) {}
        if (!m || m.type !== 4 || !m.payload || done) return;
        for (i = 0; i < m.payload.length; i++) if (m.payload[i].fullName === fullName) mod = m.payload[i];
        if (!mod || !mod.appPath) return bail();
        done = true;
        ws.send(JSON.stringify({ type: 5, payload: mod }));
        setTimeout(function () { location.href = mod.appPath; }, 500);
      };
      ws.onerror = bail;
      setTimeout(bail, 5000);
    } catch (e) { bail(); }
  }
  function request(url, cb) {
    var x = new XMLHttpRequest(), done = false;
    function finish(v) { if (!done) { done = true; cb(v); } }
    x.open('GET', url);
    x.timeout = 12000;
    x.onload = function () { var d = null; if (x.status === 200) try { d = JSON.parse(x.responseText); } catch (e) {} finish(d); };
    x.onerror = x.ontimeout = function () { finish(null); };
    x.send();
  }
  function post(path, body, cb, timeout) {
    var x = new XMLHttpRequest();
    x.open('POST', BRAIN + path);
    x.timeout = timeout || 8000;
    x.onload = function () { var d = null; try { d = JSON.parse(x.responseText); } catch (e) {} cb(d); };
    x.onerror = x.ontimeout = function () { cb(null); };
    x.setRequestHeader('Content-Type', 'text/plain');
    x.send(JSON.stringify(body));
  }

  var stage = $('stage');
  var state = { zone: 'apps', app: 0, edit: 0 };
  var localChoice = false;
  var APPS_KEY = 'quiet.apps.v2';
  var visible = load(APPS_KEY) || CFG.defaultApps.slice();
  var weather = load('sky.weather'), lastFetch = 0, toastTimer = 0, slotEls = [], pickEls = [];
  // Reject the old placeholder forecast, even if the Companion is offline.
  if (!weather || !weather.fetched || Date.now() - weather.fetched > 3 * 3600000) weather = null;

  function appById(id) {
    for (var i = 0; i < CFG.apps.length; i++) { if (CFG.apps[i].id === id) return CFG.apps[i]; }
    return null;
  }
  function shownApps() {
    var out = [];
    visible.forEach(function (id) { var a = appById(id); if (a) out.push(a); });
    return out;
  }
  function icon(a, refl) {
    if (a.icon) return '<div class="ico" style="background-image:url(' + a.icon + ')">' +
      (refl ? '<div class="refl"><div style="background-image:url(' + a.icon + ')"></div></div>' : '') + '</div>';
    return '<div class="ico txt">' + esc(a.short || a.name) + '</div>';
  }

  // ---------------------------------------------------------------- build
  function buildDock() {
    $('dock').innerHTML = shownApps().map(function (a) {
      var rgb = a.rgb || '255,255,255';
      return '<div class="slot"><div class="halo" style="background:radial-gradient(closest-side,rgba(' + rgb + ',.75),rgba(' + rgb + ',0))"></div>' + icon(a, true) + '</div>';
    }).join('');
    slotEls = $('dock').children;
    state.app = clamp(state.app, 0, Math.max(0, slotEls.length - 1));
  }
  function buildEdit() {
    $('grid').innerHTML = CFG.apps.map(function (a) {
      return '<div class="pick">' + icon(a) + '<div class="n">' + esc(a.name) + '</div><div class="chk">&#10003;</div></div>';
    }).join('');
    pickEls = $('grid').children;
  }

  // ---------------------------------------------------------------- paint
  function paint() {
    var i, list = shownApps();
    stage.className = 'z-' + state.zone;
    for (i = 0; i < slotEls.length; i++) slotEls[i].className = 'slot' + (i === state.app ? ' on' : '');
    var s = slotEls[state.app];
    if (s) {
      $('label').innerHTML = '<span>' + esc(list[state.app].name) + '</span>';
      $('label').style.transform = 'translate3d(' + ($('dock').offsetLeft + s.offsetLeft + s.offsetWidth / 2 - 960) + 'px,0,0)';
    } else {
      $('label').innerHTML = '<span>Press OK to choose apps</span>';
      $('label').style.transform = '';
    }
    for (i = 0; i < pickEls.length; i++) {
      pickEls[i].className = 'pick' + (visible.indexOf(CFG.apps[i].id) >= 0 ? ' in' : '') + (state.zone === 'edit' && i === state.edit ? ' on' : '');
    }
    if (state.zone === 'edit' && source.enabled()) {
      var row = $('source'), focused = state.edit === -1;
      row.style.display = 'block';
      row.className = focused ? 'focus' : '';
      $('sourceHint').textContent = focused ? '◀  ▶   Choose    ·    OK   Load' :
        '▲  Home source' + (inBrew && source.preferred() ? '  ·  GitHub fallback' : '');
      row.children[1].className = localChoice ? '' : 'chosen';
      row.children[2].className = localChoice ? 'chosen' : '';
    }
  }

  // ---------------------------------------------------------------- launch
  function toast(msg) {
    if (source.hosting()) return source.send('notice', msg);
    var t = $('toast');
    t.innerHTML = '<span>' + esc(msg) + '</span>';
    t.className = 'show';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = ''; }, 2600);
  }
  function tvLaunch(ids, i, fail) {
    if (i >= ids.length) return fail();
    function next() { tvLaunch(ids, i + 1, fail); }
    try { tizen.application.launch(ids[i], function () {}, next); } catch (e) { next(); }
  }
  var mediaPending = false;
  function openPage(app) {
    try { sessionStorage.setItem('home.return', app.id); } catch (e) {}
    setTimeout(function () { CFG.navigate(app.page); }, 160);
  }
  function launch(app) {
    var s = slotEls[state.app];
    if (s) { s.className = 'slot on go'; setTimeout(paint, 140); }
    function viaBrain() {
      post('/api/launch', { id: app.id, tizenId: (app.tizenIds || [])[0] || '', payload: '' }, function (res) {
        if (!res || !res.ok) toast("Couldn't open " + app.name);
      });
    }
    // Keep the existing tile and its saved position. A Local frame can use
    // the Companion even when the published TizenBrew host predates Jellyfin.
    if (app.id === 'page:media' && (inBrew || CFG.toHost || onTV)) {
      if (mediaPending) return;
      mediaPending = true;
      return post('/api/media/launch', {}, function (res) {
        mediaPending = false;
        if (res && res.ok === true) return;
        if (!document.hidden && state.zone === 'apps' && shownApps()[state.app] === app) openPage(app);
      }, 5000);
    }
    if (app.page) return openPage(app);
    if (CFG.toHost) return CFG.toHost('open', app.id);
    if (inBrew && app.brew && !app.noBrew) {
      // Fall back to the stock app if TizenBrew cannot start the module.
      return brewLaunch(app.brew, function () { app.noBrew = true; launch(app); app.noBrew = false; });
    }
    if (inBrew) {
      // The TV's own LAN API opens apps by store id (it allows this origin).
      // Tries the store id, then each tizenId (TV Plus has no store id).
      // Via the TV's LAN address first (loopback was refused on the RU7100,
      // 2026-12-05), then loopback. The toast carries what each try returned.
      // Last resort: the module's own service on the TV (service/brain.js),
      // which has the Tizen API.
      var ids = [app.id].concat(app.tizenIds || []), tries = [], log = [], h, j;
      var hosts = tvIp ? [tvIp, '127.0.0.1'] : ['127.0.0.1'];
      for (h = 0; h < hosts.length; h++) for (j = 0; j < ids.length; j++) {
        tries.push([hosts[h] === '127.0.0.1' ? 'lo' : 'lan', 'POST', 'http://' + hosts[h] + ':8001/api/v2/applications/' + encodeURIComponent(ids[j])]);
      }
      for (j = 0; j < (app.tizenIds || []).length; j++) tries.push(['svc', 'GET', 'http://127.0.0.1:8788/launch?id=' + encodeURIComponent(app.tizenIds[j])]);
      (function tryNext(i) {
        if (i >= tries.length) {
          // Built-ins like TV Plus are unknown to the REST API: the helper on the
          // LAN can open them through the remote-control channel.
          return post('/api/launch', { id: app.id, tizenId: (app.tizenIds || [])[0] || '', payload: '' }, function (res) {
            if (!res || !res.ok) toast("Couldn't open " + app.name + ' [' + log.join(' ') + (res ? ' brain:no' : ' brain:off') + ']');
          });
        }
        var x = new XMLHttpRequest(), done = false;
        function fail(why) { if (done) return; done = true; log.push(tries[i][0] + ':' + why); tryNext(i + 1); }
        x.open(tries[i][1], tries[i][2]);
        x.timeout = 5000;
        x.onload = function () { if (x.status >= 400) fail(x.status); };
        x.onerror = function () { fail('err'); };
        x.ontimeout = function () { fail('timeout'); };
        try { x.send(); } catch (e) { fail('throw'); }
      })(0);
      return;
    }
    if (!onTV && !REMOTE) return toast('Would open ' + app.name + ' (preview)');
    if (onTV) tvLaunch(app.tizenIds || [], 0, viaBrain); else viaBrain();
  }

  // ---------------------------------------------------------------- input
  function openEdit() { state.zone = 'edit'; state.edit = 0; localChoice = source.preferred(); }
  function closeEdit() { buildDock(); state.zone = 'apps'; }
  function toggleAuto() {
    if (CFG.toHost) return CFG.toHost('autolaunch');
    var turnOn = !load(AUTO_KEY);
    setAutolaunch(turnOn, function (ok) {
      toast(!ok ? "Couldn't change autolaunch" : turnOn ? 'Home opens when TizenBrew starts' : 'Autolaunch off');
    });
  }
  function move(key) {
    if (state.zone === 'quiet') { state.zone = 'apps'; return; }
    if (state.zone === 'apps') {
      var n = slotEls.length;
      if (key === 'left') state.app = clamp(state.app - 1, 0, n - 1);
      else if (key === 'right') state.app = clamp(state.app + 1, 0, n - 1);
      else if (key === 'up' || (key === 'ok' && !n)) openEdit();
      else if (key === 'back') state.zone = 'quiet';
      else if (key === 'down' && (inBrew || CFG.toHost)) toggleAuto();
      else if (key === 'ok') launch(shownApps()[state.app]);
      return;
    }
    var last = CFG.apps.length - 1;
    if (state.edit === -1) {
      if (key === 'left' || key === 'right') localChoice = key === 'right';
      else if (key === 'ok') source.choose(localChoice);
      else if (key === 'back' || key === 'down') { state.edit = 0; localChoice = source.preferred(); }
      return;
    }
    if (key === 'left') state.edit = clamp(state.edit - 1, 0, last);
    else if (key === 'right') state.edit = clamp(state.edit + 1, 0, last);
    else if (key === 'up') state.edit = state.edit < EDIT_COLS && source.enabled() ? -1 : clamp(state.edit - EDIT_COLS, 0, last);
    else if (key === 'down') state.edit = clamp(state.edit + EDIT_COLS, 0, last);
    else if (key === 'back') closeEdit();
    else if (key === 'ok') {
      var id = CFG.apps[state.edit].id, at = visible.indexOf(id);
      if (at >= 0) visible.splice(at, 1); else visible.push(id);
      save(APPS_KEY, visible);
    }
  }
  document.addEventListener('keydown', function (e) {
    if (source.hosting()) { e.preventDefault(); source.send('key', e.keyCode); return; }
    var key = KEYS[e.keyCode];
    if (!key) return;
    e.preventDefault();
    move(key);
    paint();
  });

  // Mouse/touch, for the browser preview and a phone.
  function indexIn(list, node) {
    for (var i = 0; i < list.length; i++) { if (list[i] === node || list[i].contains(node)) return i; }
    return -1;
  }
  document.addEventListener('mouseover', function (e) {
    var i = state.zone === 'apps' ? indexIn(slotEls, e.target) : -1;
    if (i >= 0 && i !== state.app) { state.app = i; paint(); }
  });
  document.addEventListener('click', function (e) {
    var i;
    if (state.zone === 'quiet' || $('quiet').contains(e.target)) { move('back'); return paint(); }
    if (state.zone === 'edit') {
      if (source.enabled() && $('source').contains(e.target)) {
        var option = indexIn($('source').children, e.target);
        if (option > 0) source.choose(option === 2);
        return;
      }
      i = indexIn(pickEls, e.target);
      if (i >= 0) { state.edit = i; move('ok'); } else { closeEdit(); }
      return paint();
    }
    if ($('hint').contains(e.target)) { openEdit(); return paint(); }
    i = indexIn(slotEls, e.target);
    if (i >= 0) { state.app = i; move('ok'); paint(); }
  });

  // ---------------------------------------------------------------- clock, sky, data
  function hourNow() {
    var fake = param('t'), d = new Date();
    return fake ? +fake : d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600;
  }
  function tick() {
    var d = new Date(), H = hourNow(), h = Math.floor(H), m = Math.floor((H - h) * 60 + .00001);
    var days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    var time = ((h + 11) % 12 + 1) + ':' + (m < 10 ? '0' : '') + m + '<span>' + (h < 12 ? 'AM' : 'PM') + '</span>';
    if ($('time').innerHTML === time) return;
    $('time').innerHTML = time;
    $('date').textContent = days[d.getDay()] + ' · ' + months[d.getMonth()] + ' ' + d.getDate();
  }
  function effectiveWeather() {
    var w = weather ? JSON.parse(JSON.stringify(weather)) : null, fake = param('wx');
    if (fake) {
      w = w || {};
      w.kind = fake; w.heavy = param('heavy') === '1'; w.cloud = fake === 'partly' ? 50 : fake === 'clear' ? 0 : 100;
      w.label = { clear: 'Clear', partly: 'Partly cloudy', overcast: 'Overcast', fog: 'Fog', drizzle: 'Drizzle', rain: w.heavy ? 'Heavy rain' : 'Rain', storm: 'Thunderstorm' }[fake] || fake;
    }
    return w;
  }
  function sky() {
    var w = effectiveWeather();
    Sky.render(hourNow(), w, { still: param('still') === '1' });
    var el = $('wx');
    if (w && w.temp != null) {
      var symbol = w.kind !== 'clear' ? '<path d="M12 35h25a9 9 0 0 0 0-18 13 13 0 0 0-25 3 8 8 0 0 0 0 15Z"/>' :
        hourNow() < w.sunrise || hourNow() >= w.sunset ? '<path d="M36 35A18 18 0 0 1 17 6 19 19 0 1 0 36 35Z"/>' :
        '<circle cx="24" cy="24" r="11"/><path d="M24 3v5M24 40v5M3 24h5M40 24h5M9 9l4 4M35 35l4 4M9 39l4-4M35 13l4-4"/>';
      if (/rain|storm|drizzle/.test(w.kind)) symbol += '<path d="M16 40l-2 4m11-4-2 4m11-4-2 4"/>';
      el.innerHTML = '<div class="t"><svg width="49" height="49" viewBox="0 0 48 48" fill="none" stroke="white" stroke-width="2.6" stroke-linecap="round">' + symbol + '</svg>' +
        w.temp + '&deg;</div><div class="s">' + esc(w.label || '') +
        (w.high != null ? '<span>H ' + w.high + '&deg; &nbsp;L ' + w.low + '&deg;</span>' : '') + '</div>';
      el.className = 'show';
    } else {
      el.className = '';
    }
  }
  // WMO weather code -> [label, sky kind]. Kinds drive sky.js effects.
  var WMO = {
    0: ['Clear', 'clear'], 1: ['Mostly clear', 'clear'], 2: ['Partly cloudy', 'partly'], 3: ['Overcast', 'overcast'],
    45: ['Fog', 'fog'], 48: ['Fog', 'fog'], 51: ['Light drizzle', 'drizzle'], 53: ['Drizzle', 'drizzle'], 55: ['Heavy drizzle', 'drizzle'],
    56: ['Freezing drizzle', 'drizzle'], 57: ['Freezing drizzle', 'drizzle'], 61: ['Light rain', 'rain'], 63: ['Rain', 'rain'],
    65: ['Heavy rain', 'rain'], 66: ['Freezing rain', 'rain'], 67: ['Freezing rain', 'rain'], 71: ['Light snow', 'snow'],
    73: ['Snow', 'snow'], 75: ['Heavy snow', 'snow'], 77: ['Snow grains', 'snow'], 80: ['Showers', 'rain'], 81: ['Showers', 'rain'],
    82: ['Heavy showers', 'rain'], 85: ['Snow showers', 'snow'], 86: ['Snow showers', 'snow'],
    95: ['Thunderstorm', 'storm'], 96: ['Thunderstorm', 'storm'], 99: ['Thunderstorm', 'storm']
  };
  var HEAVY = { 55: 1, 65: 1, 67: 1, 75: 1, 82: 1, 99: 1 };
  function hours(iso) { var t = iso.split('T')[1].split(':'); return +t[0] + t[1] / 60; }
  function refresh() {
    lastFetch = Date.now();
    request(BRAIN + '/api/weather/forecast', function (r) {
      if (!r || !r.current || !r.daily || r.current.temperature_2m == null) {
        if (weather && Date.now() - weather.fetched > 3 * 3600000) { weather = null; sky(); }
        return;
      }
      var c = r.current, d = r.daily, code = c.weather_code, m = WMO[code] || ['', 'clear'];
      weather = {
        fetched: Date.now(),
        temp: Math.round(c.temperature_2m), code: code, label: m[0], kind: m[1], heavy: !!HEAVY[code], cloud: c.cloud_cover,
        high: Math.round(d.temperature_2m_max[0]), low: Math.round(d.temperature_2m_min[0]),
        sunrise: hours(d.sunrise[0]), sunset: hours(d.sunset[0])
      };
      save('sky.weather', weather);
      sky();
    });
  }
  function counts() {
    request(CFG.summary(CFG.device), function (s) {
      var el = $('blk');
      if (s && s.today && s.today.blocked != null) {
        el.innerHTML = '<svg width="35" height="40" viewBox="0 0 32 36" fill="none" stroke="#8bfbdc" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round">' +
          '<path d="M16 2L29 7V16Q29 27 16 34Q3 27 3 16V7Z M10 17L14 21L22 13"/></svg>' +
          '<span><b>' + String(s.today.blocked).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '</b> blocked today</span>';
        el.className = 'show';
      } else {
        el.className = '';
      }
    });
  }

  function fit() {
    var s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    stage.style.transform = 'scale(' + s + ')';
    stage.style.left = ((window.innerWidth - 1920 * s) / 2) + 'px';
    stage.style.top = ((window.innerHeight - 1080 * s) / 2) + 'px';
  }
  window.addEventListener('resize', function () { if (!source.hosting()) { fit(); paint(); } });
  document.addEventListener('visibilitychange', function () {
    if (document.hidden || source.hosting()) return;
    tick(); sky(); counts();                 // JS was paused while another app was up
    if (Date.now() - lastFetch > 5 * 60 * 1000) refresh();
  });

  function startHome() {
    stage.style.visibility = '';
    try {
      state.app = Math.max(0, visible.indexOf(sessionStorage.getItem('home.return')));
      sessionStorage.removeItem('home.return');
    } catch (e) {}
    fit(); Sky.init(); tick(); sky(); buildDock(); buildEdit(); paint(); refresh(); counts();
    CFG.notice = toast;
    CFG.localReady = function () {
      if (!window.HomeSource) return;  // Let the host recover if Local lost its picker.
      var attempts = 0;
      function check() {
        if ($('sky').getAttribute('data-scene') && getComputedStyle(stage).position === 'absolute') {
          CFG.toHost('ready');
        } else if (++attempts < 50) setTimeout(check, 100);
      }
      check();
    };
    setInterval(tick, 5000);
    setInterval(sky, 60 * 1000);
    setInterval(counts, 60 * 1000);
    setInterval(refresh, 10 * 60 * 1000);
  }
  function hostCommand(action, value) {
    if (action === 'error') return toast(value);
    if (action === 'autolaunch') return toggleAuto();
    var app = appById(value);
    if (action === 'open' && app && !app.page) launch(app);
  }
  stage.style.visibility = 'hidden';
  source.start(startHome, hostCommand);
  if (inBrew && load(AUTO_KEY) !== 0) {
    var firstRun = load(AUTO_KEY) === null;
    setAutolaunch(true, function (ok) { if (ok && firstRun) toast('Home now opens when TizenBrew starts (Down turns this off)'); });
  }
})();
