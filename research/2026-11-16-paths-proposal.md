# Paths proposal — 2026-11-16

Review addendum: [root assessment](2026-11-16-root-assessment.md) supersedes the root-related exclusions below. Ordinary SDB root being disabled does not rule out exploits; compatibility with this RU7100 / `T-MSLAKUC-1510.0` remains unproven. The proposed paths have not been implemented.

Status: proposed, no decision made. Nothing on the TV has been changed.

Evidence: `2026-11-16-findings.md` (condensed, with sources) and `raw/` (full reports).
Speed, effort and WOW ratings below are expectations, not measurements.

## Where things stand

- **TV:** UN43RU7100FXZA (2019, Tizen 5.0) at 192.168.1.77 on Wi-Fi. Developer Mode is on with Host PC IP 192.168.1.88 — the PC's Ethernet address; the TV cannot see a Tailscale address. The PC reaches the TV's debug bridge and LAN API without Tizen Studio.
- **Baseline snapshot:** `backup/2026-11-16/`. Not capturable on a locked retail TV: firmware image, picture settings, app logins. To complete the baseline by hand, photograph Picture > Expert Settings and Support > About This TV.
- **Found on the set:** ACR, analytics and ad-player services are part of the system package list; app storage is 77% full (222 MB free of 946 MB); app Auto Update is on.
- **Replacing the OS is out.** There is no supported route and the debug bridge has root disabled. A public exploit for redirecting the Home button exists for 2020+ sets; it was not researched further (safety filters stopped that research) and is not part of any path.
- **Speed ceiling:** a custom home screen can be fast, but Netflix, YouTube and the other stock apps still run on the 2019 chip. Only an external box changes in-app speed.
- **Samsung TV Plus** is Samsung's own aggregator, not a wrapper. One source says rival free services carry most of the same channels (no per-channel check done). Its streams can be played outside Samsung's app through unofficial playlists.

## The four paths

| | A. Detox | B. Custom shell on TV | C. Box, TV as dumb panel | D. Custom shell + PC brain |
|---|---|---|---|---|
| What | Stock UI with junk off, DNS filter on the PC | Our own home-screen app that launches the stock apps | Apple TV 4K ($299) or Google TV box ($60–150) with a custom launcher | B built to be portable (TV now, box later), with the PC doing the heavy lifting |
| Home-screen speed | Same | Fast | Fastest | Fast; fastest with a box |
| In-app speed | Same | Same | Fast | Same; fast with a box |
| Ads and tracking | Mostly gone | Mostly gone | Gone on the TV (offline); on the box it depends on the launcher | Mostly gone |
| 4K/HDR | Kept | Kept | Kept (HDR10+ depends on the box) | Kept |
| YouTube ads | Auto-skip/mute from the PC | Same, or TizenTube (shaky on 2019) | SmartTube, Google box only | Same as the screen used |
| AirPlay | Built in | Built in | Native on Apple TV; third-party apps on Google boxes | Built in |
| Cost / effort | $0 / an evening | $0 / first version in days | $60–299 / an hour | $0 / incremental |
| WOW | 2 | 7 | 4 | 11 |

### A. Detox

1. **TV settings:** Viewing Information Services (ACR), interest-based ads and voice services off; firmware and app Auto Update off; unused apps deleted.
2. **DNS filter:** AdGuard Home on the always-on PC with the hagezi Samsung list plus the `adgrx.com` ad domains. DNS is set by hand on the TV. Allowlist from the query log; blanket-blocking `samsungcloudsolution.*` breaks the app store.
3. **YouTube:** iSponsorBlockTV on the PC auto-skips and mutes ads; nothing is installed on the TV.

Open points: whether this TV honours a manual DNS setting (the query log will show it); 2019 menu paths vary between sources; any speed-up from blocking is anecdotal; preinstalled apps cannot be deleted from the menus; blocking firmware updates by DNS is reported flaky. Everything here is reversible.

### B. Custom shell on the TV

Our own Tizen web app as the home screen. It launches the stock apps, so their DRM and 4K/HDR are untouched. It is pinned first on the Home row, with "Start with Smart Hub Home" off and "Autorun Last App" on. Free live TV is played by the app itself.

Existing work to build on: Glass Home and AeroTizen, both MIT-licensed launchers for Tizen. Neither lists a 2019 / Tizen 5.0 test. This TV's own home feed already supplies personalized rows for YouTube, Netflix, Prime Video, HBO Max and Freevee with deep-link payloads (`backup/2026-11-16/apps-home.json`).

Needs Samsung's command-line tools and probably a certificate tied to a Samsung account.

### C. External box, TV as dumb panel

