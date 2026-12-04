# Raw research 6 — Direct lookups

- Date: 2026-11-16
- Lookups done directly rather than by a research subagent: two web searches and three page fetches.
- The page summaries come from a fetch tool that summarizes a page with a small model. Treat them as secondary and check the page before relying on a detail.

## 1. Apple TV 4K (2026) — web search

- Announced Oct 13, 2026; pre-orders the same day; available from Nov 13.
- One configuration: 128 GB with Ethernet, $299.
- The 2022 model's prices had recently risen: 64 GB from $129 to $199, 128 GB with Ethernet from $149 to $249.
- Still capped at 4K 60 fps. Dolby Vision, HDR10+, HDR10, HLG, Dolby Atmos.
- A19 chip: up to 50% faster CPU and up to 2x faster GPU than the previous generation.
- Pre-launch rumour pages (A17 Pro chip, spring 2026 launch) turned out wrong.

Results returned (the search summary did not tie each claim to one link):

- https://www.apple.com/si/newsroom/2026/10/apple-unveils-the-new-apple-tv-4k/
- https://innovation-village.com/apple-tv-4k-2026-announced-a19-chip-hands-free-siri-and-299-price-tag/
- https://unbox.ph/gadget/2026-apple-tv-4k-whats-new/
- https://www.aftvnews.com/?p=46896
- https://tidbits.com/?p=75961
- https://www.macrumors.com/guide/2025-apple-tv/
- https://9to5mac.com/2026/08/13/new-apple-tv-4k-2026-release-date-features-price/ (pre-launch, outdated)

## 2. Latest firmware for UN43RU7100FXZA — web search

