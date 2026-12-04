# Raw research 2 — Network blocking, DNS, TV privacy settings

- Date: 2026-11-16
- Produced by a research subagent (web search + page reads). Saved as delivered; not re-verified. Only change: wildcard domain patterns are in code marks so Markdown shows the asterisks.
- UNVERIFIED = the agent found no source. Condensed version: `../2026-11-16-findings.md`.

## Questions asked

Context given: Samsung UN43RU7100FXZA (2019 RU7100, 43" 4K, US model; Tizen 5.0; Wi-Fi). Slow, freezes often, shows ads, keeps auto-updating and re-adding preinstalled apps the owner deleted. Home gateway at 192.168.1.254, probably an AT&T BGW320 (unconfirmed). Always-on Windows 11 PC on the same LAN. Goal: ads, tracking and forced updates gone while keeping YouTube, Prime Video, Netflix, HBO Max, AirPlay and Samsung TV Plus working in 4K/HDR.

1. Which domains do Samsung Tizen TVs use for (a) ads, (b) telemetry/analytics, (c) ACR / viewing-information tracking, (d) firmware OTA updates, (e) Smart Hub app auto-install/promotions? Point to maintained blocklists and say which are current in 2026.
2. What breaks when those are blocked — Smart Hub itself, the app store, Samsung TV Plus, AirPlay, time sync, sign-in? Which domains must stay allowed? Any known minimal "safe" allow/deny set.
3. Do Samsung TVs bypass local DNS (hard-coded 8.8.8.8, DNS-over-HTTPS, IP-literal connections)? Evidence for 2019 models specifically.
4. How to stop firmware auto-update and the re-adding of apps on a 2019 Tizen 5.0 TV: the settings toggles (exact menu paths) plus which domains to block. Downsides of blocking updates?
5. Full list of privacy/annoyance settings worth changing on a 2019 Samsung TV with exact menu paths.
6. Why 2019 RU7100 sets get slow/freeze and what measurably helps. Is there evidence that blocking ads/telemetry at the network level speeds up the UI?
7. DNS filtering for a single device when the ISP gateway does not let you change DHCP DNS: setting DNS manually on the TV, and the practical options — AdGuard DNS public, NextDNS, or AdGuard Home / Pi-hole on a Windows PC or a Raspberry Pi.

## Report

TV privacy/DNS research: 2019 Samsung RU7100 (Tizen 5.0), sources dated 2020–2026. Most evidence is forum anecdote. Nothing found is specific to the RU7100.

**1. Domains and lists**
- Ads: ads.samsungads.com, config.samsungads.com, events.samsungads.com, samsungadhub.com (ad./rd.), samsungtvads.com, rtb.adgrx.com, tvx.adgrx.com. https://gist.github.com/wassname/b594c63222f9e4c83ea23c818440901b, https://raw.githubusercontent.com/hagezi/dns-blocklists/main/wildcard/native.samsung-onlydomains.txt
- Blocking only rtb.adgrx.com and tvx.adgrx.com removed Smart Hub ads, one user reported (Oct 2023, anecdote). Same gist.
- Telemetry: gld.samsungosp.com, osb.samsungqbe.com, apu/bpu/cpu…zpu.samsungelectronics.com, samsungrm.net, devicelog.samsungcloudsolution.net, `prderrordump*.samsungcloudsolution.*`. https://raw.githubusercontent.com/hagezi/dns-blocklists/main/wildcard/native.samsung-onlydomains.txt
- ACR (US): log-ingestion.samsungacr.com, log-config.samsungacr.com, acr-us-prd.samsungcloud.tv, acr0.samsungcloudsolution.com. https://arxiv.org/html/2409.06203v1 (2024 IMC study; Samsung TV model/year not stated)
- Firmware OTA: samsungotn.net (incl. test.), otn.samsungcloudcdn.com, msecnd.net, samsungcloudsolution.net. SamyGO posts from 2021 on 2014 TVs, not 2019. https://forum.samygo.tv/viewtopic.php?p=109622
- Smart Hub app/promo infrastructure sits under `samsungcloudsolution.*`, samsungqbe.com and CloudFront. I found no clean source separating "promo" from "app store" domains. UNVERIFIED.
- Lists:
  - hagezi native.samsung: 201 entries, last modified 13 Nov 2026, so current. It is narrow and does not wildcard samsungcloudsolution.
  - Perflyst SmartTV.txt (the Samsung section carries a 2023 version tag): the repo's latest commits are Sept 2026, but those are LG/Google TV. The Samsung section is probably stale. https://api.github.com/repos/Perflyst/PiHoleBlocklist/commits?per_page=3, https://raw.githubusercontent.com/Perflyst/PiHoleBlocklist/master/SmartTV.txt
  - AdGuard's registry carries "Perflyst and Dandelion Sprout's Smart-TV Blocklist" (maintainer reply May 2024). https://github.com/AdguardTeam/HostlistsRegistry/issues/357
  - The wassname/johnrlive gists are community-maintained, mostly 2020–2023, and over-broad; do not use them whole.

**2. What breaks and what to allow**
- Blocking all of `samsungcloudsolution.*` breaks the app store/Apps. One user reported Samsung Apps and TV Plus broke (Feb 2022). Another still saw "apps don't work" in Sept 2025 while TV Plus still worked. https://gist.github.com/wassname/b594c63222f9e4c83ea23c818440901b
- Allow lcprd1.samsungcloudsolution.net: app downloads and the Smart Hub connectivity test failed until it was allowed. Another user said it still caused problems for them. Same gist.
- Allow time.samsungcloudsolution.net/.com: possible time-sync failure (2022 anecdote). It did not help on one NU7500. Same gist.
- Allow samsungcloudsolution.com for YouTube and Plex (2023). Block samsungqbe.com and CloudFront with care; one user reported app store failures. Same gist.
- Account login: whitelisting samsungcloudsolution.com did not fix it (2021). https://discourse.pi-hole.net/t/samsung-tv-apps-wont-open-with-pihole-on/29621
- Blocking the ACR hosts did not break anything in the reports I read. Evidence is thin.
- AirPlay is local mDNS/LAN, so DNS should not affect it. UNVERIFIED, no source.
- No published minimal safe set exists. The best-supported approach is hagezi native.samsung plus adgrx, then test and allowlist from the query log.
- Do not block the 4K/HDR streaming apps' own domains (Netflix, Prime, YouTube, HBO Max). YouTube ads cannot be removed via DNS. https://techjunctions.com/samsung-tv-ad-blocker/ (date unknown)

**3. DNS bypass**
- Claims of Samsung hard-coding 8.8.8.8 are anecdotal. How-To Geek (Sept 2026) names no brand or model and gives no evidence. https://www.howtogeek.com/pi-hole-wont-stop-your-smart-tv-from-spying-heres-what-actually-works/
- privacysmarthome.com guides assert Samsung/LG hard-coded DoH, but they are SEO-style pages with inconsistent dates. UNVERIFIED. https://www.privacysmarthome.com/guides/samsung-lg-smart-tv-doh-ip-domain-blocklist-matrix-2026/
- Pi-hole threads from 2020–2023 show Samsung TVs resolving through Pi-hole normally, so the TV does honour a manually set DNS in those reports.
- No 2019-specific evidence of bypass or DoH either way. UNVERIFIED. Check the query log for the TV's IP; zero queries means a bypass.

**4. Stop updates and app re-adding**
- Firmware toggle: Settings > All Settings > Support > Software Update > Auto Update (off). https://www.samsung.com/us/support/answer/ANS00062224/ Samsung notes it is greyed out while an app is running. Pre-2021 paths "may differ".
- App auto-update: Home > Apps > gear (Settings) > Auto Update off. Old manuals say Smart Hub > Apps Settings. https://www.samsung.com/ae/support/tv-audio-video/how-to-update-apps-on-samsung-tv
- Samsung says preinstalled apps cannot be removed. Preinstalled apps returning after a reboot or update is reported, but no cause or fix is established. https://developer.samsung.com/tv-seller-office/faq/application-update.html
- Samsung says TV Plus "cannot be fully removed" and deleted channels return. Delete them via Channel List > Edit Channels. A Smart Hub reset restores channels and signs you out of apps. https://www.samsung.com/in/support/tv-audio-video/how-to-use-tv-plus-on-your-smart-tv-projector-or-smart-monitor/
- Domain blocking of OTN is unreliable: SamyGO says "Blocking by url doesn't work you have to use DNS", and the Service Menu auto-update flag reset to ON. The Service Menu route is a hidden menu. https://forum.samygo.tv/viewtopic.php?p=109622
- Blocking msecnd.net and samsungotn.net triggered "no internet" in Smart Hub apps (SamyGO). Downsides: no security patches, and apps may eventually need a newer firmware. The app-compatibility point is UNVERIFIED.

**5. Settings (2019 paths conflict across sources)**
- Viewing Information Services (ACR): Settings > Support > Terms & Privacy (older name "Terms & Policies") > Privacy Choices. Also Interest-Based Advertising, Voice Recognition Services, Online Remote Management (revoke consent). https://reclaimthenet.org/turn-off-samsung-smart-tv-tracking/ (Jan 2019), https://www.malwarebytes.com/blog/news/2026/03/samsung-tvs-stop-spying-on-viewers-in-texas-heres-how-to-disable-acr-anywhere
- Alternative for 2018/2019: Settings > All Settings > General > About This TV, with individual consents (single source). Older sets: "SyncPlus and Marketing". https://www.tomsguide.com/tvs/your-samsung-tv-is-watching-you-how-to-turn-off-data-collection
- Autorun Smart Hub is "Start Screen Option > Start with Smart Hub Home" on 2022 sets. The 2019 path is UNVERIFIED. https://www.samsung.com/ie/support/tv-audio-video/2022-how-to-disable-autorun-smart-hub
- Autorun Last App: Settings > General > Smart Features (Samsung, model year unspecified). A forum post gives System > Expert Settings. https://eu.community.samsung.com/t5/tv/how-do-i-delete-or-block-bloatware-apps-on-smart-tv/m-p/851128

**6. Slowness**
- Device Care: Settings > Support > Device Care (2019 may say Self Diagnosis > Reset Smart Hub). Manage Storage clears per-app cache. Samsung says a Device Care scan clears cached memory. https://www.samsung.com/ca/support/tv-audio-video/how-to-use-the-device-care-on-my-samsung-smart-tv/
- Reset Smart Hub (PIN 0000) deletes app logins. https://www.samsung.com/ph/support/tv-audio-video/troubleshooting-tv-app-is-slow
- A UN58RU7100 had Smart Hub vanishing at startup in March 2026. Resets and a hotspot test did not fix it, and Samsung offered remote service. https://community.samsung.com/us/conversations/LED-and-OLED-TVs/Problem-with-Smart-Hub-disappears-after-startup-TV/us_3510228
- RAM/storage exhaustion on the RU7100 specifically: UNVERIFIED. Wired vs Wi-Fi benefit: UNVERIFIED (no source found).
- No benchmark shows network blocking speeds up the UI. Only anecdotes. https://www.webpronews.com/block-smart-tv-ads-with-pi-hole-for-faster-performance-and-privacy

**7. DNS filtering for one device**
- TV DNS: Settings > General > Network > Network Status > IP Settings > DNS Setting > Enter manually (2016–2019 sets). https://proprivacy.com/guides/change-dns-on-samsung-tv
- BGW320 cannot be pointed at your own DNS via DHCP: a BGW320-505 owner reported this (Feb 2025). The same thread's owner had Pi-hole DHCP working (gateway DHCP off). Not confirmed on other BGW320 variants, and guest Wi-Fi breaks. Model of your gateway UNVERIFIED. https://discourse.pi-hole.net/t/setting-up-pi-hole-dhcp-server-with-at-t-residential-gateway-with-guest-wifi-enabled/76779
- AdGuard DNS public (94.140.14.14 / 94.140.15.15): zero setup, but filtering is fixed and the default list is not Samsung-specific. https://adguard-dns.io/en/public-dns.html The free custom plan's caps are UNVERIFIED (sources conflict).
- NextDNS: free 300k queries/month, then it stops blocking. $19.90/yr Pro. Custom lists and allowlists. Logs would show whether the TV bypasses DNS. https://nextdns.io/pricing
- AdGuard Home / Pi-hole on the always-on PC: full control, allowlisting and per-client logs. Needs a static LAN IP. The PC must be on, or the TV loses DNS (anecdotal). A Pi is not required.

**Surprises / contradicts common assumptions**
- Perflyst's Samsung section is dated 2023; hagezi's list is the current one.
- Samsung hard-coded DNS is widely repeated but unsourced.
- Blocking OTN by DNS/URL is flaky, and the TV's auto-update flag reverts.
- "Block all samsungcloudsolution" breaks Apps. Use targeted blocks.
- Samsung says preinstalled apps and TV Plus cannot be removed.
- Speed-up from blocking is anecdotal.
