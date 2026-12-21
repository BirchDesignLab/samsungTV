// Small inline SVGs. Paths change only on a new forecast or a remote action.
(function () {
  'use strict';
  var width = 1736, inset = 55, span = width - 2 * inset;
  var warm = '#ffce81', blue = '#89e7ff', ink = '#eff6ff', muted = '#a8bed7';
  var empty = '<p class="eyebrow" style="margin-top:84px">Hourly data unavailable</p>';
  function valid(n) { return typeof n === 'number' && isFinite(n); }
  function time(iso) {
    if (!iso) return '–';
    var h = +iso.slice(11, 13), mm = iso.slice(14, 16);
    return ((h + 11) % 12 + 1) + ':' + mm + (h < 12 ? ' AM' : ' PM');
  }
  function short(iso) { return time(iso).replace(':00', ''); }
  function hour(times, now) { return times.indexOf(now.slice(0, 13) + ':00'); }
  function x(i, n) { return Math.round(inset + i * span / n); }
  function dot(cx, y, radius, fill, stroke) {
    return '<circle cx="' + cx + '" cy="' + y + '" r="' + radius + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="3"/>';
  }
  function label(cx, y, size, fill, text) {
    return '<text x="' + cx + '" y="' + y + '" fill="' + fill + '" font-size="' + size + '" text-anchor="middle">' + text + '</text>';
  }
  function guide(cx, y1, y2) {
    return '<path d="M' + cx + ' ' + y1 + 'V' + y2 + '" stroke="#b5cbed" stroke-width="1" opacity=".16" stroke-dasharray="3 7"/>';
  }
  function start(h, id, color) {
    return '<svg class="plot" width="' + width + '" height="' + h + '"><defs><linearGradient id="' + id + '" x1="0" x2="0" y1="0" y2="1">' +
      '<stop stop-color="' + color + '" stop-opacity=".28"/><stop offset="1" stop-color="' + color + '" stop-opacity="0"/></linearGradient></defs>';
  }
  function scale(values, top, bottom, minRange) {
    var lo = Math.min.apply(null, values), hi = Math.max.apply(null, values);
    return function (v) {
      return Math.round((top + bottom) / 2 - (v - (lo + hi) / 2) * (bottom - top) / Math.max(minRange, hi - lo));
    };
  }
  function curve(v, y, floor, color, id) {
    // Monotone cubic interpolation. A peak cannot overshoot the actual samples.
    var last = v.length - 1, path = 'M' + inset + ' ' + y(v[0]), i;
    function slope(i) {
      if (!i || i === last) return 0;
      var a = y(v[i]) - y(v[i - 1]), b = y(v[i + 1]) - y(v[i]);
      return a * b > 0 ? 2 * a * b / (a + b) : 0;
    }
    for (i = 1; i <= last; i++) {
      var left = x(i - 1, last), right = x(i, last), d = Math.round((right - left) / 3);
      path += ' C' + (left + d) + ' ' + Math.round(y(v[i - 1]) + slope(i - 1) / 3) + ' ' +
        (right - d) + ' ' + Math.round(y(v[i]) - slope(i) / 3) + ' ' + right + ' ' + y(v[i]);
    }
    return '<path d="' + path + ' V' + floor + ' H' + inset + 'Z" fill="url(#' + id + ')"/>' +
      '<path class="line" d="' + path + '" stroke="' + color + '" stroke-width="4" stroke-linecap="round" fill="none"/>';
  }
  function hourly(f, day) {
    var h = f.hourly, a = day ? h.time.indexOf(f.daily.time[day] + 'T00:00') : hour(h.time, f.current.time);
    var n = day ? 23 : 12, temps = h.temperature_2m.slice(a, a + n + 1), p = h.precipitation_probability.slice(a, a + n + 1);
    if (!day && valid(f.current.temperature_2m)) temps[0] = f.current.temperature_2m;
    if (a < 0 || temps.length !== n + 1 || !temps.every(valid)) return empty;
    var y = scale(temps, 56, 123, 5), ticks = '', grid = '', i;
    for (i = 0; i <= n; i++) {
      var px = x(i, n), py = y(temps[i]);
      if (valid(p[i]) && p[i] > 0) {
        var height = Math.round(p[i] * .62);
        grid += '<rect x="' + (px - 12) + '" y="' + (175 - height) + '" width="24" height="' + height +
          '" rx="4" fill="#59cbff" opacity=".44"/>';
      }
      if (i % (day ? 4 : 2) === 0 || i === n) {
        grid += guide(px, py + 12, 178);
        ticks += dot(px, py, 6, !i && !day ? warm : '#0b1c33', warm);
        ticks += label(px, py - 20, 27, ink, Math.round(temps[i]) + '°');
        ticks += label(px, 207, 22, blue, valid(p[i]) ? p[i] + '%' : '–');
        ticks += label(px, 249, 23, muted, !i && !day ? 'Now' : short(h.time[a + i]));
      }
    }
    return start(268, 'heat', warm) + grid + curve(temps, y, 179, warm, 'heat') + ticks + '</svg>';
  }
  function level(v) { return valid(v) ? (+v.toFixed(1)).toFixed(1) : '–'; }
  function tides(m) {
    var h = m.hourly, a = hour(h.time, m.current.time), v = h.sea_level_height_msl.slice(a, a + 25);
    if (a < 0 || v.length !== 25 || !v.every(valid)) return null;
    var y = scale(v, 67, 201, .5), grid = '', labels = '', turns = [], ends = { High: -300, Low: -300 };
    var times = h.time.slice(a, a + 25), i;
    for (i = 0; i <= 24; i++) {
      var px = x(i, 24), py = y(v[i]);
      if (i % 3 === 0) {
        grid += guide(px, 29, 263);
        labels += label(px, 300, 23, muted, i ? short(times[i]) : 'Now');
      }
      var prev = h.sea_level_height_msl[a + i - 1], next = h.sea_level_height_msl[a + i + 1];
      if (!valid(prev) || !valid(next)) continue;
      var up = v[i] > prev && v[i] >= next, down = v[i] < prev && v[i] <= next;
      if (!up && !down) continue;
      var type = up ? 'High' : 'Low', color = up ? warm : blue;
      turns.push({ i: i, type: type });
      labels += dot(px, py, 7, color, '#06172d');
      var lx = Math.max(148, Math.min(width - 148, px));
      if (lx - ends[type] >= 302) {
        labels += label(lx, py + (up ? -23 : 43), 24, color, type + ' ' + short(times[i]) + ' · ' + level(v[i]) + ' ft');
        ends[type] = lx;
      }
    }
    var base = start(318, 'sea', '#49e8e0') + grid + curve(v, y, 264, '#7de8e6', 'sea');
    return {
      values: v, times: times, turns: turns,
      svg: base + '<g id="cursor"><path stroke="#e2fffd" stroke-width="2" opacity=".65"/>' +
        dot(0, 0, 14, 'rgba(115,234,230,.35)', 'rgba(115,234,230,.12)') +
        dot(0, 0, 6, '#fff', '#31c8c1') + '</g>' + labels + '</svg>',
      select: function (i) {
        var marker = document.getElementById('cursor'), py = y(v[i]);
        marker.setAttribute('transform', 'translate(' + x(i, 24) + ' ' + py + ')');
        marker.firstChild.setAttribute('d', 'M0 12V' + (263 - py) + ' M0 -12V' + (20 - py));
      }
    };
  }
  window.WeatherCharts = { hourly: hourly, tides: tides, time: time, level: level, valid: valid };
})();
