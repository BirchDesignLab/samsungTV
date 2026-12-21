<h1 align="center">Living Sky</h1>

<p align="center">
  A Gulf Coast home screen for Samsung TV, from morning fog to moonrise.
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-night.webp">
  <img src="docs/images/home-sunset.webp" width="100%" alt="Living Sky with Weather selected in the app dock, a clock above the bay and a lighthouse on the right">
</picture>

<p align="center">
  <sub><a href="docs/images/home-sunset.webp">5:45 PM at sunset</a> &nbsp;·&nbsp; <a href="docs/images/home-night.webp">9:45 PM by moonlight</a></sub>
</p>

Living Sky is a personal project for a **2019 Samsung RU7100** running Tizen 5.0. It opens as **Home** in [TizenBrew](https://github.com/reisxd/TizenBrew). One row of favorite apps sits below the clock, leaving the horizon clear.

## A day on the bay

**Press Back and the whole interface disappears.** A shrimp boat crosses the bay, birds fly past the live oak and the lighthouse starts its sweep at dusk. Any arrow on the remote brings the dock back.

<p align="center">
  <img src="docs/images/quiet-fog.webp" width="32%" alt="Morning fog settling around the shrimp boat and lighthouse">
  <img src="docs/images/quiet-noon.webp" width="32%" alt="The midday sun reflecting on the bay">
  <img src="docs/images/quiet-dusk.webp" width="32%" alt="Moonrise over the pier as the bridge lights come on">
</p>

The light follows local sunrise and sunset. On foggy mornings the bridge almost disappears. After dark, the moon shows its real phase.

## From the dock

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/images/forecast.webp" alt="Saturday’s thunderstorm forecast with hourly temperatures and rain chances">
      <strong>Weather</strong><br>
      A seven-day forecast with hourly rain chances, two radar loops and the Atlantic tropical outlook.
    </td>
    <td width="50%" valign="top">
      <img src="docs/images/marine.webp" alt="A falling tide at 5 PM with wave height, wind and water temperature">
      <strong>Marine</strong><br>
      In Weather’s Marine view, the sky, wind and waves follow the cursor along a 24-hour tide chart.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/images/media.webp" alt="A preview frame for Evening Tide and the option to resume at 3 minutes 48 seconds">
      <strong>Media</strong><br>
      Media opens Jellyfin when available. In the built-in player shown here, <strong>OK</strong> resumes <em>Evening Tide</em> at 3:48 and <strong>Play</strong> starts it over.
    </td>
    <td width="50%" valign="top">
      <img src="docs/images/asks.webp" alt="Asks showing today's DNS requests and blocks alongside all-time categories">
      <strong>Asks</strong><br>
      The shield on Home shows today’s blocked DNS requests. Asks breaks down the history for each TV.
    </td>
  </tr>
</table>

<p align="center"><sub>All screenshots use sample weather, video titles and DNS data.</sub></p>

## How it runs on a 2019 TV

A [Python script](scripts/tv/panoramas.py) draws the trees, clouds and reflections ahead of time, so the TV only needs [five panoramas](shell/sky/). Once a minute, the [sky renderer](shell/js/sky.js) blends up to two of them on a single 1920 × 1080 canvas. CSS keeps the boat, birds and lighthouse beam moving between updates.

The [Linux Companion](companion/) fetches weather, reads AdGuard Home’s DNS log and opens Jellyfin on the TV. If Jellyfin can’t launch, the [built-in player](docs/home.md#docker-and-media) uses previews from the Companion and streams the original videos from a read-only library.

Home normally loads from GitHub. The [source picker](docs/home.md#switch-home-between-github-and-local) lets the remote switch to a local build on the Companion. If a local screen takes more than 5.5 seconds to open, the published dock comes back for that visit.
