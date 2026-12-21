# Home and Companion

Home targets Tizen 5.0 at 1920 × 1080. All TV scripts are ES5. The Linux Companion runs alongside AdGuard Home and serves the same shell at `http://<companion>:8787/` for development.

## Switch Home between GitHub and Local

Once this version is published and the Companion serves a compatible build, open Home in TizenBrew. From the dock, press **Up twice**. Choose **GitHub** with Left or **Local** with Right. Press **OK** to load the selection. Back or Down cancels the choice. Down on the dock still controls autolaunch.

* **GitHub** is the default. The published Home module uses the revision selected by `boot.html`.
* **Local** keeps that module open and displays the configured Companion's Home in a full-screen frame. The published module handles TizenBrew, remote forwarding and native app launches.
* The TV stores the preference. Dock and playback settings belong to their respective web origins. Choose GitHub to stay on the published UI. An ordinary web preview has no source selector.

Local has **5.5 seconds** to open Home, open Weather, Media or Asks, or return to Home. Home checks that the panorama, layout and source picker loaded. The apps confirm their remote controls are ready. If the laptop stops responding during a transition or a screen fails to start, the GitHub dock opens for this visit. The next launch retries Local.

TizenBrew still needs to load the published module. If its source picker fails to load, the GitHub dock works without it. Reopen Home to retry the picker. Weather, media and DNS data still require the Companion. Switching sources leaves DNS and the power-on watcher unchanged.

Local reads the version **served by the laptop**. To try a new build, update the runtime files and rebuild the existing Companion service with the same environment and mounts. Reopen Home or select Local again. Editing the Windows checkout alone has no effect. Changes to the published loader or the list of native apps handled by the outer module need a new release.

## Private setup on Linux

Keep the data directory outside the repository. With the default Docker mount, `~/tv-analytics` on the host appears at `/data` in the container. Keep the directory owner and the container UID/GID in sync.

* Set the TV address and label in `devices.json`. The optional `watch` field belongs only on a Samsung that should open TizenBrew on power-up. Give each TV a stable LAN address. The following addresses are examples.
* Create `local.json` with permissions `0600`. Use numbers for coordinates. A nearby town center is sufficient for most forecasts. Use a separate `marine` point for a bay or beach. Omitting it selects the preferred sea cell at the forecast location. An optional four-character `radar` station overrides the NWS point lookup.
* Never commit the data directory, pairing token, real location, DNS history, media or environment file. The old `shell/config.local.js` is ignored and unused.

Example `devices.json`

```json
{
  "samsung": {"client": "192.0.2.10", "label": "Samsung", "watch": "xvvl3S1bvH.TizenBrewStandalone"},
  "bravia": {"client": "192.0.2.11", "label": "Sony Bravia"}
}
```

Example `local.json` with public sample points. Replace the points on the Linux machine.

```json
{
  "location": {"lat": 29.9511, "lon": -90.0715},
  "marine": {"lat": 29.0, "lon": -89.4}
}
```

Home does not silently substitute a sample city when configuration is missing. The server reads this file on request and invalidates its weather cache on a change. Home keeps a location-free forecast for up to three hours during outages. Weather refreshes the forecast every ten minutes and checks alerts every five. The Companion caches each map for five minutes. Weather loads the selected image on demand and releases the previous one when switching views.

