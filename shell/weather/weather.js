// Tizen 5 / ES5. Location and all weather providers stay behind Companion.
(function () {
  'use strict';
  var cfg = window.SHELL_CONFIG, api = cfg.base + '/api/weather/';
  var charts = window.WeatherCharts, valid = charts.valid, time = charts.time;
  var page = +((/[?&]p=([0-3])\b/.exec(location.search) || [0, 0])[1]);
  var chosenDay = 0, selectedHour = 0, views = [0, 0], expanded = false;
  var F, M, tide, alerts, mapKey, mapTimer, mapFailed, mapLoaded, lastScene;
  var forecastStatus = 'Loading local forecast…', marineStatus = 'Loading sea conditions…';
  var staleForecast = false, staleMarine = false, alerted = false;
  var maps = [
    { source: 'National Weather Service', title: 'Radar loop', labels: ['Local', 'Regional'], routes: ['radar', 'regional'] },
    { source: 'National Hurricane Center', title: 'Atlantic outlook', labels: ['7 days', '2 days'], routes: ['atlantic-7', 'atlantic-2'] }
  ];
  var days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var words = { clear:'Clear', part:'Partly cloudy', cloud:'Overcast', fog:'Fog', drizzle:'Drizzle',
    rain:'Rain', snow:'Snow', storm:'Thunderstorms', unknown:'Unavailable' };

  function $(id) { return document.getElementById(id); }
  function show(id, visible) { $(id).style.display = visible ? 'block' : 'none'; }
  function fmt(v, unit) { return valid(v) ? Math.round(v) + unit : '–'; }
  function date(iso) {
    var d = new Date(iso.slice(0, 10) + 'T12:00');
    return days[d.getDay()] + ', ' + months[d.getMonth()] + ' ' + d.getDate();
  }
  function wind(c) {
    var dir = valid(c.wind_direction_10m) ? ['N','NE','E','SE','S','SW','W','NW'][Math.round(c.wind_direction_10m / 45) % 8] : '';
    return valid(c.wind_speed_10m) ? dir + ' ' + fmt(c.wind_speed_10m, ' mph') : '–';
  }
  function kind(code) {
    if (!valid(code)) return 'unknown';
    if (code >= 95) return 'storm';
    if (code === 85 || code === 86 || (code >= 71 && code <= 77)) return 'snow';
    if (code >= 61) return 'rain';
    if (code >= 51) return 'drizzle';
    if (code >= 45) return 'fog';
    return code >= 3 ? 'cloud' : code >= 1 ? 'part' : 'clear';
  }
  function condition(code) { return code === 1 ? 'Mostly clear' : words[kind(code)]; }

  var paths = {
    wind: 'M3 11H19a4 4 0 1 0-4-4M1 16H26a4 4 0 1 0-4-4M5 21H17a4 4 0 1 1-4 4',
    water: 'M3 10q3 4 7 0t7 0t7 0t7 0M3 17q3 4 7 0t7 0t7 0t7 0M3 24q3 4 7 0t7 0t7 0t7 0',
    waves: 'M2 23C12 24 8 8 20 8Q27 8 30 14Q20 10 21 17Q22 24 30 23M3 28h26',
    rise: 'M2 23H30M9 23a7 7 0 0 1 14 0M16 12V2m-4 4 4-4 4 4M4 12l3 3m21-3-3 3M6 28h20',
    set: 'M2 23H30M9 23a7 7 0 0 1 14 0M16 2v10m-4-4 4 4 4-4M4 12l3 3m21-3-3 3M6 28h20',
    drop: 'M16 2C12 9 6 15 6 20a10 10 0 0 0 20 0C26 15 20 9 16 2Z'
  };
  function symbol(name) {
    return '<svg class="symbol" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="' + paths[name] + '"/></svg>';
  }
  function icon(k) {
    var sun = '<path d="M0-25v5M0 20v5M-25 0h5M20 0h5M-18-18l4 4m28 28 4 4M-18 18l4-4m28-28 4-4" fill="none" stroke="#ffcb74" stroke-width="3.5" stroke-linecap="round"/><circle r="14" fill="#ffcf7a"/>';
    var cloud = '<path d="M15 43a10 10 0 1 1 2-20 16 16 0 0 1 31 1 10 10 0 1 1 1 19Z" fill="#b4d4ef"/>' +
      '<path d="M14 43a9 9 0 1 1 5-16 13 13 0 0 1 24 2 8 8 0 1 1 5 14Z" fill="#ebf6ff"/>';
    var s = k === 'clear' ? '<g transform="translate(32 32)">' + sun + '</g>' :
      k === 'part' ? '<g transform="translate(41 21) scale(.74)">' + sun + '</g><g transform="translate(-1 7)">' + cloud + '</g>' :
      k === 'cloud' ? '<g transform="translate(0 5)">' + cloud + '</g>' : cloud;
    if (k === 'fog') s = '<path d="M8 18h39M17 30h40M8 42h39M22 54h29" stroke="#c3e8ff" stroke-linecap="round" stroke-width="4"/>';
    if (k === 'rain' || k === 'drizzle') s += '<path d="M20 48l-4 8M34 48l-5 11M48 48l-4 8" stroke="#64cbff" stroke-width="4" stroke-linecap="round"/>';
    if (k === 'snow') s += '<g fill="#d0efff"><circle cx="18" cy="51" r="3"/><circle cx="32" cy="56" r="3"/><circle cx="46" cy="51" r="3"/></g>';
    if (k === 'storm') s += '<path d="M33 32L21 49h10l-3 13 17-20H34l6-10Z" fill="#ffbd59" stroke="#78572b"/>';
    if (k === 'unknown') s = '<path d="M21 32h22" stroke="#829eb7" stroke-width="4"/>';
    return '<svg class="ic" viewBox="0 0 64 64">' + s + '</svg>';
  }

  function scenery(k, t) {
    var d = F.daily, i = d.time.indexOf(t.slice(0, 10)), rise = d.sunrise[i], set = d.sunset[i];
    var dark = t < rise || t >= set;
    var edge = Math.min(Math.abs(Date.parse(t) - Date.parse(rise)), Math.abs(Date.parse(t) - Date.parse(set))) / 3600000;
    var wet = k === 'rain' || k === 'storm' || k === 'drizzle';
    var cloud = wet || k === 'cloud' || k === 'fog' || k === 'snow';
    var art = cloud ? 'rain' : dark ? (edge < 1.1 ? 'dusk' : 'night') : edge < 1.2 ? 'gold' : 'day';
    var style = art + (cloud && dark ? ' shaded' : '') + (cloud ? '' : dark ? ' moonlit' : ' sunny') +
      (dark || cloud || art === 'gold' ? ' lit' : '') + (k === 'fog' || k === 'snow' ? ' foggy' : '') + (wet ? ' wet' : '');
    if (style === lastScene) return;
    $('coast').className = lastScene = style;
    var ph = ((Date.parse(t) - Date.UTC(2000, 0, 6, 18, 14)) / 864e5 / 29.530588853) % 1;
    var term = Math.cos(ph * Math.PI * 2);
    $('sunMoon').innerHTML = dark && !cloud ? '<svg viewBox="0 0 94 94"><path fill="#f5f9ff" transform="' +
      (ph > .5 ? 'translate(94 0) scale(-1 1)' : '') + '" d="M47 0A47 47 0 0 1 47 94A' + Math.max(.1, Math.abs(term) * 47) + ' 47 0 0 ' +
      (term > 0 ? 0 : 1) + ' 47 0Z"/></svg>' : '';
  }

  function effects() {
    var i, lines = '', rain = '';
    for (i = 0; i < 53; i++) {
      var x = Math.round(72 + Math.sin(i * 53) * (11 + i * .75));
      lines += 'M' + x + ' ' + (i + 2) + 'h' + (2 + i % 11);
    }
    for (i = 0; i < 138; i++)
      rain += 'M' + (i * 127 % 876) + ' ' + (i * i * 13 % 89) + 'l-5 ' + (12 + i % 12);
    $('shimmer').innerHTML = '<svg width="148" height="70"><path d="' + lines + '" stroke="#fffbcd" opacity=".8"/></svg>';
    $('squall').innerHTML = '<svg width="876" height="470" stroke="#daefff" stroke-width="1.6" opacity=".43">' +
      [0,1,2,3,4].map(function (n) { return '<path d="' + rain + '" transform="translate(' + (-24 * n) + ' ' + (90 * n) + ')"/>'; }).join('') + '</svg>';
  }
  function hero(title, value, name, desc, extra) {
    return '<div class="hero"><div class="eyebrow">' + title + '</div><div class="readout"><div class="big">' +
      value + '</div><div class="details"><h1>' + name + '</h1><div class="desc">' + desc + '</div>' +
      '<div class="aux">' + extra + '</div></div></div></div>';
  }
  function metric(iconName, label) { return '<span>' + symbol(iconName) + label + '</span>'; }
  function temp(v) { return valid(v) ? Math.round(v) + '<span class="degree">°</span>' : '–'; }

  function drawNow() {
    var d = F.daily, c = F.current, a = chosenDay, current = !a;
    var code = current ? c.weather_code : d.weather_code[a], after = c.time >= d.sunset[0];
    var rise = time(d.sunrise[a]), set = time(d.sunset[a]);
    var hi = fmt(d.temperature_2m_max[a], '°'), low = fmt(d.temperature_2m_min[a], '°');
    var headline = current ? 'Feels like ' + fmt(c.apparent_temperature, '°') + ' &nbsp;·&nbsp; H ' + hi + ' &nbsp; L ' + low :
      'Low ' + low + ' &nbsp;·&nbsp; ' + fmt(d.precipitation_probability_max[a], '%') + ' chance of precipitation';
    var solar = after && d.sunrise[1] ? metric('rise', 'Sunrise ' + time(d.sunrise[1])) :
      c.time < d.sunrise[0] ? metric('rise', 'Sunrise ' + rise) : metric('set', 'Sunset ' + set);
    var sub = current ? metric('wind', wind(c)) + solar : metric('rise', 'Sunrise ' + rise) + metric('set', 'Sunset ' + set);
    var html = hero(date(d.time[a]) + (current ? '' : ' &nbsp;·&nbsp; Daily high'), temp(current ? c.temperature_2m : d.temperature_2m_max[a]), condition(code), headline, sub);
    html += '<div class="chart"><h2>' + (current ? 'Next 12 hours' : 'Hourly forecast') +
      '</h2><div class="key"><span style="color:#ffd18b">━ &nbsp; Temperature °F</span> &nbsp; &nbsp; <b>' +
      symbol('drop') + 'Precipitation chance</b></div>' + charts.hourly(F, a) + '</div>';
    html += '<div id="week">';
    for (var i = 0; i < d.time.length; i++) {
      var p = d.precipitation_probability_max[i];
      var name = !i ? 'Today' : date(d.time[i]).split(',')[0];
      html += '<div class="day' + (name.length > 8 ? ' long' : '') + (i === a ? ' selected' : '') + '"><b>' + name +
        '</b>' + (valid(p) && p >= 20 ? '<span class="pop">' + symbol('drop') + Math.round(p) + '%</span>' : '') +
        '<div class="temps">' + icon(kind(d.weather_code[i])) + fmt(d.temperature_2m_max[i], '°') +
        '<i>' + fmt(d.temperature_2m_min[i], '°') + '</i></div></div>';
    }
    $('now').innerHTML = html + '</div>';
    scenery(kind(code), current ? c.time : d.time[a] + 'T12:00');
  }

  function conditions(t) {
    // Match the actual local hour. Forecast and sea responses can span different dates.
    function at(h) {
      var result = {}, i = h.time.indexOf(t);
      for (var key in h) if (key !== 'time') result[key] = h[key][i];
      return result;
    }
    var c = t ? at(F.hourly) : F.current, mc = t ? at(M.hourly) : M.current;
    var d = F.daily, day = t ? d.time.indexOf(t.slice(0, 10)) : 0;
    function stat(iconName, name, data) {
      return '<div' + (iconName === 'rise' || iconName === 'set' ? ' class="solar"' : '') + '><p>' + symbol(iconName) +
        name + '</p><b>' + data + '</b></div>';
    }
    $('seaStats').innerHTML = stat('water', 'Water', fmt(mc.sea_surface_temperature, '°F')) +
      stat('waves', 'Waves', valid(mc.wave_height) ? mc.wave_height.toFixed(1) + ' ft' : '–') +
      stat('wind', 'Wind', wind(c)) + stat('wind', 'Gusts', fmt(c.wind_gusts_10m, ' mph')) +
      stat('rise', 'Sunrise', time(d.sunrise[day])) + stat('set', 'Sunset', time(d.sunset[day]));
    scenery(kind(c.weather_code), t || c.time);
  }
  function selectHour() {
    if (!tide) { conditions(); return; }
    var i = selectedHour, v = tide.values[i], dv = i < 24 ? tide.values[i + 1] - v : v - tide.values[i - 1];
    var title = i ? date(tide.times[i]) + ' &nbsp;·&nbsp; ' + time(tide.times[i]) : 'Sea level &nbsp;·&nbsp; ' + time(tide.times[0]);
    var direction = Math.abs(dv) < .005 ? 'Steady' : dv > 0 ? 'Rising' : 'Falling';
    var detail = i === 24 ? 'End of 24-hour outlook' : 'No further turn in this forecast';
    for (var j = 0; j < tide.turns.length; j++) {
      var turn = tide.turns[j];
      if (turn.i === i) direction = turn.type + ' tide';
      if (turn.i > i) {
        detail = turn.type + ' at ' + time(tide.times[turn.i]) + ' &nbsp;·&nbsp; ' + charts.level(tide.values[turn.i]) + ' ft';
        break;
      }
    }
    $('level').innerHTML = hero(title, charts.level(v) + '<span class="unit">ft</span>', direction, detail, 'Relative to mean sea level');
    tide.select(i);
    conditions(i ? tide.times[i] : null);
  }
  function drawMarine() {
    tide = charts.tides(M);
    $('marine').innerHTML = '<div id="level">' + (tide ? '' : hero('Marine outlook', '–', 'Sea level unavailable', 'Check the offshore point', '')) +
      '</div><div class="chart"><h2>Tide forecast</h2><div class="key">24 hours &nbsp; · &nbsp; Modelled sea level in feet</div>' +
      (tide ? tide.svg : '') + '</div><div id="seaStats"></div>';
    selectHour();
  }

  // The older TV has very little decoder memory. Never keep both loops alive.
  function clearMap() {
    clearTimeout(mapTimer);
    var img = $('mapFrame').querySelector('img');
    if (img) {
      img.onload = img.onerror = null;
      img.removeAttribute('src');
      img.parentNode.removeChild(img);
    }
    mapKey = null;
    mapLoaded = 0;
  }
  function mapImage(key) {
    if (key === mapKey) return;
    clearMap();
    mapKey = key;
    mapFailed = false;
    var img = new Image(), status = $('mapStatus');
    status.textContent = 'Loading map…';
    img.alt = maps[page - 1].title;
    img.style.display = 'none';
    img.onload = function () {
      clearTimeout(mapTimer);
      status.textContent = '';
      img.style.display = 'block';
      mapLoaded = Date.now();
    };
    function failed() {
      clearMap();
      mapKey = key;
      mapFailed = true;
      status.textContent = 'Map unavailable. Press OK to retry.';
    }
    img.onerror = failed;
    mapTimer = setTimeout(failed, 22000);
    $('mapFrame').appendChild(img);
    img.src = api + key;
  }
  function drawMap() {
    var map = maps[page - 1], view = views[page - 1];
    $('maps').className = expanded ? 'expanded' : '';
    $('mapSource').textContent = map.source;
    $('mapName').textContent = map.title;
    $('mapChoices').innerHTML = map.labels.map(function (name, i) {
      return '<div class="' + (view === i ? 'on' : '') + '">' + name + '</div>';
    }).join('');
    if (page === 1) {
      $('mapNote').innerHTML = !F ? '' : '<b>' + fmt(F.current.temperature_2m, '°') + ' &nbsp; ' + condition(F.current.weather_code) +
        '</b>Wind ' + wind(F.current) + '<br>Gusts ' + fmt(F.current.wind_gusts_10m, ' mph');
    } else {
      $('mapNote').innerHTML = '<b>Tropical development</b>Chance of formation within ' + (view ? '2' : '7') +
        ' days. Shaded areas show where a storm could form.';
    }
    mapImage(map.routes[view]);
  }
  function footer() {
    var map = page === 1 || page === 2;
    var action = map ? 'Switch view' : page === 3 ? 'Explore hours' : 'Choose day';
    var ok = map ? (expanded ? 'Shrink' : 'Enlarge') : page === 3 ? 'Current hour' : 'Today';
    var source = map ? (page === 1 ? 'NWS' : 'NOAA · NHC') + ' &nbsp;·&nbsp; ' + maps[page - 1].labels[views[page - 1]] :
      page === 3 ? 'Open-Meteo · Copernicus Marine' : 'Open-Meteo · NWS';
    var stale = !map && (staleForecast || (page === 3 && staleMarine));
    $('hint').innerHTML = '<span><b>◀ ▶</b>&nbsp; Pages</span><span><b>▲ ▼</b>&nbsp; ' + action + '</span><span><b>OK</b>&nbsp; ' +
      ok + '</span><span><b>Back</b>&nbsp; ' + (expanded ? 'Shrink' : 'Home') + '</span>';
    $('source').className = stale ? 'stale' : '';
    $('source').innerHTML = stale ? 'Refresh failed · last forecast shown' : source;
    $('alert').textContent = alerts && alerts.length ? '⚠  ' + alerts[0] + (alerts.length > 1 ? '  (+' + (alerts.length - 1) + ')' : '') :
      alerted && !alerts ? 'Alerts unavailable' : '';
  }
  function render() {
    var map = page === 1 || page === 2, tabs = $('tabs').children;
    for (var i = 0; i < tabs.length; i++) tabs[i].className = i === page ? 'on' : '';
    var message = map ? '' : !F ? forecastStatus : page === 3 && !M ? marineStatus : '';
    show('vista', !map);
    show('now', !message && page === 0);
    show('maps', map);
    show('marine', !message && page === 3);
    $('msg').textContent = message;
    if (map) drawMap();
    else {
      if (mapKey) clearMap();
      if (!message) {
        if (page === 0) drawNow();
        else drawMarine();
      }
    }
    footer();
  }
  function changePage(next) {
    page = (next + 4) % 4;
    expanded = false;
    render();
  }
  function choose(step) {
    if (page === 0 && F) {
      chosenDay = step ? (chosenDay + step + F.daily.time.length) % F.daily.time.length : 0;
      drawNow();
    } else if (page === 3 && tide) {
      selectedHour = step ? (selectedHour + step + 25) % 25 : 0;
      selectHour();
    } else if (page === 1 || page === 2) {
      if (step) views[page - 1] = 1 - views[page - 1];
      else if (mapFailed) clearMap();
      else expanded = !expanded;
      drawMap(); footer();
    }
  }
  function get(name, cb) {
    var x = new XMLHttpRequest();
    x.open('GET', api + name);
    x.timeout = 15000;
    x.onload = function () {
      var d;
      try { d = JSON.parse(x.responseText); } catch (e) {}
      cb(d);
    };
    x.onerror = x.ontimeout = function () { cb(null); };
    x.send();
  }
  function tick() {
    var d = new Date(), h = d.getHours(), m = d.getMinutes();
    $('clock').innerHTML = ((h + 11) % 12 + 1) + ':' + (m < 10 ? '0' : '') + m + '<small>' + (h < 12 ? 'AM' : 'PM') + '</small>';
    if (mapKey && mapLoaded && Date.now() - mapLoaded >= 300000) {
      clearMap(); drawMap();
    }
  }
  function refresh() {
    get('forecast', function (f) {
      if (f && f.current && f.daily && f.hourly && f.daily.time.length) {
        if (F && F.daily.time[0] !== f.daily.time[0]) chosenDay = 0;
        F = f; staleForecast = false;
        if (chosenDay >= f.daily.time.length) chosenDay = 0;
      } else {
        forecastStatus = f && f.error === 'location not configured' ? 'Set a location in the Companion’s local.json.' : 'Local forecast unavailable. Press OK to retry.';
        staleForecast = !!F;
      }
      render();
    });
    get('marine', function (m) {
      if (m && m.current && m.hourly) {
        if (M && m.current.time.slice(0, 13) !== M.current.time.slice(0, 13)) selectedHour = 0;
        M = m; staleMarine = false;
      } else {
        marineStatus = 'Marine forecast unavailable. Press OK to retry.';
        staleMarine = !!M;
      }
      if (page === 3) render();
    });
  }
  function refreshAlerts() {
    get('alerts', function (a) {
      alerted = true;
      alerts = Array.isArray(a) ? a : null;
      footer();
    });
  }
  document.addEventListener('keydown', function (e) {
    var k = e.keyCode;
    if (k === 37 || k === 39) changePage(page + (k === 37 ? -1 : 1));
    else if (k === 38 || k === 40) choose(k === 38 ? -1 : 1);
    else if (k === 13) {
      if ((page === 0 || page === 3) && (!F || (page === 3 && !M))) refresh();
      else choose(0);
    } else if (k === 10009 || k === 27 || k === 8) {
      if (expanded) { expanded = false; render(); }
      else cfg.navigate('../index.html');
    } else return;
    e.preventDefault();
  });
  document.addEventListener('click', function (e) {
    var list = ['tabs', 'week', 'mapChoices'];
    for (var i = 0; i < list.length; i++) {
      var parent = $(list[i]);
      if (!parent || !parent.contains(e.target)) continue;
      for (var j = 0; j < parent.children.length; j++) {
        if (parent.children[j].contains(e.target)) {
          if (i === 0) changePage(j);
          else if (i === 1) { chosenDay = j; drawNow(); }
          else { views[page - 1] = j; render(); }
          return;
        }
      }
    }
    if ($('mapFrame').contains(e.target)) choose(0);
    if (tide && $('marine').contains(e.target)) {
      var plot = $('marine').querySelector('.plot');
      if (plot && plot.contains(e.target)) {
        var rect = plot.getBoundingClientRect();
        selectedHour = Math.max(0, Math.min(24, Math.round(((e.clientX - rect.left) / rect.width * 1736 - 55) / 1626 * 24)));
        selectHour();
      }
    }
  });
  if (/[?&](still=1|motion=low)\b/.test(location.search)) $('stage').className = 'still';
  effects(); tick(); render(); refresh(); refreshAlerts();
  setInterval(tick, 30000);
  setInterval(refresh, 600000);
  setInterval(refreshAlerts, 300000);
  cfg.appReady = true;
})();
