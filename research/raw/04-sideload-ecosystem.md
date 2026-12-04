# Raw research 4 — Community apps installable through Developer Mode

- Date: 2026-11-16
- Produced by a research subagent (web search + page reads). Saved as delivered; not re-verified.
- UNVERIFIED = the agent found no source. Condensed version: `../2026-11-16-findings.md`.

## Questions asked

Context given: owner's Samsung UN43RU7100FXZA (2019 RU7100, 43" 4K, US model; Tizen 5.0; HDR10/HDR10+/HLG). Samsung's official Developer Mode already enabled. PC is Windows 11. Goal: fast, clean, ad-free experience using apps installed through Developer Mode, without losing 4K or HDR in YouTube, Prime Video, Netflix, HBO Max.

1. TizenBrew: what it is, which Tizen versions / model years it supports, install steps for a 2019 TV (signing/certificate needs), modules available, whether still maintained in 2026, known issues on Tizen 5.0.
2. TizenTube: features, whether 4K and HDR playback still work with it on 2019 TVs, and 2025–26 changes or breakages.
3. Other notable community apps installable via Developer Mode: custom home screens / launchers, Jellyfin, Moonlight, emulators, IPTV players, alternative browsers. Any replacement home screen?
4. Install tooling: lightweight alternatives to the full Tizen Studio, and where the official tools are downloaded in 2026.
5. Behaviour of Developer-Mode-installed apps on 2019 models: persistence across reboots and firmware updates, expiry, count limit, does Developer Mode turn itself off, Samsung vs generic Tizen certificate.
6. Using the TV's own menus: how to remove or hide preinstalled apps on 2019 models and stop them coming back. What do owners report actually works?

## Report

All sources were fetched 2026-11-16. Dates are GitHub release or issue dates unless noted. Applicability to the 2019 / Tizen 5.0 TV is stated per claim.

**1. TizenBrew**
- What it is: runs "modules" (site-mod, app, or Node service) on Tizen TVs. Needs Tizen 3.0+ (2017+), so a 2019 TV is covered. https://raw.githubusercontent.com/reisxd/TizenBrew/main/docs/README.md
- Install, preferred: TV Apps > enter 12345 > Developer Mode on > Host PC IP = PC IP > reboot > run TizenBrew Installer on PC > "Install TizenBrew". Installer v1.1.3 is latest, released 28 Jul (year not shown). https://github.com/reisxd/TizenBrewInstaller/releases
- Install, manual: Tizen Studio CLI, `tizen install` of the standalone WGT, then set Host IP to 127.0.0.1. Same README. The Samsung-account certificate prompt is documented only for Tizen 7+. Command-line, resign and rebuild paths need a Samsung certificate. Same README.
- Modules: only TizenTube (site-mod) and Jellyfin-Tizen (app) are named. No other list was found. https://raw.githubusercontent.com/reisxd/TizenBrew/main/docs/MODULES.md
- Maintenance: last code push 2026-05-18, 1746 stars, not archived. https://api.github.com/repos/reisxd/TizenBrew. Latest release v2.0.5 (2026-03-08). https://api.github.com/repos/reisxd/TizenBrew/releases
- Open issues are all Tizen 6+ (8, 9, 10). None mention Tizen 5 or 2019. https://api.github.com/search/issues?q=repo:reisxd/TizenBrew+sort:created-desc
- Tizen 5.0 known issues: UNVERIFIED. Nothing specific was found.

**2. TizenTube**
- Features: ad blocker, SponsorBlock, DeArrow, PiP, speed control. Auto Frame Rate option is mentioned (Tizen only); whether it helps 4K HDR is UNVERIFIED. https://raw.githubusercontent.com/reisxd/TizenTube/main/README.md
- Standalone: v2.0.0 (2026-07-12) no longer needs TizenBrew. https://api.github.com/repos/reisxd/TizenTube/releases
- Cobalt build: v2.1.0 (2026-09-11) is Tizen 6+ only and needs a Samsung Partner-level certificate. Not usable on 2019. Same releases URL.
- 2019 TV must use `TizenTubeOld.wgt` (Tizen 3 to 5.5). Cobalt is unsupported on Tizen 5.5 or earlier. https://raw.githubusercontent.com/reisxd/TizenTube/main/docs/README.md
- 4K on a 2019 TV: one self-reported success. A UE65RU7402 (Tizen 5.0) plays videos "including 4K" with Host IP 127.0.0.1. That comes from an open PR #758 (2026-11-07). https://api.github.com/repos/reisxd/TizenTube/issues/758
- HDR: UNVERIFIED. No issue or doc confirms or denies it on 2019.
- Open 2019 / Tizen 5 issues:
  - #731: "Launch Service Failed" on a 2019 Q60. Playback works only via TizenBrew. It is open, and one commenter said the failure came from the installer's automatic (public) certificate; switching to a Partner certificate fixed it. https://api.github.com/repos/reisxd/TizenTube/issues/731/comments
  - #750: service bundle times out on Tizen 5.
  - #752: previews stop loading after 4-5 thumbnails on a Q90R.
  - #445: 60fps content at 1080p+ drops frames. https://api.github.com/search/issues?q=repo:reisxd/TizenTube+4K+OR+HDR+OR+2019+OR+resolution
- Fix PRs #733, #750 and #758 are all still open, so the standalone app on Tizen 5.0 is shaky as of Nov 2026.

