// Living Sky • ES5 for Tizen 5.0. No per-frame JS. Only the current pair of
// panoramas stays referenced. Composite once per minute on one opaque surface.
(function () {
  'use strict';
  var W = 1920, H = 1080, HZ = 616, PI = Math.PI;
  var ctx, plates = {}, generation = 0, lastKey = '', lastGlint = '', lastProfile = '', probe = 0;
  function $(id) { return document.getElementById(id); }
  function clamp(n) { return Math.max(0, Math.min(1, n)); }
  function smooth(n) { n = clamp(n); return n * n * (3 - 2 * n); }
  function seeded(s) { return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }
  function show(id, on) { $(id).style.display = on ? 'block' : 'none'; }
  function phase() { return ((Date.now() - Date.UTC(2000, 0, 6, 18, 14)) / 864e5 / 29.530588853) % 1; }
  function gradient(x, y, r, rgb, strength) {
    var g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, 'rgba(' + rgb + ',' + strength + ')');
    g.addColorStop(.34, 'rgba(' + rgb + ',' + (.36 * strength) + ')');
    g.addColorStop(1, 'rgba(' + rgb + ',0)');
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }
  function orb(x, y, day, altitude, amount) {
    var r = day ? 53 : 42, ph = phase(), k = Math.cos(ph * 2 * PI), rand = seeded(704);
    ctx.save();
    // The disk passes behind the far shoreline and clears the bridge span.
    ctx.beginPath(); ctx.rect(0, 0, W, HZ - 20); ctx.clip();
    ctx.globalAlpha = amount;
    gradient(x, y, day ? 292 : 215, day ? '255,214,122' : '176,221,255', day ? .62 : .3);
    gradient(x, y, r * 1.9, day ? '255,242,184' : '214,229,255', day ? .88 : .29);
    ctx.translate(x, y);
    if (ph > .5 && !day) ctx.scale(-1, 1);
    ctx.beginPath(); ctx.arc(0, 0, r, 0, 2 * PI);
    if (day) {
      ctx.fillStyle = altitude > .6 ? '#fffff8' : '#fffadd'; ctx.fill();
    } else {
      ctx.fillStyle = 'rgba(17,36,77,.68)'; ctx.fill();
      ctx.beginPath();
      ctx.arc(0, 0, r, -PI / 2, PI / 2, false);
      ctx.ellipse(0, 0, Math.max(.1, Math.abs(k) * r), r, 0, PI / 2, -PI / 2, k > 0);
      ctx.closePath(); ctx.fillStyle = '#fffdf2'; ctx.fill(); ctx.clip();
      for (var i = 0; i < 225; i++) {
        ctx.fillStyle = 'rgba(72,99,142,' + (rand() * .095) + ')';
        ctx.beginPath(); ctx.arc((rand() * 2 - 1) * r, (rand() * 2 - 1) * r, 1 + 5 * rand(), 0, 2 * PI); ctx.fill();
      }
    }
    ctx.restore();
  }

  function flakes(snow) {
    // A single short, repeating texture. No translucent full-screen rain layer.
    var c = document.createElement('canvas'), r = seeded(712), x = c.getContext('2d');
    c.width = c.height = 180;
    for (var i = 0; i < 14; i++) {
      var px = r() * 180, py = r() * 180, len = snow ? 1 : 13 + r() * 30;
      x.lineCap = 'round'; x.strokeStyle = 'rgba(220,239,255,' + (.25 + r() * .65) + ')';
      x.lineWidth = snow ? 2 + r() * 3 : 1 + r();
      for (var j = 0; j < 2; j++) {
        x.beginPath(); x.moveTo(px, py - j * 180); x.lineTo(px - len * .23, py - j * 180 + len); x.stroke();
      }
    }
    return 'url(' + c.toDataURL() + ')';
  }
  function glints(day) {
    var key = day ? 'gold' : 'silver';
    if (key === lastGlint) return;
    lastGlint = key;
    var r = seeded(38);
    for (var i = 0; i < 2; i++) {
      var x = $('glit').children[i].getContext('2d');
      x.clearRect(0, 0, 218, 164);
      x.fillStyle = day ? '#fff6c8' : '#bdeaff';
      for (var j = 0; j < 230; j++) {
        var t = Math.pow(r(), 1.7);
        x.globalAlpha = (.12 + .85 * r()) * (1 - t);
        x.fillRect(109 + (r() - .5) * (28 + 166 * t) * r(), t * 164, 2 + r() * (5 + t * 13), 1 + t * 1.8);
      }
    }
  }
  function init() {
    ctx = $('sky').getContext('2d', { alpha: false });
    var points = [[158, 218], [527, 150], [637, 341], [1489, 90], [1820, 292], [1401, 372], [1172, 83]];
    function dots(id, coords) {
      $(id).innerHTML = coords.map(function (p, i) {
        return '<i style="left:' + p[0] + 'px;top:' + p[1] + 'px;animation-delay:-' + i * 2.7 + 's;animation-duration:' + (5 + (i * 7 % 5)) + 's"></i>';
      }).join('');
    }
    dots('stars', points);
    dots('fireflies', [[82, 485], [259, 523], [393, 652], [182, 662], [356, 399]]);
    $('rain').firstChild.style.backgroundImage = flakes(false);
  }

  // A short sample after settling, once per change of weather or day/night.
  // Keep low-cost mode for this visit if a majority of frames miss 24 fps.
  function budget(s, still) {
    var root = $('scene'), profile = s.kind + (s.night ? 'night' : 'day');
    var override = /[?&]motion=(low|full)\b/.exec(location.search);
    if (override) { root.setAttribute('data-motion', override[1]); return; }
    if (still || profile === lastProfile || root.getAttribute('data-motion') === 'low') return;
    lastProfile = profile;
    var id = ++probe, prev, total = 0, slow = 0;
    function sample(t) {
      if (id !== probe || document.hidden) return;
      if (prev && t - prev > 42) slow++;
      prev = t;
      if (++total <= 36) window.requestAnimationFrame(sample);
      else if (slow > 18) root.setAttribute('data-motion', 'low');
    }
    if (window.requestAnimationFrame) setTimeout(function () { window.requestAnimationFrame(sample); }, 1800);
  }

  function load(names, ready) {
    var id = ++generation, left = names.length, keep = {};
    function done() { if (!--left && id === generation) ready(); }
    names.forEach(function (name) {
      var img = plates[name];
      if (!img || (img.complete && !img.naturalWidth)) {
        img = new Image();
        img.src = 'sky/' + name + '.webp';
      }
      keep[name] = img;
    });
    plates = keep;
    names.forEach(function (name) {
      var img = plates[name];
      if (img.complete) done();
      else img.onload = img.onerror = done;
    });
  }

  // Time is measured from today's sunrise/sunset. One hour of soft twilight
  // on either side, with a longer transition from gold into blue daylight.
  function scene(hour, w) {
    var sr = w.sunrise || 6.5, ss = w.sunset || 18;
    var day = hour >= sr && hour < ss;
    var f = day ? (hour - sr) / (ss - sr) : ((hour - ss + 24) % 24) / (24 - ss + sr);
    var edge = Math.min(Math.abs(hour - sr), Math.abs(hour - ss));
    var alt = Math.sin(f * PI), name, next, blend;
    if (day) {
      name = 'gold'; next = 'day'; blend = smooth(edge / 1.85);
    } else if (edge < .62) {
      name = 'gold'; next = 'dusk'; blend = smooth(edge / .62);
    } else {
      name = 'dusk'; next = 'night'; blend = smooth((edge - .62) / 1.05);
    }
    var kind = w.kind || 'clear', snow = kind === 'snow', storm = kind === 'storm';
    var wet = kind === 'rain' || kind === 'drizzle' || storm || snow;
    var covered = wet || kind === 'fog' || kind === 'overcast';
    var night = !day && edge > .45, dark = !day && edge > 1.1;
    if (covered) {
      name = 'rain'; next = 'dusk'; blend = 0;
    }
    if (blend >= 1) { name = next; blend = 0; }
    return {
      day: day, night: night, dark: dark, wet: wet, covered: covered, kind: kind,
      snow: snow, storm: storm, heavy: w.heavy, cover: clamp((w.cloud || 0) / 100),
      alt: alt, x: Math.round(690 + 491 * f), y: Math.round(649 - 195 * Math.sqrt(Math.max(0, alt))),
      shade: covered && !day ? smooth(edge / 1.2) * .62 : 0,
      names: blend ? [name, next] : [name], blend: blend
    };
  }
  function draw(s) {
    var a = plates[s.names[0]], b = plates[s.names[1]];
    var base = a.naturalWidth ? a : b;
    if (!base || !base.naturalWidth) {
      // A CDN miss must never leave Home black. Retry at the next tick.
      lastKey = '';
      $('sky').style.visibility = 'hidden';
      return;
    }
    $('sky').style.visibility = '';
    ctx.drawImage(base, 0, 0);
    if (b && b.naturalWidth && a === base) {
      ctx.globalAlpha = s.blend; ctx.drawImage(b, 0, 0); ctx.globalAlpha = 1;
    }
    if (!a.naturalWidth || (b && !b.naturalWidth)) lastKey = '';
    if (!s.covered) {
      orb(s.x, s.y, s.day, s.alt, smooth(s.alt * 16) * (1 - s.cover * .33));
      ctx.save();
      ctx.globalAlpha = smooth(s.alt * 12);
      ctx.translate(s.x, HZ + 5); ctx.scale(.6, 1.7);
      ctx.beginPath(); ctx.rect(-145, 0, 290, 160); ctx.clip();
      gradient(0, 0, 120, s.day ? '255,202,116' : '167,220,255', s.day ? .46 : .16);
      ctx.restore();
    }
    if (s.kind === 'fog' || s.snow) {
      var mist = ctx.createLinearGradient(0, 240, 0, 838);
      mist.addColorStop(0, 'rgba(205,217,226,0)');
      mist.addColorStop(.56, 'rgba(205,217,226,.73)');
      mist.addColorStop(1, 'rgba(205,217,226,0)');
      ctx.fillStyle = mist; ctx.fillRect(0, 240, W, 598);
    }
    if (s.shade || s.storm) {
      ctx.fillStyle = 'rgba(2,8,30,' + (s.shade + (s.storm ? .15 : 0)) + ')';
      ctx.fillRect(0, 0, W, H);
    }
    // Static falloff for TV legibility, painted into the same surface.
    var veil = ctx.createLinearGradient(0, 0, 0, 418);
    veil.addColorStop(0, 'rgba(0,8,29,.32)'); veil.addColorStop(1, 'rgba(0,8,29,0)');
    ctx.fillStyle = veil; ctx.fillRect(0, 0, W, 418);
    $('sky').setAttribute('data-scene', s.names.join(' '));
  }
  function render(hour, weather, opts) {
    var s = scene(hour, weather || {}), still = opts && opts.still;
    var key = JSON.stringify(s) + (still ? 'still' : '');
    if (key === lastKey) return;
    lastKey = key;
    load(s.names, function () { draw(s); budget(s, still); });
    var lit = s.night || s.covered || (s.day && s.alt < .22);
    var sceneEl = $('scene');
    sceneEl.className = (still ? 'still ' : '') + (s.storm ? 'storm' : '');
    show('beam', lit && !s.wet); show('lampglow', lit);
    show('stars', s.dark && !s.covered); show('meteor', s.dark && !s.covered);
    show('fireflies', lit && !s.covered);
    show('boat', !s.storm && !s.snow);
    show('birds', !s.night && !s.covered);
    show('clouds', !s.covered && (s.kind === 'partly' || s.cover > .16));
    show('glit', !s.covered && s.alt > .025);
    if (!s.covered) {
      glints(s.day);
      $('glit').style.left = (s.x - 109) + 'px';
      $('glit').style.opacity = (s.day ? .94 : .55) * smooth(s.alt * 12);
      $('clouds').style.opacity = (s.night ? .28 : .6) * (.5 + s.cover / 2);
    }
    show('rain', s.wet); show('flash', s.storm);
    if (s.wet) {
      var rain = $('rain'), drops = rain.firstChild;
      if (s.snow !== (rain.className === 'snow')) drops.style.backgroundImage = flakes(s.snow);
      rain.className = s.snow ? 'snow' : '';
      drops.style.opacity = s.snow ? .8 : s.kind === 'drizzle' ? .14 : s.heavy ? .52 : .31;
      drops.style.animationDuration = s.snow ? '3.1s' : s.kind === 'drizzle' ? '.56s' : '.28s';
    }
  }
  window.Sky = { init: init, render: render };
})();
