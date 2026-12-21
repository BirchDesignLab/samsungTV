// Settings for the home shell. Plain ES5: the TV's engine is Chromium 63.
window.SHELL_CONFIG = {
  // Companion on the LAN. A browser preview defaults to the serving host.
  brain: 'http://192.168.1.90:8787',

  // Every app the shell knows how to open. id = Samsung store ID (what the LAN
  // API launches), tizenIds = what an app on the TV launches, tried in order. rgb = glow colour on the dock.
  // Source: backup/2026-11-16/sdb-applist.txt and apps-installed.json.
  apps: [
    { id: 'tvplus', name: 'Samsung TV Plus', short: 'TV Plus', icon: 'icons/tvplus.svg', rgb: '123,92,255',
      tizenIds: ['org.tizen.tv-viewer'] },   // the live-TV viewer; the two tvplus ids accept a launch but show nothing (tested 2026-12-05)
    // brew = inside TizenBrew, open this module instead (TizenTube: YouTube without ads); the stock app is the fallback.
    { id: '111299001912', name: 'YouTube', rgb: '255,31,61', icon: 'icons/111299001912.png', tizenIds: ['9Ur5IzDKqV.TizenYouTube'], brew: 'npm/@foxreis/tizentube' },
    { id: '3201512006785', name: 'Prime Video', rgb: '26,140,255', icon: 'icons/3201512006785.png', tizenIds: ['evKhCgZelL.AmazonIgnitionLauncher2'] },
    { id: '3201907018807', name: 'Netflix', rgb: '229,9,20', icon: 'icons/3201907018807.png', tizenIds: ['org.tizen.netflix-app'] },
    { id: '3201606009684', name: 'Spotify', rgb: '30,215,96', icon: 'icons/3201606009684.png', tizenIds: ['rJeHak5zRg.Spotify'] },
    { id: 'org.tizen.browser', name: 'Internet', rgb: '95,123,247', icon: 'icons/org.tizen.browser.png', tizenIds: ['org.tizen.browser'] },
    // Our own screens: `page` is opened in place (Back returns here).
    { id: 'page:weather', name: 'Weather', rgb: '90,170,255', icon: 'icons/weather.svg', page: 'weather/index.html' },
    { id: 'page:media', name: 'Media', rgb: '255,140,80', icon: 'icons/media.svg', page: 'media/index.html' },
    { id: 'page:asks', name: 'Asks', rgb: '255,90,31', icon: 'icons/asks.svg', page: 'asks/index.html' }
    // Dropped 2026-11-16 (owner no longer uses them). To bring one back, add its line here and
    // copy its icon from backup/2026-11-16/icons/:
    //   HBO Max  3202301029760  5b8c3eb16b.BeamCTVDev
    //   Rumble   3202305030991  909RO3Uxsp.Rumble
  ],

  // Shown on first run, in this order. After that the on-screen editor
  // (the + tile) owns the list; it is remembered on the TV.
  defaultApps: ['tvplus', '111299001912', '3201512006785', '3201907018807', '3201606009684', 'page:weather', 'page:media', 'page:asks']
};

// All four screens must talk to the same Companion and default TV. Keep
// browser preview overrides across navigation. Never put a location here.
(function (cfg) {
  var preview = /^https?:$/.test(location.protocol) && location.host !== '127.0.0.1:8081' &&
    !(window.tizen && window.tizen.application);
  var origin = /[?&]brain=([^&]+)/.exec(location.search);
  var device = /[?&]device=([a-zA-Z0-9_-]+)/.exec(location.search);
  cfg.base = preview ? (origin ? decodeURIComponent(origin[1]).replace(/\/$/, '') : '') : cfg.brain;
  cfg.device = device ? device[1] : '';
  cfg.params = (preview && origin ? '?brain=' + encodeURIComponent(cfg.base) : '') +
    (device ? (preview && origin ? '&' : '?') + 'device=' + cfg.device : '');
  cfg.summary = function (slug) { return cfg.base + '/api/summary' + (slug ? '?device=' + encodeURIComponent(slug) : ''); };
  cfg.navigate = function (page) {
    // The laptop can stop responding before the next document even arrives.
    if (cfg.toHost) cfg.toHost('navigating');
    location.href = page + cfg.params;
  };

  // Local Home runs inside the published TizenBrew page. Only its loopback
  // parent may forward input. A normal LAN browser remains a plain preview.
  var brew = 'http://127.0.0.1:8081';
  if (window.parent !== window && location.origin === cfg.brain) {
    window.addEventListener('message', function (e) {
      if (e.source !== window.parent || e.origin !== brew || !e.data) return;
      if (e.data.home === 'hello') {
        cfg.toHost = function (action, value) {
          window.parent.postMessage({ home: action, value: value }, brew);
        };
        // Markup alone doesn't prove the new screen can handle Back.
        if (cfg.localReady) cfg.localReady();
        else if (cfg.appReady) cfg.toHost('ready');
      } else if (cfg.toHost && e.data.home === 'key') {
        var event = document.createEvent('Event');
        event.initEvent('keydown', true, true);
        Object.defineProperty(event, 'keyCode', { value: e.data.value });
        document.dispatchEvent(event);
      } else if (cfg.toHost && e.data.home === 'notice' && cfg.notice) {
        cfg.notice(e.data.value);
      }
    });
  }
  var screen = document.querySelector('[data-tv-screen]');
  if (screen) {
    function resize() {
      var scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
      screen.style.transformOrigin = '0 0';
      screen.style.transform = 'translate(' + (window.innerWidth / 2 - 960 * scale) + 'px,' +
        (window.innerHeight / 2 - 540 * scale) + 'px) scale(' + scale + ')';
    }
    window.addEventListener('resize', resize);
    resize();
  }
})(window.SHELL_CONFIG);