**3. Other community apps**
- Apps2Samsung (formerly Jellyfin2Samsung) is a catalog of 130+ apps: Jellyfin, Moonfin, Litefin, TizenTube, plus custom WGT/TPK. https://github.com/Apps2Samsung/Apps2Samsung
- Jellyfin-Tizen is also available as a TizenBrew module and via the Docker installer. https://github.com/georift/install-jellyfin-tizen
- Moonlight (moonlight-tizen) needs Tizen 5.5+ (2020+). It is NOT usable on 2019. https://github.com/brightcraft/moonlight-tizen
- Glass Home is a launcher-style app: dock, photos, shortcuts. It does NOT replace the Home button; Home still opens Smart Hub. Workaround is to pin it to the Home row and set Autorun Last App. Reported on 2018-2025 TVs, 2019 not in its tested table. Needs Tizen CLI plus a Samsung certificate, about 1 hour. https://github.com/victaphu/glass-home-samsung-tv
- The README names CleanFrame and Arn0, which edit undocumented settings and may break on firmware updates. Same URL.
- Emulators, IPTV players, alternative browsers: UNVERIFIED, not researched.
- True home-screen replacement: none found.

**4. Install tooling**
- Apps2Samsung (Win/Linux/macOS/Android, plus CLI `apps2samsung-cli`) needs no Tizen Studio. It creates the certificate for you. Stable v3.3.0, no date shown. https://github.com/Apps2Samsung/Apps2Samsung
- Windows winget `Jellyfin2Samsung.Jellyfin2Samsung` v2.3.1.1 (2026-06-04). https://wingetly.io/apps/jellyfin2-samsung/jellyfin2-samsung
- Docker image: `ghcr.io/georift/install-jellyfin-tizen`, amd64 only, Jellyfin only. https://github.com/georift/install-jellyfin-tizen
- Official Tizen Studio installer: download.tizen.org/sdk/Installer/tizen-studio_6.1/. The Samsung Certificate Extension must be 2.0.73+ because older versions stopped working after Sept 2025. https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/installing-tv-sdk.html
- CLI-only: the Tizen "web-cli" installer exists; Samsung CLI docs require the Web CLI package. A 6.1 file name was not confirmed. https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/command-line-interface.html

**5. Dev-Mode apps on 2019**
- Certificate (Apps2Samsung issue data, 2026-11):
  - On a 2019 Tizen 5.0 TV the legacy Public Tizen signer installed and launched. Partner, Platform and 2022-chain certificates were refused (#990). https://api.github.com/search/issues?q=repo:Apps2Samsung/Apps2Samsung+2019+OR+%22Tizen+5%22+OR+RU7100+OR+expire+OR+disappear
  - Retail Tizen 5.0 TVs reject the 2022 Tizen chain (#1011). Same source.
  - This conflicts with TizenTube docs, which say to force a Samsung/Partner certificate. Per the #731 commenter, a Partner cert may be needed so TizenTube's background service can run.
- Apps2Samsung FAQ says a Samsung certificate is made for your TV (needs a Samsung account); a Tizen cert needs no account, but "some TVs refuse it". https://github.com/Apps2Samsung/Apps2Samsung/wiki/FAQ
- Samsung author certs are valid 1 year. Same-ID reinstall with a different author certificate fails with "Author certificate not match". Same issue data above; also https://github.com/georift/install-jellyfin-tizen
- Reboot persistence, firmware persistence, app-count limit, Dev Mode auto-off: UNVERIFIED for Tizen 5.0. Samsung docs are silent. https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/tv-device.html
- Anecdotes:
  - A Tizen 8 firmware update broke a sideloaded Jellyfin app. https://github.com/jellyfin/jellyfin-tizen/issues/299
  - Glass Home warns major Tizen upgrades can remove sideloads.
  - An old Emby thread claims a "30-day" expiry, unsourced. https://emby.media/community/topic/76423-emby-app-en-tv-it-is-automatically-deleted
- Apps2Samsung #823 (Tizen 5.5): reinstalling a same-ID app removed the stock YouTube app and its local data. Back up before replacing stock apps. Same issue data.

**6. TV menus**
- Preinstalled apps are locked. Settings > Apps only offers Delete for apps you installed, and "no setting... changes this". https://github.com/ardazeytin/samsung-tizen-tv-debloat
- The only route to remove preloads is sdb `uninstall` over Developer Mode. This was tested on one 2018 TV (Tizen 4). 2019 is UNVERIFIED. Same URL.
  - Removals survived 2 power cycles. Factory reset or Reset Smart Hub restores them. Firmware-update behaviour is untested.
  - Removing `org.tizen.netflixlowmem` can break Netflix. Removing platform packages can brick the launcher.
- Auto-update toggle paths are inconsistent across guides, and nothing shows it prevents preloads returning. UNVERIFIED.

**Surprises / contradicts assumptions**
- TizenBrew is no longer required for TizenTube. Standalone v2.x replaced it, but Tizen 5.0 support is still being patched.
- Cobalt (new) and Moonlight are both excluded from 2019.
- Cert advice conflicts: Apps2Samsung data says the legacy public cert works on Tizen 5.0, while TizenTube docs and #731 say Partner.
- No replacement home screen exists. Glass Home only adds a launcher app.
- No evidence found that TizenTube preserves HDR on 2019.
