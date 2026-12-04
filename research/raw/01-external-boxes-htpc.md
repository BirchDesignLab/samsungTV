# Raw research 1 — External boxes, HTPC, bias lighting

- Date: 2026-11-16
- Produced by a research subagent (web search + page reads). Saved as delivered; not re-verified.
- UNVERIFIED = the agent found no source. Condensed version: `../2026-11-16-findings.md`.

## Questions asked

Context given: Samsung UN43RU7100FXZA (2019 RU7100, 43" 4K 60 Hz, HDR10/HDR10+/HLG, NO Dolby Vision, HDMI 2.0). Built-in Tizen platform is slow and full of ads. One option is to stop using the TV's software entirely: take it off the internet and drive it from an external device over HDMI. Hard requirement: no loss of 4K or HDR in streaming. Services: YouTube, Prime Video, AirPlay (from Apple devices), sometimes Netflix and HBO Max, plus free ad-supported live TV. Wants: dead simple, visually stunning, very fast UI, ad blocking where possible (especially YouTube), tempted by a fully custom build.

1. Current streaming boxes worth considering in late 2026 and how each scores on: 4K HDR10 and HDR10+ output (this TV has HDR10+ but no Dolby Vision), UI speed, home-screen ads, AirPlay receiving, custom-launcher support, sideloading, price. Cover Apple TV 4K (latest generation), Nvidia Shield TV, Google TV Streamer, Walmart onn 4K boxes, Fire TV (including the Vega OS change and sideloading/launcher restrictions), Roku, anything notable and new.
2. Android TV / Google TV customization in 2026: custom launchers (Projectivy, FLauncher, others) and whether they can fully replace the stock home; ad-free YouTube clients (SmartTube and successors — status, 4K HDR support); AirPlay receiver apps and their quality; impact of Google's 2026 developer-verification / sideloading restrictions.
3. Fully custom HTPC: what resolution/HDR do Netflix, Prime Video, Max, Disney+ and YouTube actually deliver on (a) Linux browsers/Kodi (Widevine L3), (b) Windows 11 (apps vs Edge, PlayReady SL3000, HDR), (c) anything else (Android-x86, Waydroid, ChromeOS Flex)? Any way a custom Linux box gets 4K HDR from the paid services in 2026? YouTube 4K HDR on Linux/Windows?
4. HDR10+ by service in 2026: which of Prime Video, Netflix, Apple TV+, YouTube, Max deliver HDR10+ and on which devices/codecs — and what that implies for a 2019 TV fed by an external box.
5. Making the Samsung a "dumb" display: on 2019 Tizen models, how to boot straight to an HDMI input, run with no network at all, and use HDMI-CEC (Anynet+) so one remote controls power/volume. Any nags when offline?
6. Bias lighting / Ambilight-style add-ons that work with 4K HDR sources: HDMI sync boxes, DIY HyperHDR/Hyperion + capture device + WLED, and camera-based kits that also work with the TV's built-in apps. Rough cost and gotchas.

## Report

Research report (today 2026-11-16). Search tool is weak and many pages were truncated or returned 403; items marked UNVERIFIED have no source. Some "sources" are SEO blogs and I flag them.

**Q1. Boxes, late 2026**

| Box | HDR10 / HDR10+ | UI speed | Home ads | AirPlay receive | Custom launcher / sideload | Price |
|---|---|---|---|---|---|---|
| Apple TV 4K (4th gen, A19, 8GB, HDMI 2.1, GbE) | Both, plus DV 8.1/5, HLG, AV1 | Fastest, Apple-class | No ad rows known (UNVERIFIED) | Native AirPlay is the platform. Apple's spec page doesn't mention it, but AirPlay is built into tvOS (general knowledge, UNVERIFIED here) | No launcher, no sideloading | $299 (128GB), shipped Nov 13 |
| Nvidia Shield TV Pro | HDR10+ not on the hdr10plus.org device list. No AV1, so no Netflix HDR10+ | Fast (benchmark leader per Lon.TV) | Stock Google TV/Android TV launcher | Third-party app only | Full: Projectivy, sideload | $299.99 since Oct 2. Base model discontinued. No successor announced |
| Google TV Streamer | DV, HDR10+, HDR10, HLG | Slower than the 2026 onn Pro | Yes, sponsored rows | Third-party app only | Projectivy works. Sideloading allowed | One report says price rose by $50 in Aug (about $150). Pricing sources conflict |
| onn 4K Pro (2026) | DV and HDR10 confirmed. HDR10+ UNVERIFIED for 2026 model. hdr10plus.org lists onn 4K devices generally | About 3x the 2024 model, faster than Streamer, slower than Shield | Yes (Google TV) | Third-party app only | ADB sideload works (BGR). Projectivy path UNVERIFIED on this unit | $60. 3GB RAM, 32-bit Android 14, 100Mbps Ethernet |
| Fire TV Stick 4K Max (2nd gen, Fire OS) | HDR10+ and DV | OK | Yes, heavy | Third-party app only | Sideload and Downloader work. Launcher support UNVERIFIED | About $45 on sale |
| Fire TV, Vega OS models | HDR10+ UNVERIFIED | n/a | Yes | n/a | No sideloading, no APKs | 4K Select, 2026 HD, and 2026 4K (new Oct 5, $59.99) |
| Roku (Streaming Stick 4K, Ultra) | Sources conflict on the stick. Ultra reportedly has DV and HDR10+ | Fast (UNVERIFIED) | Yes (UNVERIFIED) | Roku has AirPlay (general knowledge, UNVERIFIED) | No | New 4K and 4K+ sticks from $50 (headline only) |

- Apple TV: https://www.macrumors.com/2026/10/13/new-apple-tv-4k-announced/ and https://www.apple.com/apple-tv-4k/specs/ (HDR formats and AV1). The $299 price is at https://www.macrumors.com/2026/10/13/apple-tv-4k-is-now-even-more-expensive/. It is HDMI 2.1 but still capped at 4K/60 (ecoustics, via search summary, low reliability). It lacks DV2 and HDR10+ Advanced (https://www.mobiflip.de/neuer-apple-tv-4k-2026-ein-standard-fehlt/).
- Shield: https://9to5google.com/2026/10/02/nvidia-shield-tv-pro-price-hike/ and https://www.tomshardware.com/service-providers/streaming/7-year-old-nvidia-shield-tv-pro-gets-shocking-50-percent-price-hike-driven-by-ai-memory-shortage-chipmaker-axes-entry-level-shield-tv-as-component-prices-soar. The price rise is attributed to memory costs.
- Google TV Streamer: https://www.gearlive.com/news/article/google-tv-streamer-150-price-increase (the page itself returned 403). Successor only rumored.
- onn: https://blog.lon.tv/2026/05/10/new-onn-4k-pro-streaming-box-review-2026-version/ and https://www.bgr.com/2273951/new-4k-amazon-fire-tv-stick-still-runs-vega-os-disappointing/.
- Fire TV: https://www.aftvnews.com/these-are-the-fire-tvs-that-dont-support-sideloading-or-downloader-due-to-vega-os-replacing-fire-os/ (Oct 5, 2026). Fire OS (sideloadable): Stick 4K Plus, 4K Max, Cube, 1st-gen HD, Fire TV-built-in TVs. The 4K Max 2nd gen has support "through 2030" (https://www.aftvnews.com/?p=46863). Max price and HDR10+/DV: https://www.stuff.tv/news/amazon-fire-tv-stick-4k-max-lowest-ever.
- Roku: https://www.androidcentral.com/roku-updates-os-105-and-drops-new-4k-and-4k-streaming-sticks-50. Only the headline loaded.

**Q2. Android/Google TV customization**
- Projectivy is the most capable launcher. Reviews say it removes home-screen ads and feels faster (https://www.androidauthority.com/projectivy-launcher-android-tv-3684205/, Jul 2026). Google's stock launcher keeps running in the background (https://www.pulse.bot/consumer-tech/news/i-replaced-google-tvs-home-screen-with-a-launcher-app-and-i-cant-imagine-going-back-7cc1f718-aa8d-427f-a6df-73a2fd4fe495/).
- Projectivy needs an accessibility override. An AFTVnews piece advises installing it and similar apps via ADB (https://www.aftvnews.com/?p=44911). Others named: Kyu, AT4K, Monet (https://www.pcworld.com/article/3197435/cant-stand-google-tv-make-it-look-like-roku-instead.html). FLauncher: UNVERIFIED.
- Whether it fully replaces stock: UNVERIFIED beyond "Home button override".
- SmartTube is active: MIT licence, about 36k stars, built-in SponsorBlock, 4K/8K, 60fps, HDR only if the whole chain supports it. The Shield can't play YouTube's HDR format. It is not supported on Vega Fire TV, Tizen, or Apple TV (https://github.com/yuliskov/SmartTube). The dev's machine was infected with malware, so use only new-key builds from the official repo.
- AirPlay receivers on Android TV: AirScreen, AirPin, AirMirror, PigeonCast, and the open-source "AirPlay Server" (F-Droid) (https://f-droid.org/en/packages/io.github.jqssun.airplay/). There are no quality or latency benchmarks, and HDR/4K over AirPlay is UNVERIFIED. An Apple TV is the sure AirPlay path.
- Google developer verification: Google says it starts Sep 30, 2026 in Brazil, Indonesia, Singapore and Thailand, and goes global in 2027 (https://developer.android.com/developer-verification/guides). Google added an advanced-user flow and ADB still works (https://cordcuttersnews.com/google-eases-new-android-rules-to-allow-sideloading-of-apps-on-google-tv/). One report adds a 24h wait for the on-device flow (via search summary).
- It applies to certified devices (Shield, onn, Google). AFTVnews expects Google TV to be hit eventually and uncertified boxes to be unaffected (https://www.aftvnews.com/?p=45313, Aug 2025). SmartTube and Projectivy impact: UNVERIFIED. Install via ADB to be safe.

**Q3. Custom HTPC**
- Netflix's help page lists Linux Chrome, Firefox, Edge and Opera at 1080p max (https://help.netflix.com/en/node/23742). Several secondary sources say 720p, so Netflix's table is probably stricter than the 1080p listing. No HDR on Linux is stated.
- Windows: Edge 118+ and Chrome 117+ reach 2160p on Windows. Firefox and Opera reach 1080p. Mac Safari reaches 4K (same Netflix page).
- Chrome 4K on Windows arrived Aug 2026. It needs a Premium plan, HDCP 2.2, HEVC extension, GTX 1050+/RX 400+ and 7th-gen Intel or Ryzen (https://engadget.com/2240115/heres-what-youll-need-to-watch-netflix-in-4k-on-chrome). In Chrome, HDR/DV/HDR10+ reportedly stay unavailable (via search summary, https://www.digitaltrends.com/movies/chrome-can-finally-stream-netflix-in-4k-and-edge-just-lost-bragging-rights/).
- Edge and the Windows Netflix app reportedly keep 4K HDR. Netflix wants PlayReady SL3000 (secondary source, https://windowsreport.com/netflix-4k-not-working-windows-11/). Microsoft HDR needs a PlayReady hardware-DRM iGPU (https://support.microsoft.com/en-us/help/4040547).
- Prime Video: Linux is stuck at about 480-540p on Widevine L3 (https://en.linuxadictos.com/my-odyssey-to-see-prime-video-in-hd-under-linux.html, older). Windows browsers are "up to HD" per Amazon. I found no confirmation of Prime 4K on a Windows PC, so UNVERIFIED.
- Max: 720p on the HBO Max help page (https://help.hbomax.com/nz/Answer/Detail/000002521), possibly 1080p on newer pages. Disney+: no official figure found, UNVERIFIED.
- Kodi/Widevine on ARM: no 2026 figure found, UNVERIFIED. Android-x86, Waydroid and ChromeOS Flex 4K: UNVERIFIED. Custom ROMs generally fall to Widevine L3 (https://en.androidayuda.com/How-to-watch-Netflix-in-HD-and-4K-and-avoid-problems-with-Widevine-L1/).
- No 4K HDR on Linux from paid services in 2026: none found, but the claim is UNVERIFIED.
- YouTube HDR on Linux: Firefox on Wayland has HDR behind `gfx.wayland.hdr` and needs hardware VP9 Profile 2. It is buggy and compositor-dependent (https://hn.jakechampion.name/reader/https://mastransky.wordpress.com/2026/01/23/firefox-linux-in-2025). Windows Chrome/Edge YouTube HDR: UNVERIFIED.

**Q4. HDR10+ by service**
- Prime Video: all HDR titles carry HDR10+ metadata (https://hdr10plus.org/hdr10_faq/which-streaming-services-support-hdr10/). A Sep 1, 2026 release says thousands of titles are in "HDR10+ ADVANCED" (https://widescreenreview.com/news_detail.php?id=23674). Whether a 2019 set decodes ADVANCED: UNVERIFIED.
- Netflix: HDR10+ is AV1-only, launched Mar 2025, certified devices only (https://streaminglearningcenter.com/codecs/netflixs-hdr10-av1-finally-matching-hevc-for-premium-content-delivery.html). Older Shield lacks AV1 (via search summary).
- The Apple TV 4K lists AV1 and HDR10+ (apple.com specs). Apple TV+ HDR10+ is limited to originals and selected iTunes titles (hdr10plus.org). YouTube only preserves HDR10+ metadata from uploads. Max: not listed, UNVERIFIED.
- Implication: the TV is HDR10/HDR10+ with no DV, and the external box handles the decoding. A box that sends DV to a non-DV set should fall back to HDR10/HDR10+ (general behaviour, UNVERIFIED here).

**Q5. Samsung as a display**
- Path for 2017-2021 sets: Settings > General > Smart Features. Options are "Start with Smart Hub Home" (off means last source appears) and "Autorun Last App" (https://www.samsung.com/ae/support/tv-audio-video/use-autorun-start-screen-options-on-your-samsung-tv). Together these should boot to the last HDMI input, but Samsung doesn't say HDMI explicitly.
- Anynet+: General > External Device Manager > Anynet+ (HDMI-CEC). The box must support CEC too. Volume over ARC/eARC varies by device (https://engadget.com/2252825/how-to-set-up-hdmi-cec-samsung-tv). The RU7100's HDMI-ARC wiring: UNVERIFIED.
- Running with no network, nag or popup behaviour: UNVERIFIED. Users say taking the TV offline stops recurring popups (https://us.community.samsung.com/t5/LED-and-OLED-TVs/Pop-up-notification-every-2-hours-or-so-on-my-QN90B/td-p/3153763/page/8). Smart Hub errors 102 and similar appear when it tries to reach servers (https://smarthomestarter.com/how-to-fix-samsung-tv-error-code-102).

**Q6. Bias lighting**
- Hue Play HDMI Sync Box 8K: HDMI 2.1b, 8K60 and 4K120 passthrough, needs a Hue Bridge, and does not work with the TV's own apps. About $349.99 at launch (https://techradar.com/home/small-appliances/philips-hue-play-hdmi-sync-box-8k-review). HDR10+ passthrough is UNVERIFIED (one reseller says HDR10+/DV supported). The older 4K box is about $229.
- Govee AI Sync Box Kit 2: HDMI 2.1, 4K144 per Govee/Best Buy. HDR10+ passthrough is claimed by the maker and retailer but not independently tested. Saturation may drop in HDR (https://eu.govee.com/fi/products/govee-ai-sync-box-kit-2). The original kit was HDMI 2.0 (https://www.androidcentral.com/accessories/smart-home/govee-ai-gaming-sync-box-kit-review). Price: UNVERIFIED.
- Camera kits: Govee DreamView T1 Pro works with any source, including built-in apps, at about $120-150 with about 40ms latency (https://www.smarthomeexplorer.com/reviews/smart-entertainment/govee-dreamview-t1-pro, aggregator). Hue Play Gradient camera behaviour: UNVERIFIED.
- DIY HyperHDR: auto tone mapping, Windows/macOS/Linux/RPi, WLED supported, USB grabbers, 1080p P010 smooth on a Pi 4. Dolby Vision only via LLDV. HDCP/4K capture limits and cost: UNVERIFIED (https://github.com/awawa-dev/HyperHDR). A capture device usually can't read HDCP-protected streams (general knowledge, UNVERIFIED).

**Surprises / contradicts assumptions**
- A fresh Apple TV 4K (A19) shipped Nov 13 at $299 (a big jump from $129). The Shield Pro is now $299.99 with the base model dead and no successor.
- Chrome on Windows got Netflix 4K in Aug 2026, but without HDR. A PC is not a sure 4K HDR route.
- Netflix's own page says Linux gets 1080p, not 720p. Prime Video on Linux is still sub-HD per older sources.
- Google's verification plan was softened to an advanced flow plus ADB, not a ban. Vega Fire TVs (including the 2026 4K Stick) are the ones that block sideloading entirely.
- Fire Sticks sold as "4K" can be Vega, so check the OS version before buying.
- SmartTube is not "ad blocking". The app simply has no ad code. HDR needs the whole chain to support it.
