# Raw research 3 — Samsung TV Plus, ad blocking reality, local control APIs, show-off ideas

- Date: 2026-11-16
- Produced by a research subagent (web search + page reads). Saved as delivered; not re-verified.
- UNVERIFIED = the agent found no source. Condensed version: `../2026-11-16-findings.md`.
- Note: this report mentions an exploit-based way to repoint the Home button. That route was not pursued (see the proposal).

## Questions asked

Context given: Samsung UN43RU7100FXZA (2019 RU7100, 43" 4K, US model; Tizen 5.0; HDR10/HDR10+/HLG). Replacing the slow, ad-heavy Smart Hub experience with something custom (possibly a self-written sideloaded Tizen web app acting as the home screen, plus helper services on an always-on Windows PC on the same LAN). Owner watches Samsung TV Plus and said: "if it's just a wrapper for another service, let's just use the root service." Also uses YouTube, AirPlay, Prime Video, sometimes Netflix and HBO Max. Wants creative, show-off features.

1. Samsung TV Plus: is it a wrapper around another service or Samsung's own? Who supplies the channels/streams? How can it be watched WITHOUT the Samsung app in 2026 — public M3U/EPG generators, the web player, mobile apps — and are those still working? Stream format, typical resolution (any 4K/HDR?), DRM, geo restrictions, server-side ad insertion. Overlap with Pluto TV, Tubi, Plex, The Roku Channel, Xumo — and do those have similar public playlists? ToS/legal caveats.
2. Ad blocking reality on a TV: what works for YouTube (TizenTube, SmartTube, SponsorBlock), what can and cannot be done about server-side-inserted ads in FAST channels, and paid-tier ads in Prime Video/Netflix. Anything like uBlock Origin Lite for a Tizen TV?
3. Local control of the TV for automation: the Samsung websocket remote API (ports 8001/8002, token pairing), what it can do on 2019 models, libraries, Wake-on-LAN/power-on behaviour, DIAL, UPnP/DLNA renderer, SmartThings cloud API, the Home Assistant integration. Limits specific to 2019 models.
4. Deep links: known formats for opening a specific title/video in Netflix, YouTube, Prime Video, Max on Samsung Tizen — via DIAL, the websocket API, or tizen.application.launchAppControl. Data sources for a cross-service "universal search" and their terms.
5. Creative / show-off projects people have actually built around Samsung Tizen TVs or living-room TVs in general. Flag which ideas are impossible on a non-rooted Tizen TV.

## Report

Research report (2026-11-16). Search-tool summaries were thin, so I fetched primary pages where I could. Anything I could not source is marked UNVERIFIED.

**1. Samsung TV Plus (STVP)**
- Samsung's own FAST aggregator, not a wrapper. It carries partner channels, including Pluto-sourced ones (deal between the two); other partners are NBCU, NFL, MLB, Lionsgate and A+E.
  - https://www.digitaltrends.com/home-theater/fast-services-free-tv/
  - https://www.advanced-television.com/2025/04/17/samsung-tv-plus-nears-700-channels-in-us (Apr 2025: "nearly 700" US channels; SamMobile counted 532 in Jul 2025)
- Samsung claims its own global server-side ad insertion (SSAI) platform. Ads are not skippable on live channels.
  - https://news.samsung.com/us/wp-json/wp/v2/posts/53770 (surfaced only in a search snippet; I did not open it)
  - https://www.samsung.com/us/business/samsungads/blog/viewers-have-moved-to-fast
- Watching without the TV app:
  - Web player: launched Jul 2021, no account. https://www.androidpolice.com/2021/07/11/samsungs-free-tv-plus-service-is-now-available-on-the-web-and-chromecast-devices/
    - A MakeUseOf article (undated) says the web version tops out at 1080p. https://www.makeuseof.com/samsung-tv-plus-web-what-is-it-how-to-use-it/
    - Whether the web player works in 2026: UNVERIFIED.
  - samsungtvplus.com lists TVs after 2016, Galaxy phones and tablets, monitors and Family Hub fridges. It does not mention a browser player. https://www.samsungtvplus.com
- Third-party M3U/EPG:
  - The old `i.mjh.nz/SamsungTVPlus/us.m3u8` returns 404 today (I fetched it). The XMLTV EPGs (us, ca, gb and others, plus `all.xml`) are still current: the listing is stamped 17-Nov-2026. https://i.mjh.nz/SamsungTVPlus/
  - M3U8 now comes from matthuisman's Docker container `matthuisman/samsung-tvplus-for-channels`. It serves `http://<host>:8182/playlist.m3u8?regions=us`, built from regions the Samsung Android app supports. http://www.matthuisman.nz/2024/08/samsung-tv-plus-for-channels.html and https://community.getchannels.com/t/samsung-tv-plus-for-channels/41033
  - Playback status in 2026: UNVERIFIED. A 2025 forum log shows an intermittent 530 from `jmp2.uk`. https://community.getchannels.com/t/samsung-tv-plus-for-channels/41033/171
- Stream details:
  - Format is HLS (`.m3u8`) with XMLTV guide data. https://community.getchannels.com/t/samsung-tv-plus-for-channels/28071
  - DRM channels get dropped from the playlists (one example in a mid-2025 forum post). https://community.getchannels.com/t/samsung-tv-plus-for-channels/41033/171
  - The guide covers only about 6 hours (same thread).
  - Per-channel resolution and 4K/HDR: UNVERIFIED. I found no source claiming 4K or HDR.
  - Geo: the playlist depends on the generating IP/region, and local channels are region-tied. https://community.getchannels.com/t/samsung-tv-plus-for-channels/28071/9
- Overlap with other FAST services:
  - Heavy. SlashGear says rival FAST apps carry most of the same channels. https://www.slashgear.com/1417479/how-to-get-free-tv-channels-samsung-tv-no-antenna
  - A per-channel overlap list: UNVERIFIED.
  - Public playlists exist for Pluto, Plex, Roku, Tubi, Stirr and PBS. https://community.getchannels.com/t/github-script-pluto-samsung-stirr-tubi-plex-pbs-and-roku-playlist-m3u8/41957
  - i.mjh.nz has PlutoTV, Plex and Roku folders. https://i.mjh.nz/
  - Tubi and Xumo come from other generators. https://forge.fsky.io/BuddyChewChew/app-m3u-generator (I could not fetch this page; the claim comes from a search snippet)
- Legal:
  - In Aug 2024 Markscan, for Warner, sent a DMCA notice to Cloudflare. Huisman pulled his Pluto, Samsung, Stirr, Plex and PBS playlists and did not contest. https://torrentfreak.com/unofficial-m3u8-playlists-for-pluto-tv-samsung-plex-shut-down-by-warner-240822/
  - Samsung TV Plus ToS on third-party access: UNVERIFIED (I found no terms page).
  - The playlists are unofficial. The ad-insertion and ToS risk sits with the user.

**2. Ad blocking**
- YouTube:
  - TizenTube (reisxd) is a TizenBrew module and standalone app. It does ad block, SponsorBlock, DeArrow and picture-in-picture. https://github.com/reisxd/TizenTube
  - TizenBrew needs Tizen 3.0+ (2017+). Tizen 7+ needs a Samsung certificate. Tizen 5.0 is not explicitly confirmed. https://github.com/reisxd/TizenBrew/blob/main/docs/README.md
  - Users report it sometimes opens the stock YouTube app and that SponsorBlock is flaky (2023-2025 sources). https://github.com/fouadgm/TizenTube
  - iSponsorBlockTV runs on a PC, with no sideloading. It auto-mutes ads, presses "Skip Ad" and does SponsorBlock. It lists Samsung Tizen as working. https://github.com/dmunozv04/iSponsorBlockTV
- FAST SSAI:
  - DNS blocking fails because ads are first-party and stitched into the stream. https://adexchanger.com/ctv-roundup/pluto-tvs-ad-insertion-tech-has-a-frequency-problem and https://discourse.pi-hole.net/t/how-do-i-block-ads-on-youtube/253/496.md
  - Detecting ad-break markers (SCTE-35) and muting or covering: UNVERIFIED. I found no existing project.
  - Your own proxy or player is the only place you could attempt it.
- Prime Video and Netflix ad tiers: UNVERIFIED, no source found. Assume not blockable (DRM plus SSAI).
- A uBlock Origin Lite equivalent for Tizen: none found.

**3. Local control (2019 / Tizen 5.0)**
- Ports and pairing:
  - `samsungtvws` uses 8002 (wss) with a token pairing prompt; the token is saved to a file. It offers `app_list()`, `run_app(id)`, REST app status/run/close, and `open_browser(url)`. https://github.com/NickWaterton/samsung-tv-ws-api
  - Port 8001 REST app launch is used in a Mar 2026 HA thread: `POST /api/v2/applications/<id>`. https://community.home-assistant.io/t/control-samsung-tv-application-netflix-youtube/798750
  - Wired IP control (port 1515 pre-2020) must be enabled on the TV (same README).
  - The README has no 2019-specific notes. 2019 behaviour is UNVERIFIED.
- Text input: HA `ollo69` supports `media_content_type: send_text`. https://github.com/ollo69/ha-samsungtv-smart
- Power-on:
  - Wake-on-LAN must be enabled on the TV; the HA integration sends WoL if it learned the MAC. https://www.home-assistant.io/integrations/samsungtv/
  - Wired is generally better; ollo69 says WoL is "better for wired".
  - The TV rejects websocket connections across subnets or VLANs (same HA page).
- SmartThings:
  - ollo69 supports it for input switching and picture/sound mode, but needs a token and a TV registered in the SmartThings app. Without it you get only TV and HDMI sources.
  - 2019 specifics: UNVERIFIED. A 2019-era TV may not expose `mediaInputSource`; check capabilities via the API. https://community.smartthings.com/t/mediainputsource-capability-has-disappeared-for-some-samsung-soundbars/292356
- DIAL: Netflix and YouTube are launchable via DIAL (see section 4).
- UPnP/DLNA push: UNVERIFIED on Tizen. Reports are mixed; a Jellyfin user needed a DLNA profile tweak. https://forum.jellyfin.org/t-solved-getting-dlna-to-work-on-samsung-8-series-tv

**4. Deep links**
- App IDs seen in the wild (they vary by model and region):
  - YouTube: `111299001912` (older), or `9Ur5IzDKqV.TizenYouTube` (native id). https://github.com/xchwarze/samsung-tv-ws-api (APPLICATIONS.md) and https://forum.developer.samsung.com/t/unable-to-launch-samsung-tv-plus-on-tizen-smart-tv-via-app-control-api/40673
  - Netflix: `11101200001` or `3201907018807`. Prime Video: `3201512006785` or `3201910019365`. HBO Max: `3201601007230`. Max: `3202301029760`. (xchwarze APPLICATIONS.md; try the older ID first on pre-2020 TVs.)
  - The Mar 2026 HA thread reports a QN90AA (US) with Netflix `3201907018807` and Prime Video `3201910019365`.
- Launch ladder in smartest-tv (Samsung driver): https://github.com/Hybirdss/smartest-tv
  - Try DIAL for Netflix and YouTube first, with a content id in the body.
  - Fall back to a websocket `ed.apps.launch` event with `action_type: DEEP_LINK` and the content id as metaTag.
  - Then REST `/applications/<id>`, then `NATIVE_LAUNCH`.
  - Exact DIAL body formats: UNVERIFIED (helper source not retrieved).
- `DEEP_LINK` over the websocket reportedly fails on newer firmware (QN85C). 2019 behaviour: UNVERIFIED. https://forum.developer.samsung.com/t/remote-control-launch-tv-apps-via-websocket-interface/36812
- From a sideloaded Tizen app: `tizen.application.launch(appId)` works. A Netflix title payload via `ApplicationControlData` is only a StackOverflow claim (UNVERIFIED). Samsung support told one dev to ask YouTube about YouTube deep links. https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/72018119/deeplinking-to-youtube-content-on-samsung-tv-tizen
- Prime Video and Max/HBO Max title deep links: UNVERIFIED, nothing found.
- Search data sources (TMDB, JustWatch, Trakt): I did not research these, so UNVERIFIED. They need checking for ToS terms.

**5. Creative projects**
- Closest to your plan: a custom launcher replacing Smart Hub, built as a Tizen web app. The Home button is repointed by setting a vconf key, `db/appfw/home_appid`, with `vconftool` run through the appinstall backtick trick. https://llmgateway.io/blog/hack-samsung-tv-home-screen-with-ai (Oct 25, 2026)
  - Described for "roughly 2020 on", so 2019 is UNVERIFIED.
  - Preinstalled apps cannot be uninstalled on retail firmware, and background web apps get suspended.
- AeroTizen is an open-source home screen with HDMI inputs, Continue Watching and weather. https://github.com/helalaou/AeroTizen/wiki
  - Compatibility by year is unlisted, so 2019 support is UNVERIFIED.
  - It says YouTube and Prime Video may drop you back to Samsung Home.
  - It needs Developer Mode and a Samsung account.
- Game streaming:
  - Moonlight-Tizen requires Tizen 5.5+ (2020+), so your 2019 set is likely out. https://github.com/brightcraft/moonlight-tizen
    - A TechJunctions table says 2019 (Tizen 4.5) is "No"; I did not verify that table. https://techjunctions.com/steam-link-samsung-tv/
    - The maintainer says this is the final year of maintenance.
  - The Samsung Steam Link app was dropped after Nov 30, 2023. https://us.community.samsung.com/t5/Projectors-Other-TVs/Steam-Link-will-no-longer-be-available-on-Samsung-TV/td-p/2694577/page/4
  - HDR and resolution limits on 2019 models: UNVERIFIED.
- Doorbell pop-ups: only SmartThings-native pop-ups exist. Ring support ended on 2018-2021 TVs on Feb 13, 2024. The pop-up preview sometimes never loads video. https://community.smartthings.com/t/aqara-g4-camera-popup-not-loading-on-neo-g7-tizen/309033 (Ring/2018-2021 claim comes from a search snippet of Samsung pages, not opened.)
  - An HA camera-to-Samsung push has no confirmed working method. https://community.home-assistant.io/t/notifications-video-stream-on-samsung-tv/559104
- Not found by me, so UNVERIFIED: in-browser emulators, smart-light sync, generative-art screensavers, phone-as-remote web apps, LLM concierge examples.
- Impossible without root: overlays or PiP on top of other apps. A sideloaded app has to be in the foreground to draw anything.

**Surprises / contradicts assumptions**
- The Samsung TV Plus M3U playlist at i.mjh.nz is gone (404). Only the EPG remains hosted; you now run a Docker container for playlists.
- The Samsung TV Plus playlists were hit by a Warner DMCA in 2024 (see section 1).
- YouTube ads can be handled from a PC via iSponsorBlockTV, with nothing installed on the TV.
- Moonlight and Steam Link are both likely unavailable on a 2019 TV.
- DEEP_LINK reportedly fails on newer TVs, and no verified Prime Video or Max deep-link format exists.
- The launcher hack is documented only for roughly 2020 and later TVs.

## Follow-up measured on this TV (not part of the agent's report)

Deep-link payloads for YouTube, Netflix, Prime Video, HBO Max and Freevee were later read straight off this TV's own home feed — see `backup/2026-11-16/apps-home.json` and section 1 of the findings. Launching them from our own app is still untested.
