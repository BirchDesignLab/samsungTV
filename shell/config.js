// Settings for the home shell. Plain ES5: the TV's engine is Chromium 63.
window.SHELL_CONFIG = {
  // Where the helper ("brain") lives on the LAN: the always-on Linux machine
  // (scripts/linux/install-brain.sh). Only used on the TV; in a browser the
  // shell talks to whatever served it.
  brain: 'http://192.168.1.90:8787',

  // Weather for the sky comes straight from Open-Meteo (free, no key), so it
  // works even when the PC is off. Only these coordinates are sent.
  // Placeholder (New Orleans, not the real place). The real location lives in config.local.js,
  // which is not in git and is loaded right after this file:
  //   window.SHELL_CONFIG.location = { name: 'Town, ST', lat: 0.0, lon: 0.0 };
  location: { name: 'New Orleans, LA', lat: 29.9511, lon: -90.0715 },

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
