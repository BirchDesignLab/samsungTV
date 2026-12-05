// Local media browser + player. ES5 only (Chromium 63).
// Lists folders/videos from the PC helper: GET <brain>/api/media?path=..., plays
// <brain>/stream/<path> in a <video> element (the helper supports Range, so
// seeking works). Whether a file plays depends on the TV's built-in decoders:
// MP4/H.264/AAC is the safe format.
// Remote in the list: Up/Down move, OK open or play, Back = up a folder / Home.
// Remote while playing: OK or Play/Pause toggles, Left/Right seek 10 s
// (hold = repeats), Up/Down seek 1 min, Back = stop.
(function () {
  'use strict';
  var CFG = window.SHELL_CONFIG || {};
  var served = location.host !== '127.0.0.1:8081' && /^http/.test(location.protocol);
  var BRAIN = (served ? '' : (CFG.brain || 'http://192.168.1.88:8787'));   // preview: same server
  var ROWS = 10;
  var path = '', items = [], sel = 0, top = 0, playing = false, osdTimer = 0, stack = [];
  var v = document.getElementById('v');
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function enc(p) { return p.split('/').map(encodeURIComponent).join('/'); }
  function size(n) { return n > 1073741824 ? (n / 1073741824).toFixed(1) + ' GB' : Math.round(n / 1048576) + ' MB'; }
  function clock(s) { s = Math.floor(s || 0); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60; return (h ? h + ':' + (m < 10 ? '0' : '') : '') + m + ':' + (x < 10 ? '0' : '') + x; }
  function msg(t) { $('msg').innerHTML = t; $('msg').style.display = t ? 'block' : 'none'; }

  function load(p, keep) {
    msg('Loading…');
    var x = new XMLHttpRequest();
    x.open('GET', BRAIN + '/api/media?path=' + encodeURIComponent(p));
    x.timeout = 8000;
    x.onload = function () {
      var d = null; try { d = JSON.parse(x.responseText); } catch (e) {}
      if (!d || d.error) return msg('Folder not found.');
      path = d.path; items = [];
      d.dirs.forEach(function (n) { items.push({ dir: true, name: n }); });
      d.files.forEach(function (f) { items.push({ name: f.name, size: f.size }); });
      sel = keep || 0; top = 0;
      msg(items.length ? '' : 'No videos in this folder.');
      draw();
    };
    x.onerror = x.ontimeout = function () {
      items = []; draw();
      msg('Can’t reach the PC helper at ' + esc(BRAIN || location.host) + '.<br>On the PC run: python brain\\server.py --host 192.168.1.88 --media &lt;folder&gt;');
    };
    x.send();
  }
  function draw() {
    if (sel < top) top = sel;
    if (sel >= top + ROWS) top = sel - ROWS + 1;
    var s = '', i;
    for (i = top; i < items.length && i < top + ROWS; i++) {
      s += '<div class="it' + (i === sel ? ' on' : '') + '">' + (items[i].dir ? '▸ ' : '') + esc(items[i].name) +
        (items[i].dir ? '' : '<small>' + size(items[i].size) + '</small>') + '</div>';
    }
    $('list').innerHTML = s;
    $('head').innerHTML = 'Media' + (path ? ' &nbsp;/&nbsp; ' + esc(path.split('/').join(' / ')) : '');
  }

  function osd() {
    $('title').innerHTML = esc(items[sel] ? items[sel].name : '');
    $('time').innerHTML = clock(v.currentTime) + ' / ' + clock(v.duration) + (v.paused ? ' &nbsp;❚❚' : '');
    $('fill').style.width = (v.duration ? v.currentTime / v.duration * 100 : 0) + '%';
    $('osd').style.display = 'block';
    clearTimeout(osdTimer);
    if (!v.paused) osdTimer = setTimeout(function () { $('osd').style.display = 'none'; }, 4000);
  }
  function play(it) {
    playing = true;
    $('player').style.display = 'block';
    v.src = BRAIN + '/stream/' + enc((path ? path + '/' : '') + it.name);
    v.play();
    osd();
  }
  function stop() {
    playing = false;
    v.pause(); v.removeAttribute('src'); v.load();
    $('player').style.display = 'none';
    msg('');
  }
  v.addEventListener('error', function () { stop(); msg('This TV can’t play that file (unsupported format). MP4 / H.264 is the safe choice.'); });
  v.addEventListener('ended', stop);
  function seek(d) { if (v.duration) { v.currentTime = Math.max(0, Math.min(v.duration - 1, v.currentTime + d)); osd(); } }

  // Media keys must be registered on the TV; harmless elsewhere.
  try { ['MediaPlayPause', 'MediaPlay', 'MediaPause', 'MediaStop', 'MediaFastForward', 'MediaRewind'].forEach(function (k) { tizen.tvinputdevice.registerKey(k); }); } catch (e) {}

  document.addEventListener('keydown', function (e) {
    var k = e.keyCode, back = k === 10009 || k === 27 || k === 8;
    if (playing) {
      if (back || k === 413) stop();
      else if (k === 13 || k === 10252 || k === 415 || k === 19) { if (v.paused) v.play(); else v.pause(); osd(); }
      else if (k === 37 || k === 412) seek(-10);
      else if (k === 39 || k === 417) seek(10);
      else if (k === 38) seek(60);
      else if (k === 40) seek(-60);
      else return;
      e.preventDefault();
      return;
    }
    if (k === 38) { if (sel > 0) sel--; draw(); }
    else if (k === 40) { if (sel < items.length - 1) sel++; draw(); }
    else if (k === 13 && items[sel]) {
      if (items[sel].dir) { stack.push(sel); load((path ? path + '/' : '') + items[sel].name); }
      else play(items[sel]);
    }
    else if (back) {
      if (path) load(path.split('/').slice(0, -1).join('/'), stack.pop());
      else location.href = '../index.html';
    }
    else return;
    e.preventDefault();
  });

  load('');
})();