Only Linux sends the selected coordinates to [Open-Meteo](https://open-meteo.com/en/docs) and the [National Weather Service](https://www.weather.gov/documentation/services-web-api). The LAN API returns selected weather fields and alert event names. The maps can reveal the surrounding area. Keep them out of public screenshots.

## Explore Weather

Left and Right change pages. Back returns to Home from any standard view. In the browser, Enter acts as OK and Escape acts as Back.

| Page | Up and Down | OK |
|---|---|---|
| Now | Move through the week. Today shows the next 12 hours. Each later day shows the daily high and a full day of hourly temperatures and precipitation chances. | Return to today |
| Radar | Switch between the local NWS radar loop and the lower Mississippi Valley loop | Enlarge or shrink the map. Back also closes the enlarged view. |
| Tropics | Switch between the 7-day and 2-day Atlantic formation outlooks | Enlarge or shrink the map |
| Marine | Move along the next 24 hours. The sky, waves, water temperature, wind, gusts and solar times follow the selected hour. | Return to the current hour |

The [marine model](https://open-meteo.com/en/docs/marine-weather-api) estimates sea level in feet relative to mean sea level. Highs and lows mark changes in direction in the hourly samples. Use a nearby offshore point in the same time zone as the forecast. Missing readings appear as dashes. This display is unsuitable for navigation. The coastal scene is an illustration.

In a browser you can click a tab, day, map option or point on the tide chart. Open `/weather/index.html?p=3` for Marine. Add `&still=1` to freeze motion.

## Docker and media

On the TV, **Media** asks the Companion to open the installed Jellyfin app. Both Home sources use the same tile and keep its position in the dock. The Companion checks the configured media TV and launches a fixed app ID. Jellyfin handles sign-in and playback. Home needs no Jellyfin credentials.

The built-in library opens if the TV has no Jellyfin client, the launch fails, or the Companion predates this shortcut. Browser previews always use the built-in library. Once Jellyfin opens, any playback error belongs to that session. Home cannot detect a codec error inside another app.

The [optional Jellyfin TV build](../scripts/tv/jellyfin/) adds **Rotate video** to playback settings. Corrections stay on that TV for the selected video and viewer. Portrait clips keep their original orientation by default.

Set `COMPANION_DATA`, `MEDIA_DIR`, `MEDIA_DEVICE`, `UID` and `GID` in the ignored `companion/.env` on the laptop. Quotes work for paths with spaces. Set `MEDIA_DIR` to the video library root only. Set `MEDIA_DEVICE` to a key from `devices.json` (default `samsung`). The server accepts media requests only from that address or loopback. The address check assumes a trusted LAN. It does not authenticate individual users. Keep port 8787 off the public internet. The service uses host networking to reach the local DNS API.

Run from the root of the checkout that contains this version. The migration installer is only for replacing the legacy systemd services. It writes `companion/.env`, so use Compose for ordinary updates.

```sh
docker compose -f companion/compose.yaml up -d --build
curl -fsS http://127.0.0.1:8787/healthz
```

Health becomes ready after the first DNS poll. The container mounts the host clock configuration and the library read-only. The archive directory remains writable. For a private PC preview, forward the loopback port over SSH and open [Home on localhost](http://127.0.0.1:18787/) while the connection is active.

```sh
ssh -N -L 127.0.0.1:18787:127.0.0.1:8787 user@companion
```

The built-in library lists folders and direct-play videos. It requests one reduced JPEG after selection settles. Linux decodes a frame with FFmpeg and retains up to 32 thumbnails in memory. The original file streams over HTTP with byte ranges. Codec support depends on the TV. Resume positions for the last 32 videos stay in the TV's local storage.

| Screen | Remote |
|---|---|
| Home | Left and Right select an app, OK opens it, Up edits the dock, Back hides the interface. Any navigation key restores it. Down toggles autolaunch inside TizenBrew. |
| Weather | Left and Right change pages. Up and Down select days, map views or tide hours. OK resets the forecast selection or zooms the map. |
| Asks | Left and Right switch TVs for this visit. Back returns Home to the original TV. |
| Built-in library | Up and Down select, Left and Right jump nine rows, OK opens or resumes, Play starts from the beginning, Back goes up one folder. |
| Built-in player | OK toggles playback. Left and Right seek ten seconds. Up and Down seek a minute. Back stops playback. |

## What the numbers mean

Both Home and Asks read `today.blocked` from `/api/summary`. The compatibility route `/api/stats` returns just `today`. The Companion chooses the requesting TV by client address and uses the Samsung for an ordinary browser preview. A device slug can be supplied with `?device=bravia`. Each filtered DNS request counts once, including retries. This does not count unique trackers or proven data transfers.

The calendar day follows the Linux host clock, including when an archived request is in UTC. Home and Asks refresh every minute. The Companion polls AdGuard about every ten minutes and at midnight. Counts can change between polls. Asks separates the current day from the all-time categories and named hosts. A TV monitored with filtering disabled can make requests classified as advertising or telemetry while showing zero blocked. Switching the view leaves DNS settings alone.

## Preview and release checks

* Force a scene with `?t=22&wx=clear`, `?t=12&wx=partly` or `?t=15&wx=storm&heavy=1`. Use `&still=1` to freeze effects. The real forecast supplies sunrise and sunset when available. A browser previews store launches and can open the internal pages directly.
* Five precomputed panoramas live in `shell/sky`. Rebuild only when changing the artwork with `python scripts/tv/panoramas.py` using NumPy and Pillow. Home holds at most two source images and composites the sky on a single opaque canvas. CSS moves the boat, light, sparkles, birds and weather. The lower motion mode freezes rain and drops secondary effects. Compare `?motion=low` with `?motion=full` using the [TV probes](../scripts/tv/perf/README.md).
* Run `python -m unittest discover -s tests -v` for the API and `node tests/screens.cjs` with Playwright and Chrome available for the simulated remote. The browser suite intercepts network requests and writes sample screenshots to `build/screens`. The following optional test fixture adds playback, pause, seek, stop and resume checks.

```sh
mkdir -p build
ffmpeg -f lavfi -i testsrc2=s=320x180:r=12:d=30 -c:v libx264 -movflags +faststart build/playback-fixture.mp4
node tests/screens.cjs
```

Deploy a compatible Companion before using Local. The old module can consume the corrected stats and the video mount immediately. The first release with source selection reaches TizenBrew after publishing the module to main and reopening Home. The browser tests simulate the two origins, remote navigation, native launch routing and recovery after an outage. On the physical TV check both sources, remote keys, missing tiles, frame intervals in rain, a real video and seek, and the next power-on. Do not start a second watcher against the same device.
