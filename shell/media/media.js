// ES5, Chromium 63. Keep one page of rows and one decoded preview on the TV.
(function () {
  'use strict';
  var cfg = window.SHELL_CONFIG, ROWS = 9, v = $('v'), frame = $('frame');
  var path = '', items = [], sel = 0, stack = [], pending, previewTimer, osdTimer;
  var playing = false, resumeAt = 0, lastSave = 0, marks = [];
  try { marks = JSON.parse(localStorage.getItem('media.resume')) || []; } catch (e) {}
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function relative(it) { return (path ? path + '/' : '') + it.name; }
  function encoded(it) { return relative(it).split('/').map(encodeURIComponent).join('/'); }
  function size(n) { return n > 1073741824 ? (n / 1073741824).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1048576)) + ' MB'; }
  function clock(s) {
    s = Math.floor(isFinite(s) ? s : 0);
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
    return (h ? h + ':' + (m < 10 ? '0' : '') : '') + m + ':' + (x < 10 ? '0' : '') + x;
  }
  function msg(t) { $('msg').textContent = t; $('msg').style.display = t ? 'block' : 'none'; }
  function mark(it) {
    for (var i = 0; i < marks.length; i++) if (marks[i].id === relative(it)) return marks[i].at;
    return 0;
  }
  function remember(finished) {
    if (!playing || !isFinite(v.duration) || !v.duration) return;
    var id = relative(items[sel]);
    marks = marks.filter(function (m) { return m.id !== id; });
    if (!finished && v.currentTime > 5 && v.currentTime < v.duration - 5) {
      marks.unshift({ id: id, at: Math.floor(v.currentTime) });
    }
    marks = marks.slice(0, 32);
    try { localStorage.setItem('media.resume', JSON.stringify(marks)); } catch (e) {}
    lastSave = Date.now();
  }
  function load(p, keep) {
    if (pending) pending.abort();
    clearTimeout(previewTimer);
    msg('Loading…');
    path = p; items = []; sel = 0; draw();
    var x = new XMLHttpRequest();
    pending = x;
    x.open('GET', cfg.base + '/api/media?path=' + encodeURIComponent(p));
    x.timeout = 10000;
    x.onload = function () {
      var d = null;
      if (x.status === 403) return msg('This library is private. Open Media on the configured TV.');
      try { d = JSON.parse(x.responseText); } catch (e) {}
      if (!d || d.error) return msg('Folder unavailable. Check the media mount on the Companion.');
      d.dirs.forEach(function (n) { items.push({ dir: true, name: n }); });
      items = items.concat(d.files);
      sel = Math.max(0, Math.min(keep || 0, items.length - 1));
      msg(items.length ? '' : 'This folder has no videos.');
      draw();
    };
    x.onerror = x.ontimeout = function () { msg('Can’t reach the Companion. Press OK to retry.'); };
    x.send();
  }
  function draw() {
    var top = Math.floor(sel / ROWS) * ROWS, html = '', i, it = items[sel];
    for (i = top; i < items.length && i < top + ROWS; i++) {
      var row = items[i];
      html += '<div class="it' + (i === sel ? ' on' : '') + '"><svg viewBox="0 0 24 24"><path d="' +
        (row.dir ? 'M2 4h8l2 3h10v13H2Z' : 'M5 3l15 9-15 9Z') + '"/></svg>' + esc(row.name) +
        '<small>' + (row.dir ? '›' : size(row.size)) + '</small></div>';
    }
    $('list').innerHTML = html;
    $('head').innerHTML = '<b>Media</b>' + (path ? '<i>/</i>' + path.split('/').slice(-3).map(esc).join('<i>/</i>') : '');
    $('position').textContent = it ? (sel + 1) + ' / ' + items.length : '';
    $('name').textContent = it ? it.name : 'Media library';
    $('detail').textContent = !it ? '' : it.dir ? 'Open folder' : it.name.split('.').pop().toUpperCase() + '  ·  ' +
      size(it.size) + (mark(it) ? '  ·  Resume at ' + clock(mark(it)) + '  ·  Play from start with ▶ Play' : '');
    clearTimeout(previewTimer);
    frame.style.display = 'none';
    frame.removeAttribute('src');
    if (it && !it.dir) previewTimer = setTimeout(function () { frame.src = cfg.base + '/preview/' + encoded(it); }, 350);
  }
  frame.onload = function () { if (!playing && frame.hasAttribute('src')) frame.style.display = 'block'; };
  function osd() {
    if (!playing) return;
    $('title').textContent = items[sel].name;
    $('time').textContent = (v.paused ? 'Ⅱ   ' : '') + clock(v.currentTime) + ' / ' + clock(v.duration);
    $('fill').style.width = (v.duration ? v.currentTime / v.duration * 100 : 0) + '%';
    $('osd').style.display = 'block';
    clearTimeout(osdTimer);
    if (!v.paused) osdTimer = setTimeout(function () { $('osd').style.display = 'none'; }, 4000);
  }
  function start() {
    var result = v.play();
    if (result && result.catch) result.catch(function (e) {
      if (playing && e.name !== 'AbortError') failed();
    });
  }
  function play(it, restart) {
    clearTimeout(previewTimer);
    playing = true; resumeAt = restart ? 0 : mark(it); lastSave = Date.now();
    $('player').style.display = 'block';
    v.src = cfg.base + '/stream/' + encoded(it);
    start(); osd();
  }
  function stop(finished) {
    if (!playing) return;
    remember(finished);
    playing = false;
    clearTimeout(osdTimer);
    v.pause(); v.removeAttribute('src'); v.load();
    $('player').style.display = 'none';
    msg(''); draw();
  }
  function failed() {
    if (!playing) return;
    stop(false);
    msg('Playback failed. Check the connection or try an MP4 with H.264 video and AAC audio.');
  }
  v.addEventListener('error', failed);
  v.addEventListener('ended', function () { stop(true); });
  v.addEventListener('loadedmetadata', function () {
    if (resumeAt && resumeAt < v.duration - 5) v.currentTime = resumeAt;
    osd();
  });
  v.addEventListener('playing', osd);
  v.addEventListener('timeupdate', function () {
    if (playing && Date.now() - lastSave > 15000) remember(false);
    if (playing && $('osd').style.display === 'block') {
      $('time').textContent = (v.paused ? 'Ⅱ   ' : '') + clock(v.currentTime) + ' / ' + clock(v.duration);
      $('fill').style.width = (v.duration ? v.currentTime / v.duration * 100 : 0) + '%';
    }
  });
  document.addEventListener('visibilitychange', function () { if (document.hidden && playing) { v.pause(); remember(false); osd(); } });
  function seek(d) { if (v.duration) { v.currentTime = Math.max(0, Math.min(v.duration - 0.1, v.currentTime + d)); osd(); } }
  try { ['MediaPlayPause', 'MediaPlay', 'MediaPause', 'MediaStop', 'MediaFastForward', 'MediaRewind'].forEach(function (k) { tizen.tvinputdevice.registerKey(k); }); } catch (e) {}
  document.addEventListener('keydown', function (e) {
    var k = e.keyCode, back = k === 10009 || k === 27 || k === 8;
    if (playing) {
      if (back || k === 413) stop(false);
      else if (k === 13 || k === 10252 || k === 415 || k === 19) {
        if (k === 415 || (v.paused && k !== 19)) start(); else v.pause();
        osd();
      } else if (k === 37 || k === 412) seek(-10);
      else if (k === 39 || k === 417) seek(10);
      else if (k === 38) seek(60);
      else if (k === 40) seek(-60);
      else return;
    } else if (back) {
      if (path) load(path.split('/').slice(0, -1).join('/'), stack.pop());
      else cfg.navigate('../index.html');
    } else if (k === 13 || k === 415) {
      if (!items[sel]) load(path);
      else if (items[sel].dir) { stack.push(sel); load(relative(items[sel])); }
      else play(items[sel], k === 415);
    } else if (k >= 37 && k <= 40 && items.length) {
      sel = Math.max(0, Math.min(items.length - 1, sel + ({37:-ROWS,38:-1,39:ROWS,40:1})[k]));
      msg(''); draw();
    } else return;
    e.preventDefault();
  });
  load('');
  cfg.appReady = true;
})();
