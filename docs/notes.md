# Project notes

Working notes that used to be the root README, kept in full. Some are historical and out of date. For current deployment use [Home and Companion](home.md). Paths are relative to the repository root.

# Living Sky for Samsung TV

A remote-first home screen for a 2019 Samsung RU7100 running Tizen 5.0. The shell runs in TizenBrew. The Linux Companion serves the browser preview, private weather, DNS summaries, local videos and the opt-in power-on watcher.

## Current build · 0.6.0

| Part | How it works |
|---|---|
| Home | Five illustrated Gulf panoramas follow sunrise, sunset and weather. The TV composites the active scene once a minute. A few small CSS animations handle motion between changes. Back toggles the unobstructed sky, Up edits the dock, and Down in TizenBrew toggles autolaunch. |
| Home source | In TizenBrew, press Up twice from the dock, choose GitHub or Local, then press OK. GitHub is the default. Local loads the Companion inside Home and falls back to GitHub for the visit if the local screen fails to start. |
| Weather | Explore seven days of weather, two radar loops, Atlantic outlooks and an interactive 24-hour tide chart. The sky and sea conditions follow your selection. Only the Linux Companion reads the private location. |
| Asks | Home and Asks read the same per-device blocked DNS count for the local calendar day. Left and Right in Asks switch TVs. Other TVs can log requests without blocking them. |
| Media | Browse the read-only video mount, page through large folders, preview a frame and resume direct playback. The server generates thumbnails. The TV decodes the original video. |
| Linux | Docker Compose in `companion/` runs on the same machine as AdGuard Home. `brain/server.py` and the standalone analytics timer are legacy tools. |

