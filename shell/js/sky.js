// Living Sky, Gulf Coast edition (Biloxi / Ocean Springs): big sky over flat Gulf
// water, live oaks hung with Spanish moss on both banks, a fishing pier, the white
// lighthouse on the point, the Biloxi Bay Bridge arch and a shrimp boat on the
// horizon. The sky follows the real time of day (anchored to today's sunrise/sunset)
// and the real weather.
// ES5 for Chromium 63. Sky.render(hour, weather) repaints colours and positions;
// call it about once a minute. Between calls only cheap transform/opacity loops run.
(function () {
  'use strict';
  var HZ = 640;   // horizon line (px)
  function $(id) { return document.getElementById(id); }
  function seeded(s) { return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }
  function hex(h) { return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]; }
  function mix(a, b, t) { return [0, 1, 2].map(function (i) { return Math.round(a[i] + (b[i] - a[i]) * t); }); }
  function css(c, a) { return a == null ? 'rgb(' + c.join(',') + ')' : 'rgba(' + c.join(',') + ',' + a + ')'; }
  function clamp(n, lo, hi) { return n < lo ? lo : n > hi ? hi : n; }
  function f1(n) { return n.toFixed(1); }

  // Palette by "sky hour". Real time is mapped onto this scale so that real
  // sunrise lands at 6.9 and real sunset at 18.3.
  // [hour, zenith, middle, horizon, silhouette tint, darkness 0..1]
  var KEY = [
    [0,    '#02030b', '#08143a', '#1a2a5a', '#070c1e', 1],
    [5,    '#060a26', '#1e2456', '#4a3d6e', '#100f26', .85],
    [6.5,  '#22336e', '#9a5f8a', '#ffad7a', '#2a1e36', .35],
    [8,    '#2f6fd0', '#79aeeb', '#d4e8ff', '#2c3a52', 0],
    [12,   '#1f63cf', '#5f9ee9', '#bfe0ff', '#2c3b55', 0],
    [16.5, '#2c5fb0', '#86a9db', '#ffd7a3', '#30344a', .05],
    [18,   '#25306a', '#b85c7c', '#ff9a52', '#2a1a30', .35],
    [19.3, '#0f1440', '#40306a', '#a2566a', '#141026', .7],
    [20.6, '#040824', '#0c1845', '#243060', '#080c22', .95],
    [24,   '#02030b', '#08143a', '#1a2a5a', '#070c1e', 1]
  ];
  // How each kind of weather changes the scene.
  var WX = {
    clear:    { grey: 0,   dim: 0,   cover: 0,   deck: 0,   fog: 0,   rain: 0 },
    partly:   { grey: .12, dim: 0,   cover: .45, deck: 0,   fog: 0,   rain: 0 },
    overcast: { grey: .6,  dim: .12, cover: 1,   deck: .75, fog: 0,   rain: 0 },
    fog:      { grey: .55, dim: .05, cover: .9,  deck: .35, fog: 1,   rain: 0 },
    drizzle:  { grey: .6,  dim: .2,  cover: 1,   deck: .85, fog: .3,  rain: 1 },
    rain:     { grey: .7,  dim: .28, cover: 1,   deck: .9,  fog: .3,  rain: 2 },
    storm:    { grey: .8,  dim: .32, cover: 1,   deck: 1,   fog: .2,  rain: 3 },
    snow:     { grey: .6,  dim: .1,  cover: 1,   deck: .75, fog: .4,  rain: 0 }
  };
  var cloudEls = [], cloudCount = -1, rainLevel = -1, G = {}, starCanvas = null, starAlpha = -1, starUrl = '', moonDrawn = -1;

  function skyHour(h, sr, ss) {
    var A = [[0, 0], [sr - 2, 4.9], [sr, 6.9], [ss, 18.3], [ss + 2.3, 20.6], [24, 24]];
    for (var i = 0; i < A.length - 1; i++) {
      if (h <= A[i + 1][0]) return A[i][1] + (h - A[i][0]) / (A[i + 1][0] - A[i][0]) * (A[i + 1][1] - A[i][1]);
    }
    return h;
  }
  function moonPhase(d) {   // 0 new, .5 full
    var f = ((d.getTime() - Date.UTC(2000, 0, 6, 18, 14)) / 864e5 / 29.530588853) % 1;
    return f < 0 ? f + 1 : f;
  }

  // ---------------------------------------------------------------- the land, drawn once
  // Southern live oak: a massive short trunk forking low into thick, twisting limbs
  // that reach wide (the lowest sweep down toward the ground and lift at the tip),
  // branching into smaller limbs that end in airy leaf tufts with sky between them.
  // Spanish moss hangs from the limbs. Returns { tree, moss } (moss sits behind).
  // mains: [angle deg (-90 = up), length, width, depth] or ['sweep', dir, length, width].
  function liveOak(cx, base, S, seed, mains) {
    var r = seeded(seed), tree = '', moss = '';
    function P(x, y) { return f1(x) + ' ' + f1(y); }
    function bez(p0, c1, c2, p3, t) {
      var u = 1 - t;
      return [u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
              u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1]];
    }
    function taper(p0, c1, c2, p3, w0, w1) {   // a limb as a filled shape that narrows along its length
      var L = [], R = [], n = 9;
      for (var i = 0; i <= n; i++) {
        var t = i / n, a = bez(p0, c1, c2, p3, t), f = bez(p0, c1, c2, p3, Math.min(1, t + .02)), g = bez(p0, c1, c2, p3, Math.max(0, t - .02));
        var dx = f[0] - g[0], dy = f[1] - g[1], l = Math.sqrt(dx * dx + dy * dy) || 1, w = (w0 + (w1 - w0) * t) / 2;
        L.push(P(a[0] - dy / l * w, a[1] + dx / l * w)); R.unshift(P(a[0] + dy / l * w, a[1] - dx / l * w));
      }
      return '<path d="M' + L.join(' L') + ' L' + R.join(' L') + ' Z"/>';
    }
    function tuft(x, y, s) {
      for (var k = 0; k < 6; k++) {
        var rx = (8 + r() * 11) * s;
        tree += '<ellipse cx="' + f1(x + (r() - .5) * 34 * s) + '" cy="' + f1(y - r() * 18 * s) + '" rx="' + f1(rx) + '" ry="' + f1(rx * (.5 + r() * .25)) + '"/>';
      }
    }
    function wisp(x, y) {
      var L = (18 + r() * 60) * S, w = (2.5 + r() * 3.5) * S, sw = (r() - .5) * 7 * S;
      moss += '<path d="M' + P(x - w, y) + ' Q' + P(x - w * .4 + sw, y + L * .5) + ' ' + P(x + sw * 1.5, y + L) +
        ' Q' + P(x + w * .4 + sw, y + L * .5) + ' ' + P(x + w, y) + ' Z"/>';
    }
    function mossAlong(p0, c1, c2, p3, w, len) {
      for (var m = 0, n = Math.round(len / (34 * S)); m < n; m++) {
        if (r() < .3) continue;
        var q = bez(p0, c1, c2, p3, .15 + r() * .85);
        wisp(q[0], q[1] + w * .25);
      }
    }
    function grow(p0, c1, c2, p3, w0, w1, ang, len, depth) {   // children along a drawn limb
      if (depth <= 0) {
        tuft(p3[0], p3[1], S);
        var q = bez(p0, c1, c2, p3, .6); tuft(q[0], q[1] - 5 * S, S * .8);
        return;
      }
      var kids = 2 + (r() < .45 ? 1 : 0);
      for (var k = 0; k < kids; k++) {
        var t = .4 + r() * .5, q2 = bez(p0, c1, c2, p3, t), side = k % 2 ? 1 : -1;
        var na = ang + side * (.35 + r() * .5);
        na += (-Math.PI / 2 - na) * .18;   // reach for the light a little
        branch(q2, na, len * (.48 + r() * .2), (w0 + (w1 - w0) * t) * .62, depth - 1);
      }
      branch(p3, ang + (r() - .5) * .45 + (-Math.PI / 2 - ang) * .12, len * .5, w1, depth - 1);
    }
    function branch(p0, ang, len, w, depth) {
      var dx = Math.cos(ang), dy = Math.sin(ang), nx = -dy, ny = dx;
      if (dy < 0 && p0[1] + dy * len < ceil) len = Math.max(12 * S, (p0[1] - ceil) / -dy);   // keep it wider than tall
      var bend = (r() - .5) * .6 * len;
      var p3 = [p0[0] + dx * len, p0[1] + dy * len];
      var c1 = [p0[0] + dx * len * .33 + nx * bend, p0[1] + dy * len * .33 + ny * bend];
      var c2 = [p0[0] + dx * len * .66 - nx * bend * .7, p0[1] + dy * len * .66 - ny * bend * .7];
      var w1 = w * .55;
      tree += taper(p0, c1, c2, p3, w, w1);
      if (w > 3 * S) mossAlong(p0, c1, c2, p3, w, len);
      grow(p0, c1, c2, p3, w, w1, ang, len, depth);
    }
    function sweep(p0, dir, len, w) {   // low limb that dips toward the ground and lifts at the tip
      var p3 = [p0[0] + dir * len, base - 46 * S];
      var c1 = [p0[0] + dir * len * .35, p0[1] - 34 * S], c2 = [p0[0] + dir * len * .72, base + 8 * S];
      tree += taper(p0, c1, c2, p3, w, w * .4);
      mossAlong(p0, c1, c2, p3, w, len);
      for (var k = 0; k < 3; k++) {   // a few limbs rising off its back
        var t = .3 + k * .22 + r() * .08, q = bez(p0, c1, c2, p3, t);
        branch(q, -Math.PI / 2 + dir * (.5 + r() * .5), len * (.32 + r() * .12), w * (.55 - t * .3), 1);
      }
      grow(p0, c1, c2, p3, w, w * .4, dir > 0 ? -.3 : Math.PI + .3, len * .6, 1);
    }
    // trunk: massive, flared at the roots, forking low
    var fy = base - 72 * S, tw = 30 * S, ceil = base - 300 * S;
    tree += '<path d="M' + P(cx - tw * 1.9, base) + ' Q' + P(cx - tw * .9, base - 20 * S) + ' ' + P(cx - tw * .95, fy) +
      ' L' + P(cx + tw * .95, fy) + ' Q' + P(cx + tw * .9, base - 20 * S) + ' ' + P(cx + tw * 1.9, base) + ' Z"/>';
    mains.forEach(function (m) {
      if (m[0] === 'sweep') sweep([cx + m[1] * tw * .4, fy + 8 * S], m[1], m[2] * S, m[3] * S);
      else branch([cx + Math.cos(m[0] * Math.PI / 180) * tw * .4, fy + 4 * S], m[0] * Math.PI / 180, m[1] * S, m[2] * S, m[3]);
    });
    return { tree: tree, moss: moss };
  }
  function bridge(x0, x1, peakX) {   // Biloxi Bay Bridge to Ocean Springs: long low deck, high arch over the channel
    var s = 'M' + x0 + ' ' + (HZ - 4), p = '';
    for (var x = x0; x <= x1; x += 6) {
      var d = Math.abs(x - peakX), y = HZ - 5 - Math.max(0, 1 - d / 120) * 20 - (x - x0) / (x1 - x0) * 1.5;
      s += ' L' + x + ' ' + f1(y);
      if ((x - x0) % 18 === 0) p += '<rect x="' + x + '" y="' + f1(y) + '" width="1.2" height="' + f1(HZ - y) + '"/>';
    }
    for (x = x1; x >= x0; x -= 6) {
      d = Math.abs(x - peakX); y = HZ - 5 - Math.max(0, 1 - d / 120) * 20 - (x - x0) / (x1 - x0) * 1.5;
      s += ' L' + x + ' ' + f1(y + 2.4);
    }
    return '<path d="' + s + ' Z"/>' + p;
  }
  function moonImage(ph) {   // lit part only; the dark part is just faint earthshine
    var c = document.createElement('canvas'), x = c.getContext('2d'), R = 48, k = Math.cos(ph * 2 * Math.PI);
    c.width = c.height = 96;
    x.translate(R, R);
    if (ph > .5) x.scale(-1, 1);   // waning: lit on the left
    x.fillStyle = 'rgba(200,212,240,.06)';
    x.beginPath(); x.arc(0, 0, R - .5, 0, 6.283); x.fill();
    x.beginPath();
    x.arc(0, 0, R - .5, -Math.PI / 2, Math.PI / 2, false);
    x.ellipse(0, 0, Math.max(.5, Math.abs(k) * (R - .5)), R - .5, 0, Math.PI / 2, -Math.PI / 2, k > 0);
    x.closePath();
    var g = x.createRadialGradient(-R * .25, -R * .3, R * .1, 0, 0, R);
    g.addColorStop(0, '#fbfcff'); g.addColorStop(.6, '#dde3f2'); g.addColorStop(1, '#bcc6de');
    x.fillStyle = g; x.fill();
    x.save(); x.clip(); x.fillStyle = 'rgba(140,150,185,.2)';
    [[-14, -10, 11], [10, 6, 8], [-4, 18, 7], [16, -18, 6], [22, 14, 5]].forEach(function (m) { x.beginPath(); x.arc(m[0], m[1], m[2], 0, 6.283); x.fill(); });
    x.restore();
    return 'url(' + c.toDataURL() + ')';
  }
  function marsh(x0, x1, yAt, r) {   // grass tufts along the bank
    var s = '';
    for (var x = x0; x < x1; x += 5 + r() * 6) {
      var y = yAt(x), h = 8 + r() * 18;
      s += '<path d="M' + f1(x - 2) + ' ' + f1(y + 2) + ' L' + f1(x + r() * 6 - 3) + ' ' + f1(y - h) + ' L' + f1(x + 2) + ' ' + f1(y + 2) + ' Z"/>';
    }
    return s;
  }
  function pier() {   // fishing pier running from the bank out toward the horizon
    var x0 = 360, y0 = 752, x1 = 900, y1 = 661, s = '', n = 22;
    s += '<path d="M' + x0 + ' ' + (y0 - 5) + ' L' + x1 + ' ' + (y1 - 1.5) + ' L' + x1 + ' ' + (y1 + 1.5) + ' L' + x0 + ' ' + (y0 + 6) + ' Z"/>';
    s += '<path d="M' + x0 + ' ' + (y0 - 20) + ' L' + x1 + ' ' + (y1 - 7) + '" fill="none" stroke-width="2"/>';
    for (var i = 0; i <= n; i++) {
      var t = i / n, k = Math.pow(t, .8), x = x0 + (x1 - x0) * k, y = y0 + (y1 - y0) * k, sc = 1 - t * .8;
      s += '<rect x="' + f1(x - 2 * sc) + '" y="' + f1(y) + '" width="' + f1(4 * sc + .6) + '" height="' + f1(30 * sc + 3) + '"/>';
      if (i % 2 === 0) s += '<rect x="' + f1(x - .8 * sc) + '" y="' + f1(y - 20 * sc - 1) + '" width="' + f1(1.6 * sc + .5) + '" height="' + f1(20 * sc) + '"/>';
    }
    s += '<path d="M' + (x1 - 26) + ' ' + (y1 - 2) + ' L' + (x1 - 20) + ' ' + (y1 - 14) + ' L' + (x1 + 20) + ' ' + (y1 - 14) + ' L' + (x1 + 26) + ' ' + (y1 - 2) + ' Z"/>';
    return s;
  }
  function lighthouse() {   // white tower, black lantern, on a low point of land
    return {
      land: '<path d="M1300 724 Q1560 696 1920 696 L1920 746 Q1640 744 1300 724 Z"/>',
      tower: '<path d="M1737 704 L1783 704 L1775 524 L1745 524 Z"/>',
      dark: '<rect x="1736" y="514" width="48" height="10"/><path d="M1744 488 L1776 488 L1760 470 Z"/><rect x="1758" y="462" width="4" height="10"/>' +
        '<rect x="1747" y="489" width="3" height="25"/><rect x="1770" y="489" width="3" height="25"/>',
      lamp: '<rect x="1750" y="489" width="20" height="25"/>'
    };
  }
  function boat(o) {   // shrimp boat with its outrigger booms, sitting on the horizon (o = x of the mast)
    return '<path d="M' + (o - 39) + ' ' + (HZ - 1) + ' L' + (o + 25) + ' ' + (HZ - 1) + ' L' + (o + 19) + ' ' + (HZ - 8) + ' L' + (o - 35) + ' ' + (HZ - 8) + ' Z"/>' +
      '<rect x="' + (o - 21) + '" y="' + (HZ - 17) + '" width="16" height="10"/><rect x="' + (o - 1) + '" y="' + (HZ - 30) + '" width="2.5" height="23"/>' +
      '<path d="M' + o + ' ' + (HZ - 28) + ' L' + (o - 35) + ' ' + (HZ - 44) + '" fill="none" stroke-width="1.6"/><path d="M' + o + ' ' + (HZ - 28) + ' L' + (o + 35) + ' ' + (HZ - 44) + '" fill="none" stroke-width="1.6"/>';
  }
  function island(x0, x1, r) {   // the barrier island: a sliver with tree bumps
    var s = 'M' + x0 + ' ' + HZ + ' ';
    for (var x = x0; x <= x1; x += 10) {
      var edge = Math.min(x - x0, x1 - x) / 60, h = Math.min(1, edge) * (3 + r() * 4);
      s += 'L' + x + ' ' + f1(HZ - h) + ' ';
    }
    return '<path d="' + s + 'L' + x1 + ' ' + HZ + ' Z"/>';
  }
  function glitterTile(seed) {   // sun/moon path on the water, wider toward the viewer
    var c = document.createElement('canvas'), x = c.getContext('2d'), r = seeded(seed), H = 1080 - HZ;
    c.width = 300; c.height = H;
    for (var y = 2; y < H; y += 3 + y / 40) {
      var t = y / H, spread = 10 + t * 110, n = 1 + Math.round(t * 3);
      for (var i = 0; i < n; i++) {
        var px = 150 + (r() - .5) * 2 * spread * Math.sqrt(r()), w = 3 + t * 18 * r();
        x.fillStyle = 'rgba(255,255,255,' + (.18 + r() * .4).toFixed(2) + ')';
        x.fillRect(px - w / 2, y, w, 1 + t);
      }
    }
    return 'url(' + c.toDataURL() + ')';
  }

  function init() {
    var rnd = seeded(7), k;
    // Stars: baked into the sky's own background (a separate full-screen layer
    // costs ~6ms/frame on this TV), plus just a few slow twinkling ones.
    var cv = document.createElement('canvas'), cx = cv.getContext('2d'), tw = '';
    cv.width = 1920; cv.height = HZ;
    for (var i = 0; i < 380; i++) {
      cx.fillStyle = 'rgba(255,255,255,' + (rnd() * .7 + .25).toFixed(2) + ')';
      cx.beginPath(); cx.arc(rnd() * 1920, Math.pow(rnd(), 1.4) * (HZ - 40), rnd() * 1.3 + .3, 0, 6.283); cx.fill();
    }
    starCanvas = cv;
    [[212, 96], [1384, 64], [1630, 286], [598, 318]].forEach(function (p, j) {
      tw += '<i class="tw" style="left:' + p[0] + 'px;top:' + p[1] + 'px;animation-duration:' + (7 + j * 1.3).toFixed(1) + 's;animation-delay:-' + (j * 2.1).toFixed(1) + 's"></i>';
    });
    $('stars').insertAdjacentHTML('beforeend', tw);
    var r = seeded(5), L = lighthouse();
    // One big live oak owns the left side; two smaller ones flank the lighthouse.
    var oakA = liveOak(230, 742, 1.45, 17, [['sweep', -1, 300, 34], [-162, 250, 34, 2], [-134, 175, 32, 2], [-106, 135, 30, 2], [-78, 140, 30, 2], [-48, 215, 30, 2], ['sweep', 1, 290, 32]]);
    var oakC = liveOak(1560, 718, .78, 41, [['sweep', -1, 250, 32], [-160, 230, 32, 2], [-132, 170, 30, 2], [-104, 130, 28, 2], [-78, 125, 28, 2], [-52, 140, 26, 2]]);
    function bankY(x) { return x < 200 ? 730 + x * .01 : x < 330 ? 732 + (x - 200) * .1 : 745 + (x - 330) * .5; }
    // The land is split into three tight layers (left bank, horizon strip, right point)
    // instead of one wide one: empty sky in a layer still costs GPU fill on this TV.
    function piece(x, y, w, h, inner) {
      return '<div style="position:absolute;left:' + x + 'px;top:' + y + 'px;width:' + w + 'px;height:' + h + 'px;overflow:hidden">' +
        '<svg width="' + w + '" height="' + h + '" viewBox="' + x + ' ' + y + ' ' + w + ' ' + h + '">' + inner + '</svg></div>';
    }
    $('land').innerHTML =
      piece(900, 580, 740, 70, '<g id="gFar">' + island(1420, 1610, r) + bridge(1010, 1380, 1200) + boat(975) + '</g>' +
        '<circle id="boatLight" cx="975" cy="' + (HZ - 31) + '" r="2.2" fill="#ffd9a0"/>') +
      piece(0, 240, 940, 660, '<g id="gMoss">' + oakA.moss + '</g>' +
        '<g id="gNear">' + pier() + '<path d="M0 726 L200 732 L330 745 L392 774 Q380 800 300 822 Q160 852 0 872 Z"/>' + marsh(0, 392, bankY, r) + oakA.tree + '</g>') +
      piece(1240, 440, 680, 380, '<g id="gMid">' + L.land + L.dark + '</g><g id="gTower">' + L.tower + '</g><g id="gLamp">' + L.lamp + '</g>' +
        '<g id="gMoss2">' + oakC.moss + '</g><g id="gOak2">' + oakC.tree + '</g>');
    G = { far: $('gFar'), mid: $('gMid'), moss: $('gMoss'), moss2: $('gMoss2'), oak2: $('gOak2'), tower: $('gTower'), lamp: $('gLamp'), near: $('gNear'), boat: $('boatLight') };
    var gl = $('glit').children;
    gl[0].style.backgroundImage = glitterTile(11);
    gl[1].style.backgroundImage = glitterTile(23);
    // Lighthouse beam wedge, pre-drawn (clip-path would repaint every frame).
    var bc = document.createElement('canvas'), bx = bc.getContext('2d');
    bc.width = 550; bc.height = 60;
    var bg = bx.createLinearGradient(0, 0, 550, 0);
    bg.addColorStop(0, 'rgba(255,236,190,.42)'); bg.addColorStop(.45, 'rgba(255,236,190,.12)'); bg.addColorStop(1, 'rgba(255,236,190,0)');
    bx.fillStyle = bg; bx.beginPath(); bx.moveTo(0, 27.6); bx.lineTo(550, 0); bx.lineTo(550, 60); bx.lineTo(0, 32.4); bx.closePath(); bx.fill();
    $('beam').style.backgroundImage = 'url(' + bc.toDataURL() + ')';
    var drops = $('rain').children;
    drops[0].style.backgroundImage = rainTile(300, 22, 44, .34, 9);   // one layer: a second costs ~8ms/frame
  }
  function rainTile(size, n, len, alpha, seed) {
    var c = document.createElement('canvas'), x = c.getContext('2d'), r = seeded(seed);
    c.width = c.height = size; x.lineCap = 'round';
    for (var i = 0; i < n; i++) {
      var px = r() * size, py = r() * size, l = len * (.6 + r() * .8);
      x.strokeStyle = 'rgba(215,225,255,' + (alpha * (.5 + r() * .5)).toFixed(2) + ')';
      x.lineWidth = .8 + r() * 1;
      for (var k = 0; k < 2; k++) {
        for (var m = -1; m <= 1; m++) { x.beginPath(); x.moveTo(px + m * size, py - k * size); x.lineTo(px + m * size - l * .16, py - k * size + l); x.stroke(); }
      }
    }
    return 'url(' + c.toDataURL() + ')';
  }

  function buildClouds(n) {
    if (n === cloudCount) return;
    cloudCount = n;
    var r = seeded(31), html = '';
    for (var i = 0; i < n; i++) {
      var w = 650 + r() * 750, top = 40 + r() * 400, dur = 150 + r() * 130;
      html += '<div class="cloud" style="top:' + top.toFixed(0) + 'px;width:' + w.toFixed(0) + 'px;height:' + (w * (.16 + r() * .08)).toFixed(0) +
        'px;animation-duration:' + dur.toFixed(0) + 's;animation-delay:-' + (r() * dur).toFixed(0) + 's"></div>';
    }
    $('clouds').innerHTML = html;
    cloudEls = $('clouds').children;
  }
  function setRain(level, still) {
    if (level === rainLevel) return;
    rainLevel = level;
    var rain = $('rain'), d = rain.children;
    rain.style.display = level ? 'block' : 'none';
    rain.className = still ? 'still' : '';
    d[0].style.opacity = [0, .45, .72, .95][level];
  }

  function show1(id, on) { $(id).style.display = on ? 'block' : 'none'; }

  // hour: local decimal hours. w: weather (see shell.js) or null.
  function render(hour, w, opts) {
    opts = opts || {};
    var sr = w && w.sunrise ? w.sunrise : 6.5, ss = w && w.sunset ? w.sunset : 18;
    var kind = (w && WX[w.kind]) ? w.kind : 'clear', p = WX[kind];
    var cover = Math.max(p.cover, w && w.cloud != null && (kind === 'clear' || kind === 'partly') ? w.cloud / 100 * .8 : 0);
    var rain = p.rain ? clamp(p.rain + (w && w.heavy ? 1 : 0), 1, 3) : 0;

    var H = skyHour(hour, sr, ss), k = 0;
    while (KEY[k + 1][0] <= H) k++;
    var A = KEY[k], B = KEY[k + 1], t = (H - A[0]) / (B[0] - A[0]);
    function lerp(i) { return mix(hex(A[i]), hex(B[i]), t); }
    function wx(c) {   // weather: wash colours toward a cool grey and dim them
      var Lm = .3 * c[0] + .59 * c[1] + .11 * c[2];
      return mix(c, [Lm * .94, Lm * .98, Math.min(255, Lm * 1.06)], p.grey).map(function (v) { return Math.round(v * (1 - p.dim)); });
    }
    var zen = wx(lerp(1)), mid = wx(lerp(2)), hor = wx(lerp(3)), tint = wx(lerp(4));
    var dark = A[5] + (B[5] - A[5]) * t, night = dark > .6;

    var so = Math.max(0, dark - .2) / .8 * (1 - cover), sa = Math.round(so * 10) / 10;
    if (sa !== starAlpha) {   // re-bake the star image only when its brightness step changes
      starAlpha = sa;
      if (sa > 0) {
        var c2 = document.createElement('canvas'); c2.width = 1920; c2.height = HZ;
        var x2 = c2.getContext('2d'); x2.globalAlpha = sa; x2.drawImage(starCanvas, 0, 0);
        starUrl = 'url(' + c2.toDataURL() + '),';
      } else starUrl = '';
    }
    $('sky').style.background = starUrl + 'linear-gradient(to bottom,' + css(zen) + ' 0%,' + css(mid) + ' 55%,' + css(hor) + ' 100%)';
    // The Gulf mirrors the sky: horizon colour at the far edge, deeper toward the viewer.
    $('water').style.background = 'linear-gradient(to bottom,' + css(mix(hor, [0, 0, 0], .18)) + ' 0%,' + css(mix(mid, [0, 0, 0], .45)) + ' 35%,' + css(mix(zen, [0, 0, 0], .55)) + ' 100%)';
    $('stars').style.opacity = so.toFixed(2);
    $('stars').style.display = so > .02 ? 'block' : 'none';   // no hidden work by day
    $('birds').style.display = !night && rain === 0 ? 'block' : 'none';

    // Sun by day, moon by night, rising out of the east (left) and setting west (right).
    var day = hour >= sr && hour < ss;
    var f = day ? (hour - sr) / (ss - sr) : ((hour - ss + 24) % 24) / (24 - (ss - sr));
    var elev = Math.sin(f * Math.PI), ox = 160 + f * 1600, oy = HZ - 50 - elev * 470;
    if (Math.abs(ox - 960) < 470 && oy < 470) ox = ox < 960 ? 490 : 1430;   // keep clear of the clock
    var orb = $('orb'), show = clamp(1 - Math.max(0, cover - .3) * 1.1, .2, 1);
    orb.className = day ? 'sun' : 'moon';
    orb.style.transform = 'translate3d(' + ox.toFixed(0) + 'px,' + oy.toFixed(0) + 'px,0)';
    orb.style.opacity = show.toFixed(2);
    $('oglow').style.background = day
      ? 'radial-gradient(closest-side,rgba(255,236,190,.65),rgba(255,200,120,0))'
      : 'radial-gradient(closest-side,rgba(190,210,255,.28),rgba(190,210,255,0))';
    if (!day) {
      var ph = Math.round(moonPhase(new Date()) * 200) / 200;
      if (ph !== moonDrawn) { moonDrawn = ph; $('disc').style.backgroundImage = moonImage(ph); }
    }
    // Glitter path under the sun/moon: strongest when it is low over the water.
    var gx = ox + 60, gs = show * (day ? .25 + .5 * (1 - elev) : .45) * (oy < HZ ? 1 : 0) * (1 - cover * .7);
    var glit = $('glit');
    glit.style.transform = 'translate3d(' + (gx - 150).toFixed(0) + 'px,0,0)';
    glit.style.opacity = gs.toFixed(2);
    var gc = day ? (elev < .35 ? '255,190,120' : '255,240,210') : '205,218,255';
    $('gcol').style.transform = 'translate3d(' + (gx - 180).toFixed(0) + 'px,0,0)';
    $('gcol').style.opacity = (gs * 1.4).toFixed(2);
    $('gcol').style.background = 'radial-gradient(closest-side,rgba(' + gc + ',.45),rgba(' + gc + ',0))';

    // Clouds and the overcast deck.
    buildClouds(Math.round(2 + cover * 6));
    var cc = mix(hor, night ? [120, 130, 160] : [255, 255, 255], .45), ca = (night ? .1 : .24) + cover * (night ? .12 : .3);
    if (p.dim > .2) cc = mix(cc, [70, 76, 90], .5);
    var cbg = 'radial-gradient(closest-side,' + css(cc, ca.toFixed(2)) + ',' + css(cc, 0) + ')';
    for (var i = 0; i < cloudEls.length; i++) cloudEls[i].style.background = cbg;
    var dc = mix(mix(zen, mid, .5), [110, 116, 130], .35);
    $('deck').style.background = 'linear-gradient(to bottom,' + css(dc, (.95 * p.deck).toFixed(2)) + ' 0,' + css(dc, (.55 * p.deck).toFixed(2)) + ' 45%,' + css(dc, 0) + ' 80%)';

    // Silhouettes: farther things fade into the horizon haze; fog pushes them further.
    var fogK = p.fog * .5;
    function depth(d) { return css(mix(tint, hor, d + (1 - d) * fogK)); }
    G.far.setAttribute('fill', depth(.62)); G.far.setAttribute('stroke', depth(.62));
    G.mid.setAttribute('fill', depth(.3));
    G.oak2.setAttribute('fill', depth(.16)); G.oak2.setAttribute('stroke', depth(.16));
    G.moss.setAttribute('fill', depth(.34)); G.moss2.setAttribute('fill', depth(.4));
    G.near.setAttribute('fill', depth(.05)); G.near.setAttribute('stroke', depth(.05));
    // The lighthouse is white: it reads white by day and goes to silhouette at night.
    G.tower.setAttribute('fill', css(mix(mix(tint, hor, .3), [236, 238, 242], clamp((1 - dark) * .75 - p.grey * .3, 0, .75))));
    G.lamp.setAttribute('fill', night ? '#ffe7a6' : depth(.3));
    G.boat.style.opacity = night ? 1 : 0;
    $('beam').style.display = night ? 'block' : 'none';
    $('lampglow').style.display = night ? 'block' : 'none';

    var fc = mix(hor, [255, 255, 255], .3), fb = 'radial-gradient(closest-side,' + css(fc, .55) + ',' + css(fc, 0) + ')';
    // Layers that show nothing are switched off: an invisible composited layer still eats
    // GPU memory, and when it runs out this TV drops tiles (parts of the screen go blank).
    show1('fog', p.fog > 0); show1('deck', p.deck > 0); show1('flash', kind === 'storm');
    show1('glit', gs > .02); show1('gcol', gs > .02);
    $('fog').style.opacity = p.fog;
    $('fog').children[0].style.background = fb;
    $('fog').children[1].style.background = fb;

    setRain(rain, opts.still);
    document.body.className = (rain ? 'wet' : '') + (kind === 'storm' ? ' storm' : '');
  }

  window.Sky = { init: init, render: render };
})();
