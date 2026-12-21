// Runs on the usual commit-pinned Home URL. A Local visit keeps this small
// shell in charge of TizenBrew and lets the Companion render in its own origin.
// No additional CDN module, local code evaluation or user-supplied URLs.
(function (cfg) {
  'use strict';
  var key = 'home.source', brew = location.origin === 'http://127.0.0.1:8081';
  var frame = null, timer, live = false, loadRepo, handle;
  function preference() {
    try { return localStorage.getItem(key) === 'local'; } catch (e) { return false; }
  }
  function choose(local) {
    if (cfg.toHost) { cfg.toHost('source', local); return; }
    if (!brew) return;
    try { localStorage.setItem(key, local ? 'local' : 'github'); }
    catch (e) { handle('error', 'Could not save Home source'); return; }
    // Re-enter this same published revision without another commit lookup.
    location.replace('index.html');
  }
  function send(action, value) {
    if (!frame) return;
    frame.contentWindow.postMessage({ home: action, value: value }, cfg.brain);
  }
  function waitForScreen() {
    live = false;
    timer = setTimeout(fallback, 5500);
  }
  function fallback() {
    if (!frame) return;
    clearTimeout(timer);
    live = false;
    frame.parentNode.removeChild(frame);
    frame = null;
    document.getElementById('localStatus').style.display = 'none';
    // Keep the preference for next launch. No reload loop or dependency on DNS health.
    loadRepo();
    handle('error', 'Local Home unavailable. Using GitHub for this visit.');
  }
  function receive(e) {
    if (!frame || e.source !== frame.contentWindow || e.origin !== cfg.brain || !e.data) return;
    var action = e.data.home, value = e.data.value;
    if (action === 'ready') {
      live = true;
      clearTimeout(timer);
      document.getElementById('localStatus').style.display = 'none';
      frame.style.visibility = 'visible';
      frame.focus();
    } else if (live && action === 'navigating') waitForScreen();
    else if (live && action === 'source' && typeof value === 'boolean') choose(value);
    else if (live && (action === 'open' || action === 'autolaunch')) handle(action, value);
  }
  function start(repo, command) {
    loadRepo = repo;
    handle = command;
    if (!brew || !preference()) { repo(); return; }
    // The local site must serve the new Home, not merely answer a health check.
    document.getElementById('localStatus').style.display = 'block';
    window.addEventListener('message', receive);
    frame = document.createElement('iframe');
    frame.id = 'localHome';
    frame.title = 'Local Home';
    frame.style.visibility = 'hidden';
    frame.setAttribute('allowfullscreen', '');
    waitForScreen();
    frame.onload = function () {
      if (!frame) return;
      // For browser-driven navigations without an advance notice.
      if (live) waitForScreen();
      send('hello');
    };
    frame.src = cfg.brain + '/index.html';
    document.body.appendChild(frame);
  }
  window.HomeSource = {
    start: start, choose: choose, send: send,
    hosting: function () { return !!frame; },
    enabled: function () { return brew || !!cfg.toHost; },
    preferred: function () { return !!cfg.toHost || (brew && preference()); }
  };
})(window.SHELL_CONFIG);