- **Apple TV 4K (2026), $299:** fastest, no home ad rows known, native AirPlay, HDR10+ and AV1. No custom launcher and no sideloading, so no ad-free YouTube client.
- **Google TV box — onn 4K Pro 2026 ($60) or Google TV Streamer (about $100–150):** a custom launcher (Projectivy) removes home ads, SmartTube gives ad-free YouTube, AirPlay only through third-party apps. HDR10+ is listed for the Streamer and unverified for the 2026 onn.
- **Avoid:** Shield TV Pro ($300, no AV1, not on the HDR10+ device list) and Fire TVs running Vega OS (no sideloading).
- **TV side:** network off, boot to the HDMI input, HDMI-CEC so one remote does power and volume. Nag behaviour when offline is unverified.
- **Bonus:** Netflix delivers HDR10+ only to AV1 devices. This TV has no AV1, so only a box can get Netflix in HDR10+.
- **Ruled out:** a custom Linux HTPC. Paid services cap at 1080p with no HDR there.

### D. Custom shell + PC brain

B's shell written as a portable web app — on the TV today, on a Google TV box or any browser later — with the always-on PC doing the heavy lifting: feed aggregation, free-TV playlists and guide, phone remote, concierge, DNS filter, and automation through the TV's LAN API. Built in increments; A is its first increment.

## Limits of B and D on this TV

- The Home button stays Samsung's. The shell relaunches itself or is reached from the app row.
- The browser engine is Chromium 63: no `backdrop-filter` (no live blur), no ES modules, no WebAssembly. The UI renders at 1080p and must be hand-tuned for this chip.
- Nothing can draw on top of other apps, and the shell's JavaScript pauses while it is hidden.
- Ads stitched into streams (free channels, Prime and Netflix ad tiers) cannot be blocked by DNS.
- Preinstalled apps stay installed.

## WOW menu (for D)

| Idea | How it would work | Status |
|---|---|---|
| For-You wall | Every service's picks on one screen, one click to the title, fed by the TV's own home feed | Feed captured; launching payloads from our app untested |
| Free-TV wall | Instant-zap channel grid with a guide, no Samsung app; streams from a self-hosted playlist generator | Unofficial playlists; DRM channels missing; guide covers about 6 hours |
| Ad-break muting | The player or a PC proxy spots ad breaks in free channels and mutes or covers them | Experimental; no existing project found |
| Claude concierge | Say "funny, under 90 minutes" by phone or voice; the PC picks a title and opens it in the right app | Needs a where-to-watch data source (terms not researched) |
| Phone remote | Web page served by the PC with a real keyboard, driving the TV's LAN API; reachable anywhere over Tailscale | LAN API verified on this TV (app list, pairing) |
| Ambient mode | Generative art, photos, weather and calendar; morning brief on wake | Must fit Chromium 63; WebGL on 2019 unverified |
| Spy scoreboard | Live count of blocked Samsung phone-home requests from the DNS filter | Needs path A's DNS filter |
| Local 4K HDR library | Films served from the PC at higher bitrates than any stream | HDR output from a homebrew player unverified |
| Camera or doorbell takeover | The PC switches the TV to the shell's camera view, then reopens the previous app | By app switch, not overlay; untested |
| Self-healing | Nightly reboot and a freeze watchdog using a roughly $10 smart plug | Plain automation |
| Bias lighting | Screen-synced backlight from a camera kit, about $120–150 | Camera kits work with built-in apps; HDMI sync boxes do not |
| Game streaming | PC games on the TV | Only with a box; Moonlight needs Tizen 5.5+ |

## Unknowns to test on this TV before committing to B or D

1. Which certificate the TV accepts: the legacy public Tizen one or a Samsung account one (reports conflict).
2. Whether a sideloaded app survives a reboot and a firmware update, and whether Developer Mode stays on.
3. Whether "Autorun Last App" works for a sideloaded app on a 2019 set.
4. Whether our app can launch the stock apps and pass the captured deep-link payloads.
5. Whether Samsung TV Plus can be launched from our app (one report says no).
6. Whether a small in-package service runs with a free certificate (Glass Home does this on other model years).
7. HDR output and 4K from the built-in player in a homebrew app (HLS has no HEVC on this TV, so 4K needs DASH).
8. Real frame rate of an animated UI on this chip.
9. TizenTube's old-TV build on Tizen 5.0 (open issues; HDR unverified).
10. Whether the TV honours manual DNS, and the gateway's model. **Answered 2026-11-16: yes.** With IP automatic and DNS manual (192.168.1.88), the TV's queries arrive at AdGuard Home (44 in the first minute, 17 blocked). Whether it also uses any hardcoded resolver is not yet checked.

## Recommendation

**A now, then D.** A is free, reversible and removes most ads and tracking in an evening. D then delivers the custom experience without risking 4K/HDR, because playback stays in the stock apps, and its shell carries over to a box if in-app slowness remains the real pain. C is the only path that fixes in-app speed.

## What the next step needs from you

- OK for downloads: Samsung's command-line tools (Tizen Studio 6.1 or the VS Code extension) and AdGuard Home.
- A Samsung account sign-in, done by you, for the app certificate.
- OK for each change on the TV (settings, DNS). Each will be asked with specifics first.