- Nothing found. No result lists a firmware version for this model or for a "T-MSLAKUC" build. That build name was my guess at the firmware family, not a confirmed fact.
- Results were Samsung support pages for other regional RU7100 variants (for example https://www.samsung.com/uk/support/model/UE43RU7100KXXU/). Firmware releases differ by region.
- The TV's LAN API reports `firmwareVersion: "Unknown"` (`backup/2026-11-16/device-info.json`).
- To read it: Settings > Support > Software Update, or About This TV, on the TV itself.

## 3. Glass Home — page summary

Source: https://github.com/victaphu/glass-home-samsung-tv

**What it is:** a minimal, Apple-TV-style home screen for Samsung Tizen TVs. The TV itself serves a small password-protected website for uploading photos and adding shortcuts from a phone.

**Features**
- Full-screen nature photos that crossfade every 45 seconds with a slow drift. Twelve bundled CC0 photos mixed with your own, shuffled once a day.
- A frosted-glass dock of apps, then website and YouTube shortcuts, then a + tile. HDMI inputs and Live TV can also be dock tiles.
- Clock, date, optional weather (7-day forecast via Open-Meteo, no API key).
- Screensaver after 3 minutes idle; evening dimming.
- Phone website for uploads (HEIC supported, photos resized on the phone) and shortcut management.
- Remote: arrows to move, OK to open, hold OK to rearrange or hide.
- Configured in `app/js/config.js`. Optional custom logo via `scripts/use-logo.sh`.

**Tech stack**
- Frontend: plain HTML, CSS and JavaScript. No framework.
- Service: Node.js Tizen web service in the same package. Development targets Node 22, code stays within the Node 12 API; the tested TV runs Node 16.
- Build/install: `scripts/build.sh` and `scripts/install.sh` using Samsung's Tizen SDK command-line tools. No bundler named.
- Tests: shell and Node scripts plus a headless Chromium UI test; GitHub Actions on macOS with Node 22.

**App launching and deep links**
- Dock apps are found by Tizen app ID, then by name.
- `smartHubLaunch: true` opens apps through Samsung's own launcher, trying each listed store ID and hiding photos while they start. Meant for apps that will not open from the dock, seen on 2017–2020 TVs.
- YouTube shortcuts use the plain `watch?v=` link by default. The documented PAYLOAD deep link is also supported, with a switch between forms. The page says the PAYLOAD form "lost the video at YouTube's 'Who's watching?' screen."
- HDMI inputs use `tizen.tvwindow.setSource`, then open Samsung's TV viewer (`org.tizen.tv-viewer`). Needs the public `tv.window` privilege.
- Websites open in Samsung's browser. The page notes this "wasn't tested on a TV yet."

**Home button and autorun**
- The Home button still opens Smart Hub. The page says: "It does not replace Samsung's Home screen."
- Workaround: pin Glass Home first on the Home row, turn "Start with Smart Hub Home" off, turn "Autorun Last App" on.
- Other projects (CleanFrame, Arn0) change what Home opens by rewriting undocumented settings. The page warns that "a firmware update can undo or break it."

**Tested TVs (as reported by users)**

| TV | Year | Tizen | Notes |
|---|---|---|---|
| Samsung S85F | 2025 | 10 | |
| Samsung Q70C | 2023 | 8 | The TV it was built on |
| Samsung S95B | 2022 | 6.5 | HDMI and Live TV tiles tested here |
| Samsung Q80A | 2021 | 6.0 | |
| Samsung QN90A | 2021 | 6.0 | Needed CSS fixes from #5, now included |
| Samsung Q77T | 2020 | 5.5 | Photo website works; YouTube, Netflix and Prime Video needed a local fix |
| Samsung Q70T | 2020 | 5.5 | Service runs on Node 4.4.3; fallbacks in `app/service/compat.js` |
| Samsung TU8000 | 2020 | 5.5 | Photo service included |
| Samsung NU6900 | 2018 | 4.0 | Needs `photoService: false` and `smartHubLaunch: true` |

A 2017 MU7000 (Tizen 3.0) also reportedly runs it, with two changes not yet in the repository. No 2019 / Tizen 5.0 entry.

**Signing and certificates**
- Developer Mode on the TV.
- A free Samsung developer certificate for your TV, which needs a free Samsung account and one browser sign-in.
- "A signed package only installs on the TV it was made for," so there is no ready-made download.
- Setup needs a computer and "about an hour the first time."
- With the free certificate, "the service can't start itself at boot," so the app starts it when it opens.

**Performance notes**
- The app keeps the last answer from the service, so it still works if the service is down.
- Upload limits: up to 300 photos and 500 MB total.
- No benchmarks or memory/CPU measurements in the repository.

**Limitations (quoted)**
- "A big OS upgrade can delete it."
- "The photo website is plain HTTP on your home network."
- "Each was tested on one TV, and a firmware update can undo or break it."
- "Reported working on Samsung TVs from 2018 to 2025 (Tizen 4 to 10)."

**Licence and stats:** MIT. 267 stars, 40 forks, 2 open issues, 4 open pull requests, 19 commits on main. No release; last commit date not shown.

## 4. AeroTizen — page summaries

Source: https://github.com/helalaou/AeroTizen (fetched twice with different questions; the wiki URL resolves to the repo's docs list)

**What it is:** a home screen (launcher) for Samsung TVs that puts favourite apps and HDMI inputs in one place. An `aerotizen` command-line tool installs it from a computer. The repo also includes debloat tools and DNS blocklists. MIT-licensed, "not affiliated with Samsung."

**Features (as described)**
- Launcher layout based on LTvLauncher, with favourite apps, Continue Watching and inputs.
- A browser demo using arrow keys, Enter and Escape as the remote (sample data only, no TV control).
- CLI commands: `discover`, `status`, `certs`, `install launcher`, `home backup`, `home apply`.
- Settings guidance for reducing ads and tracking, plus DNS blocklists (a `dns/` folder; lists not named on the page).
- Optional root setup and recovery; remapping or disabling remote app buttons.
- Remote-control and debloat tooling (package list credited to samsung-tizen-tv-debloat).
- App artwork is read from Samsung's cache on each TV, not bundled or downloaded.

**Tech stack:** not stated. The file list (`vite.config.mts`, `tsconfig.json`, `eslint.config.js`, `playwright.config.cjs`, `package.json`, `pyproject.toml`) suggests a TypeScript frontend built with Vite, tested with Playwright, plus a Python component. Inferred, not stated.

**Home button, autorun, HDMI**
- Native Home (preferred on compatible TVs): "The TV sends Home presses directly to AeroTizen." Setup also tries to open AeroTizen at power-on. The page calls it "experimental." Setup: run `home backup` before opening AeroTizen and keep the whole backup folder, preview with `home apply`, then `home apply --yes`, then power-cycle the TV for 60 seconds. Restore the original settings before uninstalling. Reported not to work on Tizen 10.
- Watcher (default): it "reopens AeroTizen when it detects a return to Samsung Home." Some apps can leave you on Samsung Home; the page says to "Use Back or open AeroTizen from the Samsung app row."
- Both modes work without root.
- HDMI switching mechanics and how Continue Watching gets its data are not described on the page (see `docs/launcher.md` in the repo).

**Supported TVs:** model years are not listed on the page. It points to `docs/tv-compatibility.md` and a community "Report what works on your TV" issue template. Nothing about 2019 or Tizen 5.0.

**Signing and certificates**
- Needs a Samsung account, a computer on the same network, and Developer Mode (enter `12345` in Apps, set Host PC IP, then power-cycle the TV for 60 seconds).
- `certs` opens a Samsung sign-in in the browser. The CLI "downloads, verifies, signs, and installs" the latest stable launcher.
- Keep the certificates for future updates.

**Limitations (quoted)**
- "Native Home is experimental and requires the steps below."
- "Some apps, including YouTube and Prime Video, can leave you on Samsung Home."
- "This project isn't affiliated with Samsung. Use it at your own risk."

**Versions and stats:** CLI 3.0.0, launcher 2.7.0. 111 stars, 42 forks, 25 open issues, 8 open pull requests, 222 commits. No dates shown. No performance notes for older TVs.

**Docs listed in the repo:** `docs/tv-compatibility.md`, `docs/launcher.md`, `docs/manage-installation.md`, `docs/ai-setup.md`, `docs/diagnostics.md`, `docs/settings.md`, `dns/`, `docs/root-cli.md`, `docs/home-pc-flow.md`.