See [the setup and verification guide](home.md) for private settings, media access, [source switching](home.md#switch-home-between-github-and-local), tests and release steps. The TV loads the TizenBrew module `BirchDesignLab/samsungTV@main` via `shell/boot.html`, which resolves a pinned commit. After the first release with the switch, a local Docker build can update Local Home without a GitHub push.

## Project history

The sections below record the original setup and experiments. For current deployment use [Home and Companion](home.md).

Status (2026-11-16): baseline snapshot taken, four paths proposed, root research reviewed. Owner reports firmware `T-MSLAKUC-1510.0`. SDB execution test run once: all six injection requests closed instantly with empty output while the ordinary query succeeded — the published pattern is refused on this TV (`diagnostics/sdb-check-20261117T044630959754Z.json`). Root via that route is closed. No implementation path selected or TV modifications made by this project.

## Open items (2026-12-04)

- TizenBrew is installed but not set up: on the TV, Apps > `12345` > Host PC IP = `127.0.0.1`, hold power to restart, open TizenBrew > TizenTube. Then check: does video play, are ads gone, does 4K/HDR work.
- TV Plus test block (`unified-ad-segment-cdn-ak-us-east-1.akamaized.net`): result at an ad break not yet seen. Blocked hits on that host in the query log mark the break times.
- AdGuard service restart-on-boot fix: unproven until this PC reboots once and the service comes back.
- Gateway: reserve 192.168.1.88 for this PC (owner; needs the access code).

## Earlier service layout (2026-12-05)

Everything the TV needs while it is on runs on the always-on Linux machine (192.168.1.90), not on this PC:

- DNS filter: AdGuard Home in `/opt/AdGuardHome` (`scripts/linux/install-adguard.sh`, needs sudo), answering on 192.168.1.90:53 for the TV only. TV DNS = 192.168.1.90. The Path A section below describes the earlier PC install; its Windows service is to be removed with `scripts\adguard\uninstall-service.ps1` (elevated).
- Helper: `brain/server.py` as systemd user service `samsungtv-brain` on port 8787 (`scripts/linux/install-brain.sh`): media, TV Plus launch, block count.

The Docker Companion superseded this helper. Keep the old service stopped while the container owns port 8787.

## TizenBrew module (2026-12-05, rough-in)

This repo is itself a TizenBrew app module: root `package.json`, added on the TV as GitHub module `BirchDesignLab/samsungTV@main`. TizenBrew only loads modules from public npm/GitHub through jsDelivr, so the TV sees a change only after a push (and the CDN may lag a branch; purge with `https://purge.jsdelivr.net/gh/BirchDesignLab/samsungTV@main/<path>`). The TV's Host PC IP is `127.0.0.1` for TizenBrew, so the sdb/deploy/inspect scripts do not work until it is set back.

| Part | Where | State |
|---|---|---|
| Home (Living Sky) | `shell/index.html` | Works on the TV. Store apps open through the TV's LAN API (`http://<TV address>:8001`; loopback is refused); built-ins like TV Plus (`org.tizen.tv-viewer`) go through the helper |
| Weather | `shell/weather/` | Four pages: Now, Radar, Tropics, Marine. Left/Right page, Up/Down alternate map, Back = Home. Works on the TV |
| Media | `shell/media/` + `brain/server.py --media <folder>` | Browse and play the PC's videos (`/api/media`, `/stream/`, Range). Helper runs on the Linux machine (192.168.1.90:8787, `scripts/linux/install-brain.sh`, systemd user service, paired with the TV). Reachable from the TV; playback untested (media folder empty) |
| On-TV brain | `service/brain.js` | Node service TizenBrew runs on the TV, loopback port 8788: `/ping`, `/launch?id=`. Tested on the PC only |

Design pass comes after everything runs. Typing into the TV's keyboard from the PC: `scripts/tv/send-text.py --wait 240 "text"`.

## Original research

- `research/2026-11-16-root-assessment.md` — latest review, confirmed firmware, corrections to the root claims, and next checks.
- `research/2026-11-16-paths-proposal.md` — the four paths, the WOW menu, the recommendation, and what to test first.
- `research/2026-11-16-findings.md` — condensed research with sources.
- `research/raw/` — the full reports: 1–5 from research agents, 6 from direct lookups.

## Layout

| Folder | Contents |
|---|---|
| `backup/2026-11-16/` | The TV before any change: identity, apps and versions, icons, home bar and feed, network services, open ports, debug-bridge dumps, photo of the Developer Mode screen |
| `research/` | Proposal, findings, raw reports |
| `diagnostics/` | Timestamped reports created when the owner runs the SDB shell check |
| `scripts/` | Everything used so far (below) |
| `config/` | Starting config for the DNS filter |
| `tools/` | Downloaded AdGuard Home (binary, live config, query log) |
| `secrets/` | Pairing token for the TV's LAN API |
| `netscan/` | Home network audit: report, interactive map, raw scan output |

## Scripts

| Script | What it does | Touches the TV? |
|---|---|---|
| `find-tv.ps1` | Scans the /24 for Samsung TV ports and prints the TV's identity | TCP connects and one HTTP GET |
| `backup-tv.py` | LAN snapshot: identity, app list, icons, home feed, UPnP/DIAL, full port scan | Read-only; first run needs Allow on the TV |
| `backup-sdb.ps1` | Debug-bridge half of the snapshot: capabilities, all packages, DUID | Read-only |
| `sdb-probe.py` | Minimal debug-bridge client used by `backup-sdb.ps1`; opens only the services named on its command line | Depends on the service asked for |
| `sdb-shell-check.py` | Self-run RU7100 capability check; optional fixed no-op/delay command-injection test; saves JSON | Default reads capabilities; `--test-execution` sends six bounded injection requests, without attempting root |
| `summarize-backup.ps1` | Prints a readable summary of a snapshot | No |
| `check-tooling.ps1` | PC network interfaces, installed tools, LAN neighbours | No |
| `convert-heic.ps1` | iPhone HEIC photo to JPG via ffmpeg | No |

Needs Python 3 with `websocket-client`, and ffmpeg for the photo conversion.

The new shell check needs only Python's standard library. From this folder, run
`python scripts/sdb-shell-check.py 192.168.1.77` for connection/capability checks.
Add `--test-execution` to test the published package-name injection with fixed
`/bin/true` and `/bin/sleep 2` commands. It supplies no package or root payload,
does not set up a callback or persistent shell, and stops on transport errors.
The TV may log the failed package requests. Timing evidence does not prove root.
Reports go under `diagnostics/` with UTC timestamps. Run against the TV on
2026-11-16 (both modes) at the owner's request; verdict `NO_EXECUTION_EVIDENCE`.

## Path A: DNS filter (chosen 2026-11-16; D comes later)

AdGuard Home v0.107.80 on this PC, answering DNS on 192.168.1.88:53 for the LAN. Web UI on this PC only: http://127.0.0.1:3000 (no login, not reachable from the network).

| Script (`scripts/adguard/`) | What it does | Admin? |
|---|---|---|
| `get-adguard.ps1` | Downloads the official release, verifies SHA-256, unpacks to `tools/AdGuardHome/` | No |
| `install-service.ps1` | Copies `config/AdGuardHome.yaml`, installs + starts the Windows service, adds two firewall rules (DNS in from the local subnet) | Yes |
| `check-adguard.ps1` | Status, loaded lists, block/allow spot checks, the TV's recent queries. `-Refresh` re-downloads lists | No |
| `uninstall-service.ps1` | Removes the service and firewall rules | Yes |
| `set-retention.ps1` | Sets how long the query log and statistics are kept (`-Days`, default 90) | No |
| `diagnose.ps1` | Read-only "why still ads" check: service + port 53, log/stats for 24 h and 7 d, TV presence, other DNS paths, blocklists | No (elevated shows more) |
| `fix-service.ps1` | Sets the service to delayed auto-start with restart-on-failure, starts it, then runs `diagnose.ps1`. Undo commands in its header | Yes |
| `set-rule.ps1` | Lists the custom rules; `-Add` / `-Remove` changes one and leaves the rest | No |

- 2026-12-04 **test rule** (8th custom rule, live only, not in `config/AdGuardHome.yaml`): `||unified-ad-segment-cdn-ak-us-east-1.akamaized.net^`, the Samsung TV Plus ad-clip host. Outcome on the TV not yet reported; if channels freeze at ad breaks, remove it with `set-rule.ps1 -Remove`. YouTube ads cannot be DNS-blocked (same `googlevideo.com` hosts as the videos).
- 2026-12-03: service found **stopped since 12-01 20:22**. It died ~9 s into the boots of 12-01 20:22 and 12-02 14:53 (System log 7034) and has no restart-on-failure, so nothing answers on 192.168.1.88:53 and nothing is logged from then on. Likely cause (crash log unread, needs admin): it starts before DHCP has given the PC 192.168.1.88 and cannot bind. Fixed 2026-12-03 with `fix-service.ps1` (owner ran it elevated): running, delayed auto-start, restarts on failure; not yet tested across a reboot. Log survived: 32,667 queries since 11-16 (32,648 from the TV, 20,915 blocked). Newest TV entry is 12-01 06:51, so the log has no TV data after that (TV off, or its DNS no longer points here: unread).

- Retention: query log and statistics keep 90 days (raised from 7 on 2026-11-22 with `set-retention.ps1`, so the first week from 11-16 is kept). The starting config says the same (`2160h`).
- Blocking: AdGuard DNS filter + HaGeZi Samsung Tracker + seven custom rules (adgrx, samsungads, samsungadhub, samsungtvads, samsungacr, two ACR hosts). `samsungcloudsolution.*` is not blanket-blocked: that breaks the app store.
- `config/AdGuardHome.yaml` is the starting config. After install, the live copy is `tools/AdGuardHome/AdGuardHome.yaml`, readable by Administrators only (AdGuard Home locks its folder).
- TV side: Network > IP Settings > DNS = 192.168.1.88. If this PC is off, the TV has no DNS; revert by setting DNS back to automatic.
- This PC's address is DHCP. Reserve 192.168.1.88 for it in the gateway or the TV's DNS setting will break when the lease changes.

## Path D · original prototype and TV measurements (2026-11-16)

Design: "Living Sky", Gulf Coast edition (2026-11-17; replaced "Quiet"). Big sky over flat Gulf water, styled on a Gulf Coast bay town: Southern live oaks (generated from their limbs: massive low-forking trunk, wide twisting limbs, low limbs sweeping toward the ground, airy leaf tufts) hung with Spanish moss: one big oak and a fishing pier on the left bank, a smaller oak and the white lighthouse (beam sweeps at night) on the right point, a bay bridge arch, a shrimp boat and a barrier island on the horizon. Moon drawn in its real phase; a few slow twinkling stars. The sky follows the real time of day (anchored to today's actual sunrise/sunset) and the real weather; clock in the sky, five apps in a dock on the water. No feeds. **Installed on the TV** as the app "Home".

| Folder | Contents |
|---|---|
| `shell/` | The home screen: a static web app (ES5, Chromium 63-safe, no build step). `js/sky.js` = sky + landscape engine, `js/shell.js` = dock, editor, weather, block count, `config.js` = app list, glow colours, defaults, `config.xml` = Tizen packaging, `icons/` = bundled app icons (`tvplus.svg` drawn here), `icon.png` = app icon (512x423, source `mockups/icon/icon.html`) |
| `shell/mockups/` | Earlier directions (A Marquee, B Wall, C Quiet); `wow/` = second round (Living Sky, Aurora, Spotlight); `renders/sky/` = the built shell in several times/weathers |
| `brain/` | Helper on the PC (later the Pi): serves the shell for preview, the block count (`/api/stats`) and opens apps on the TV; `feed.py`/`cache/` = the old picks feed, no longer shown |
| `scripts/tv/` | `deploy-shell.ps1` = package, sign, install, launch on the TV; `inspect-shell.py` = read state/console/frame times from the running app via the remote inspector |

The prototype fetched weather directly on the TV. Version 0.6.0 uses the Linux Companion for all location-dependent requests.

### On the TV

- YouTube ads (2026-12-04): DNS cannot block them, so TizenBrew v2.0.5 (`TizenBrewStandalone-Old.wgt`, SHA-256 checked) was sideloaded with `scripts\tv\install-tizenbrew.ps1`; TizenTube runs inside it. It needs the TV's Developer Mode Host PC IP = 127.0.0.1 plus a reboot; set it back to 192.168.1.88 before `deploy-shell.ps1` or any sdb script. Stock YouTube is untouched. Not yet confirmed on screen: that TizenTube plays, and 4K/HDR in it.
- Tooling: Tizen CLI 6.1 unpacked (not installed: the installer wants admin) from Samsung's signed `web-cli_Tizen_Studio_6.1_windows-64.exe` (download.tizen.org, in `tools/download/`) into `%USERPROFILE%\tizen-studio`, with a hand-written `sdk.info`. Data in `%USERPROFILE%\tizen-studio-data`.
- Signing: generic Tizen author certificate "homeshell" + Tizen public distributor (no Samsung account). The 2019 TV accepts it. Password in `secrets/tizen-author-password.txt`. Keep that file and `tizen-studio-data\keystore\author\homeshell.p12`: reinstalling the same app ID with a different author cert fails (you would have to uninstall first).
- Deploy after any change: `.\scripts\tv\deploy-shell.ps1` (TV on, Developer Mode on, Host PC IP = 192.168.1.88).
- The app is "Home" in the TV's apps list. It cannot replace Samsung's own home screen without an exploit (out of bounds); open it from Apps. "Autorun Last App" does not reopen it at power-on (owner tested, 2026-11-17). Possible later: the brain watches the TV's `PowerState` (`GET :8001/api/v2/`) and opens Home with `POST :8001/api/v2/applications/QuietHome0.Home` (tested, works) when it turns on; needs the PC/Pi running.
- Block count on the TV needs: `scripts\brain\allow-brain.ps1` run once from an elevated PowerShell, and the brain running with `python brain\server.py --host 192.168.1.88`. Without it the top-left pill just stays hidden.
- Measured on the TV (frame time, median, 2026-11-17 final): 17 ms (60 fps) for clear, partly cloudy, sunset and night; rain is borderline (17 ms alone, 30 ms in some runs). What cost frames and was removed: animated full-screen star layers (~40 ms; now baked into the sky with 4 small twinklers), film grain with blend mode (~7 ms), a second rain layer (~8 ms), drifting fog bands, clip-path on the beam. GPU memory is the other limit: when it runs out the TV silently skips parts of the screen (seen: unfocused icons missing, a blank block bottom-left), so layers that show nothing are set to display:none, not opacity 0, the landscape is split into three tight layers (left bank, horizon strip, right point) instead of one wide one, and only the focused icon has a reflection. Never use `-webkit-box-reflect` here: on this TV an element with it vanishes when its opacity changes (that was the disappearing-icon bug); the reflection is a flipped copy instead. Rule for future changes: never animate anything full-screen; measure with `inspect-shell.py` (see its docstring).
- Hard limits for any redesign (Chromium 63, weak 2019 chip, 1920x1080): ES5 only (no let/const, arrows, template strings, modules, fetch); no `backdrop-filter`, no flex `gap`, no WebAssembly; animate only `transform` and `opacity`, and only on small layers; no blend modes. Remote-first: arrows, OK, Back.
- Unverified: launching Samsung TV Plus from the shell (its app ID is a guess list in `config.js`), whether the TV's font has the thin clock weight (looked fine in the inspector's text, not seen on screen).

## Network audit (2026-11-17)

Read-only scan of the whole home LAN and of this PC. Start with `netscan/2026-11-17/report.md`; open `netscan/2026-11-17/network-map.html` in a browser for the interactive map (self-contained, no network requests).

| Script (`scripts/netscan/`) | What it does | Touches |
|---|---|---|
| `discover.py` | Finds every device on the /24: ARP sweep, ping, mDNS, SSDP, NetBIOS, WS-Discovery | LAN only, no logins |
| `gateway-pages.py` | Saves the ISP gateway's status pages (device list, Wi-Fi, firewall status, log) | GETs only, never sends the access code |
| `parse-gateway.py` | Turns those pages into `gateway.json` | No |
| `pc-firewall-rules.ps1` | Exports this PC's inbound allow rules and listening ports | Local, no admin |
| `pc-exposure.py` | Joins the two: which listening ports the LAN can reach | No |
| `build-map.py` + `map-template.html` | Builds the map from `inventory.json` (hand-curated from the raw results) | No |
| `external-check.py`, `external-check-ipv6.py` | Outside-in check: asks ifconfig.co / Globalping to connect back to the public IPv4 and to LAN devices' IPv6 addresses | **Sends outside the LAN**: owner's OK each time |
| `compare-scans.py` | Summarises nmap XML per host; with `--baseline` shows ports opened or closed since an earlier scan | No |
| `fix-pc-firewall.ps1` | Firewall cleanup for this PC (report findings P2, P4). Default is a dry run that lists the changes in `netscan/firewall-fix/plan-*.txt`; `-Apply` (elevated) disables or narrows rules after exporting the policy, `-Undo <file>` reverts. Not applied yet | Dry run: nothing. `-Apply`: this PC's firewall |

- Port and service scans used nmap 7.80 from winget (2019 build; crashes on its ARP sweep on Windows, hence `-Pn --disable-arp-ping -e eth1` in the recorded commands). Replaced the same night by nmap 7.993 + Npcap 1.90 from nmap.org: installer in `tools/download/nmap/` (signature + SHA-256 verified), installed under Program Files (x86), not on PATH, Npcap not restricted to admins. Exact commands are at the top of each `netscan/<date>/raw/*.nmap`.
- Nothing was changed on any device. Fixes are listed in the report and still open.
- `netscan/` holds MAC addresses, the public IP and a list of weak spots. Keep it out of any public repo.

## Take a new snapshot

Run from the project folder. The TV must be on, with Developer Mode on and Host PC IP set to this PC's LAN address (192.168.1.88, not the Tailscale one).

```powershell
.\scripts\find-tv.ps1
python scripts\backup-tv.py --ip 192.168.1.77
.\scripts\backup-sdb.ps1 -Ip 192.168.1.77
.\scripts\summarize-backup.ps1
```

Each snapshot goes to `backup/<today's date>/`. A second run on the same day overwrites the `backup-tv.py` files; `backup-sdb.ps1` keeps existing files unless given `-Force`.

## Notes

- `backup/` and `secrets/` hold device identifiers, personalized recommendations and a pairing token. Keep them out of any public repo.
- Not in the snapshot, because a locked retail TV does not expose them: firmware image, picture settings, app logins.
- Root/exploit compatibility has been reviewed; no exploit has been run. See the root assessment above. The snapshot is an inventory, not a firmware recovery image.
