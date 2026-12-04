# Raw research 5 — What a self-written Tizen web app can do on a 2019 TV

- Date: 2026-11-16
- Produced by a research subagent (web search + page reads). Saved as delivered; not re-verified.
- UNVERIFIED = the agent found no source. Condensed version: `../2026-11-16-findings.md`.
- Note: this report mentions an exploit-based way to redirect Home and power-on. That route was not pursued (see the proposal).

## Questions asked

Context given: Samsung UN43RU7100FXZA (2019 RU7100, 43" 4K, US model; platform id "19_MUSEL_UHD_BASIC"; Tizen 5.0; HDR10/HDR10+/HLG, no Dolby Vision). Developer mode enabled. PC is Windows 11. Evaluating our OWN sideloaded Tizen web app acting as the TV's home screen / shell: a fast, beautiful launcher that starts the stock streaming apps (so their DRM and 4K HDR are preserved), plays free live-TV HLS streams itself, and adds custom features.

1. Launching other apps: can a sideloaded web app launch installed apps? Which API, which privilege, partner-level signing? Tizen app IDs on 2019 US models, and deep-link payload formats.
2. Being "home": can a sideloaded app start automatically at power-on? Can the Home/Smart Hub button be intercepted or remapped? Which remote keys can an app register? Can the stock home bar be suppressed?
3. TV control from the app: HDMI inputs / HDMI source in a window, volume, power/standby, picture mode — which need partner privileges?
4. Playback: what webapis.avplay supports on 2019 models — HLS/DASH/Smooth, max resolution, HDR10 / HDR10+ / HLG, codecs, DRM. Can a homebrew app play 4K HDR streams? Compared with HTML5 video + MSE?
5. Engine and performance: Chromium version, missing JS/CSS, WebGL/WebAssembly, memory limits, best practices for a smooth 60 fps UI on 2019 hardware.
6. Background and networking: Tizen web "service applications" for self-signed apps? WebSocket/HTTP to LAN hosts, inbound connections, CORS rules, storage limits.
7. Build/sign/install workflow in 2026: certificate requirements for a 2019 TV, tooling choices, exact sdb/tizen commands, debugging.
8. Developer-mode "Host PC IP": what must be entered, restart requirement, gotchas.
9. What sdb can do against a retail TV.

## Report

**Tizen 5.0 sideloaded launcher: research report (2026-11-16)**

Most Samsung developer pages show no date, only "© 2026". Dates are given where a page shows one.

**1. Launching other apps**
- The calls are `tizen.application.launch(appId)` and `launchAppControl`. They need the privileges `application.launch` and, for the app list, `application.info`. Community posts confirm a 3rd-party app can launch other apps this way. https://samsungtizenos.com/knowledge-hub/tizen-tv-native-player-application-id-7627 (Apr 2026, AI-generated page)
- Samsung's TV docs do not mark `application.launch` as partner-level. That it works with a self-signed cert is UNVERIFIED.
- Not every app launches. `org.tizen.browser` launches. `org.tizen.video-player-tv` reported success but nothing opened (same source). Samsung TV Plus could not be launched through App Control. https://forum.developer.samsung.com/t/unable-to-launch-samsung-tv-plus-on-tizen-smart-tv-via-app-control-api/40673 (search snippet only)
- No official ID list exists. Community IDs (these are the remote-API IDs, not necessarily Tizen app IDs, and vary by year and region) https://rs.ltd/apps/remote-control-tv/custom-apps/samsung/:
  - Netflix: 3201907018807 or 11101200001
  - YouTube: 111299001912 (newer form `9Ur5IzDKqV.TizenYouTube`, via search snippet of tk-doc.pages.dev, page unreachable)
  - Prime Video: 3201910019365 or 3201512006785
  - Apple TV: 3201807016597
  - Max: 3202301029760
  - Browser: `org.tizen.browser`
  - Samsung TV Plus: not listed
- Get the real IDs from the TV with `sdb shell 0 vd_applist` or `tizen.application.getAppsInfo()`.
- Deep links: no confirmed payload format for Netflix or YouTube. Forum questions went unanswered. Treat all deep-link formats as UNVERIFIED.

**2. Being "home"**
- **Autorun Last App** depends on the app, needs Autorun Smart Hub enabled, and is tied to multitasking and the `eden_resume` app-control (community sources). Whether it works for a sideloaded app on 2019 is UNVERIFIED. https://eu.community.samsung.com/t5/tv/quot-autorun-last-app-quot-isn-t-working/td-p/1025547
- **Home key:** no supported API intercepts it.
  - It is not in Samsung's registrable key table. https://developer.samsung.com/smarttv/develop/guides/user-interaction/remote-control.html
  - Arrows, Enter and Back are mandatory keys that apps cannot register. https://developer.samsung.com/smarttv/develop/api-references/tizen-web-device-api-references/tvinputdevice-api.html
- **Home and power-on can be redirected, but only by an exploit.** One write-up (Oct 25, 2026, TU8000 / 2020+ TV) did it by setting the vconf keys `db/appfw/home_appid` and `startup_appid`. That needs command injection through `vd_appinstall`, the Bishop Fox flaw disclosed Feb 24, 2026. https://llmgateway.io/blog/hack-samsung-tv-home-screen-with-ai, https://bishopfox.com/blog/samsung-tizen-os-version-through-9-0
  - Neither source tested 2019 hardware.
  - Home apps get relaunched with `__NO_RAISE_WINDOW`, so the write-up needed a tiny trampoline app.
- **Registrable keys:** media, colour, number, volume, channel, Info, Guide, Source, etc. Use `getSupportedKeys()` (privilege `tv.inputdevice`, public). https://developer.samsung.com/smarttv/develop/guides/user-interaction/remote-control.html
- Hiding the stock home bar: no API found (UNVERIFIED).

**3. TV control**
- **`tizen.tvwindow`** shows a video source (HDMI) in a window. Privilege `tv.window`, documented as public. https://developer.samsung.com/smarttv/develop/api-references/tizen-web-device-api-references/tvwindow-api.html
  - Actually switching the TV's input: UNVERIFIED.
- **`tvaudiocontrol`** offers setVolume, volume up/down and mute. Privilege `tv.audio`, public but "deprecated since 5.0". https://developer.samsung.com/smarttv/develop/api-references/tizen-web-device-api-references/tvaudiocontrol-api.html
- **Power:** RemotePower `powerOff` is B2B and partner-level (`systemcontrol`). The Tizen Power API reportedly doesn't work on TVs. https://developer.samsung.com/smarttv/develop/api-references/samsung-product-api-references/remotepower-api.html?device=htv
- **Picture mode:** no public API found (UNVERIFIED).

**4. Playback**
- **AVPlay** supports HLS (v7), DASH and Smooth Streaming. DRM: PlayReady 2.5/3.3 and Widevine Modular L1 v14.1 on 2019. https://developer.samsung.com/smarttv/develop/specifications/general-specifications.html
  - Widevine uses `EME_WIDEVINE_CDM` from 5.0; DRM needs the `drmplay` privilege (public). https://developer.samsung.com/smarttv/develop/api-references/samsung-product-api-references/avplay-api.html
  - For 4K, `SET_MODE_4K` is deprecated from 5.0; use `ADAPTIVE_INFO` with `FIXED_MAX_RESOLUTION=3840X2160` (same page).
- **HLS limits:** no HEVC in HLS, no CMAF, no low latency. https://optiview.dolby.com/resources/blog/playback/going-big-screen-exhaustive-list-of-samsung-tizens-avplay-limitations/ (updated Nov 2025)
  - So 4K HDR over HLS needs HEVC, which AVPlay's HLS doesn't support; use DASH.
- **Codecs (2019 spec):**
  - HEVC Main10 2160p60 in MKV, MP4 or TS.
  - VP9 profiles 0 and 2 in WebM (Premium, Standard and Basic1 tiers).
  - No AV1.
  - "MSE supports up to FHD."
  - https://developer.samsung.com/smarttv/develop/specifications/media-specifications/2019-tv-video-specifications.html
- **Model group:** "URU7100" is listed under 19TV_STANDARD. That it equals the UN43RU7100 is my inference. https://developer.samsung.com/smarttv/develop/specifications/tv-model-groups.html
- **4K and HDR in a homebrew app:** 4K goes through AVPlay, not HTML5/MSE. https://developer.samsung.com/smarttv/develop/faq/multimedia.html
  - Check HDR with `AVInfo.isHdrTvSupport()`. https://developer.samsung.com/smarttv/develop/faq/specifications-and-feature-support.html
  - HDR10 or HDR10+ actually being output by a homebrew AVPlay app: UNVERIFIED.
- A `<video>` element and AVPlay cannot play at the same time (multimedia FAQ above).

**5. Engine and performance**
- The 2019 / Tizen 5.0 engine is Chromium **M63**. https://developer.samsung.com/smarttv/develop/specifications/web-engine-specifications.html
- Missing on 2019 (same page): `backdrop-filter`, ES modules, `env()`, `@property`, `color-mix`.
- Missing by inference from M63 (UNVERIFIED on device): optional chaining, flex `gap`, ResizeObserver, `content-visibility`. Transpile to ES2017.
- **WebAssembly:** officially only from Tizen 5.5 (2020). https://developer.samsung.com/smarttv/develop/extension-libraries/webassembly/overview.html
- WebGL on 2019: unclear from Samsung's table (UNVERIFIED).
- Apps render at 1920x1080 on all models (general specs).
- **Memory:**
  - A full-screen FHD layer costs about 8 MB.
  - A decoded 4K image costs about 33 MB.
  - Don't put `translateZ` on every card.
  - Add `will-change` only while animating.
  - Virtualize lists over about 100 items.
  - Avoid GIFs.
  - Budget 16 ms per frame.
  - https://developer.samsung.com/smarttv/develop/guides/web-app-memory-optimization-guide.html
- Low-end TVs have about 500 MB RAM. Keep animations minimal and the DOM small. https://www.oxagile.com/article/samsung-tizen-tv-apps-for-all-tips-for-low-end-tvs/ (Oct 2024)
- RU7100 RAM and per-app memory limit: UNVERIFIED.
- No measured fps figures found.

**6. Background and networking**
- **Background:** JavaScript pauses when the app is hidden. https://developer.samsung.com/smarttv/develop/guides/fundamentals/multitasking.html
  - A background "keeper" app failed in the Oct 2026 write-up (llmgateway link above).
- **Web service apps** reportedly need partner-level certification on TV (Tizen docs per search; page returned 503). https://docs.tizen.org/application/web/guides/applications/service-app
- **Network access** is denied by default. Declare it with `<access origin>` (WARP). https://developer.samsung.com/SmartTV/develop/guides/fundamentals/configuring-tv-applications.html
- **Connections:** outbound WebSocket and XHR only. No source shows web apps accepting inbound connections. https://forum.developer.samsung.com/t/the-native-option-cannot-be-used-as-a-server-how-to-listen-on-a-tcp/41124
- **Storage:** localStorage is about 5 MB per domain. https://docs.tizen.org/application/web/guides/w3c/storage/web-storage
  - The `unlimitedstorage` privilege covers IndexedDB and the File API.

**7. Build, sign and install**
- **Tizen Studio is being retired.**
  - 6.1 (Apr 2025) shows a deprecation notice.
  - The VS Code Tizen extension is now primary.
  - Docs moved: docs.tizen.org redirects to samsungtizenos.com.
  - https://samsungtizenos.com/blog/tizen-development-environment-focused-on-vscode/, https://docs.tizen.org/application/tizen-studio/release-notes/6-1-release-notes
- **Samsung still documents Tizen Studio 6.1** plus TV Extension and Certificate Extension ≥2.0.73. Older extension versions can't create certificates after Sep 2025. https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/installing-tv-sdk.html
- **Certificate:** a Samsung certificate needs a Samsung account and the TV's DUID (Menu > Support > Contact Samsung). https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/creating-certificates.html
  - The generic Tizen certificate is accepted by "some TVs". https://github.com/Apps2Samsung/Apps2Samsung/wiki/FAQ
  - 2024+ TVs reject it (llmgateway link above). For 2019, UNVERIFIED; the Samsung cert is the safe path.
- **Commands:**
  - `sdb connect <TV_IP>:26101`
  - `tizen package -t wgt -s <profile> -- <dir>`
  - `tizen install -n app.wgt -t <device>`
  - `tizen run -t <device> -p <appId>`
  - https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/command-line-interface.html, https://dev.to/sundr_dev/deploy-apps-to-samsung-smart-tv-the-bash-script-that-saves-hours-175b
- **Debugging:**
  - `sdb shell 0 debug <appId>` returns a port, which changes on every launch.
  - Then `sdb forward tcp:P tcp:P` and open chrome://inspect.
  - `sdb shell 0 was_kill` stops the app.
  - https://engineeringportal.nielsen.com/wiki/TizenTv_Debugging (via search)
- **Lightweight tools:** the Docker image `georift/install-jellyfin-tizen` and Apps2Samsung. https://www.jellywatch.app/blog/jellyfin-samsung-tv-tizen-install-sideload-guide-2026

**8. Host PC IP**
- Confirmed: enter the IP of the PC running the tools, then reboot the TV. https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/tv-device.html
- Gotchas (Apps2Samsung FAQ):
  - A VPN or guest network often blocks the connection.
  - Standby is not a restart: hold power until the logo appears, or unplug for 30 s.
- A Tailscale IP specifically: no source, but use the LAN IP.
- Error codes: 1010 install failure means a certificate problem; USB install is no longer supported (Samsung TV device page).

**9. sdb against a retail TV**
- `sdb shell` returns "closed", `sdb root on` returns "Permission denied", and `sdb devices` works. https://bishopfox.com/blog/samsung-tizen-os-version-through-9-0
- Known `shell 0` commands (forum / search sources, not official):
  - `applist` or `vd_applist`
  - `execute <id>`
  - `debug`
  - `was_kill`
  - `vd_appuninstall`
  - https://developer.tizen.org/node/26499
- `sdb capability` dumps `platform_version`, `secure_protocol`, etc. https://forum.developer.samsung.com/t/unable-to-sdb-shell-permission-restriction/38748
- Pulling files with `sdb pull` on retail: UNVERIFIED.

**Hard limits (self-signed app)**
- Cannot intercept or remap Home through any supported API; the only known route is an exploit.
- Cannot use partner-level APIs: RemotePower `powerOff`, web service apps, `appmanager.kill`.
- No background execution: JavaScript pauses when hidden.
- Cannot accept inbound connections (no source shows otherwise).
- 4K through MSE/HTML5 is not supported on 2019 (FHD only); AVPlay is required.
- No WebAssembly (official from 2020), no `backdrop-filter`, no ES modules.
- Cannot uninstall or modify preinstalled system apps.

## Follow-up measured on this TV (not part of the agent's report)

- `shell 0 applist`, `getduid` and `getappinstallpath` work on this set; outputs are in `backup/2026-11-16/sdb-*.txt`.
- `capability:` confirms `sdbd_rootperm:disabled` and `intershell_support:disabled`.
