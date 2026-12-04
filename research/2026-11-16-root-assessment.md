# RU7100 root assessment — 2026-11-16

Conclusion: root remains an experimental possibility, but neither cited toolkit establishes compatibility with this TV. The previous proposal's categorical exclusion was too strong; the pasted research's confidence in compatibility was also too strong. No TV commands, installs, setting changes, or exploit attempts were performed during this review.

| Target detail | Evidence |
|---|---|
| UN43RU7100FXZA, `19_MUSEL_UHD_BASIC` | Saved `backup/2026-11-16/device-info.json` |
| **Firmware `T-MSLAKUC-1510.0`** | Owner read from TV and supplied in chat on 2026-11-16; normalized capitalization |
| Tizen 5.0, ARMv7 | Saved `sdb-capability.txt` |
| SDB daemon 2.2.31; plugin `3.7.1_TV_REL` | Saved `sdb-capability.txt` |
| Developer Mode enabled; prior SDB connection accepted | Saved identity and SDB handshake |
| Ordinary shell/root disabled | Saved capabilities; does not establish whether an exploit works |

The original LAN API response says firmware `Unknown`. Preserve that raw response: the firmware above is a separate owner observation, not an API measurement.

The folder contains discovery/snapshot scripts and research, with no launcher implementation or exploit tool staged. All eight snapshot JSON files parsed; the snapshot contains 14 visible apps, 14 icons and 262 SDB app-list entries. Those entries are not necessarily 262 independently removable packages. The `backup` is an inventory, not a restorable firmware image: it cannot undo arbitrary system changes or restore app logins. The pairing-token file was present; its contents were not needed for this review.

The new research needs these qualifications:

- **The SDB vulnerability is real, but it is not itself proof of root.** Bishop Fox disclosed SVE-2025-50109 / CWE-78 on February 24, 2026. It demonstrated command execution on Tizen 5.5, 7, 8 and 9; 5.0 was not tested. Developer Mode and the configured host address are prerequisites. Other SDB-capable releases were suspected, not demonstrated. The advisory does not claim a privilege-escalation result. [Original advisory](https://bishopfox.com/blog/samsung-tizen-os-version-through-9-0)
- **There is relevant negative evidence.** A 2019 Q60R owner reports injection rejection with Tizen 5.0, daemon 2.2.31 and plugin `3.7.1_TV_REL`—matching our reported software versions. This is a different platform, so it lowers confidence without proving the RU7100's result. [Original issue #22](https://github.com/chris-ritsen/samsung-tv-root/issues/22)
- **The root stage has additional requirements.** Upstream distinguishes model-specific kernel routes from the archive route, which requires a capability-bearing Samsung `dotnet` and a signed-archive launcher. Its `archive-root probe` actually attempts root and stages files; it is not a passive check. Temporary root and UEP bypass are separate outcomes. Volatile privileges do not make persistent filesystem writes disappear after reboot. [Upstream README](https://github.com/chris-ritsen/samsung-tv-root)
- **No exact-model root result was found.** The compatibility record does not list UN43RU7100FXZA / `T-MSLAKUC-1510.0`. Some older sets reject the initial injection; others lack the required executable. A `DotnetPolicyChecker` app in our inventory and `netcoredbg_support:enabled` do not prove the needed runtime, path or capabilities. Selecting a QN90 profile or forcing a runtime does not resolve missing prerequisites. [Compatibility record](https://github.com/chris-ritsen/samsung-tv-root/blob/master/docs/user/COMPATIBILITY.md)
- **Untethered root adds persistent changes.** The fork reports its current boot hook on a Q60B, Tizen 6.5, and replaces a writable vendor startup script. This does not establish RU7100 support or make persistence a suitable first test. [Fork README](https://github.com/levkropp/samsung-tv-root-untethered)
- **A separate 2019 USB route exists, but covers another family.** Luminger reports a hardware-tested chain on GQ65Q70RGTXZG / `T-MSMDEUC-1500.9`. Its compatibility document covers MSM and other named families, with no MSL result. Our TV is MUSE-L / MSLAKUC, not that tested MUSE-M / MSM target. No compatible USB image is established for this set. [USB compatibility record](https://github.com/Luminger/samsung-tv-usb-root/blob/main/docs/FIRMWARE-COMPATIBILITY.md)

The broad update-domain advice should not become a router-wide rule. We have no traffic evidence that those suffixes isolate firmware updates on this TV. The maintained Samsung tracking list uses specific hosts under `samsungcloudsolution.com` and `.net`; it is not a firmware freeze guarantee. Any future filtering should target this TV, use query logs, and verify streaming and Apps still work. [Maintained list](https://raw.githubusercontent.com/hagezi/dns-blocklists/main/wildcard/native.samsung-onlydomains.txt)

The claim about recovery also needs precision: Samsung provides USB firmware updates, but that does not establish recovery from an unbootable OS or permit downgrading. No RU7100 unbrick procedure has been verified here. [Samsung USB update instructions](https://www.samsung.com/us/support/answer/ANS10002051/)

One useful correction to the earlier launcher research: AeroTizen now lists a 2019 RU8000 / Tizen 5.0 as launching successfully, with Home return and cold boot unknown. That improves evidence for trying a lightweight launcher on this generation, while leaving RU7100 compatibility unresolved. [Launcher compatibility](https://github.com/helalaou/AeroTizen/blob/main/docs/tv-compatibility.md)

**Result, 2026-11-16 (step 2 below, run at owner's request):** `scripts/sdb-shell-check.py --test-execution` returned `NO_EXECUTION_EVIDENCE`. Capability and `getappinstallpath` queries succeeded (0.02–0.08 s, normal output); all six injection requests — three `/bin/true`, three `/bin/sleep 2` — closed in under 0.02 s with empty output. No delay, and no installer error text either, so the daemon dropped the request before the installer ran: command rejection, not transport failure. Matches the Q60R report (issue #22, same daemon/plugin versions). One published pattern tested; other routes were not. Steps 3 onward do not apply. Report: `diagnostics/sdb-check-20261117T044630959754Z.json`.

Recommended next sequence:

1. Use this exact firmware identity for any further compatibility work; do not substitute MSM or QN90 payloads based on model year.
2. If pursuing root, first prepare a bounded command-execution check with no root chain, package removal, boot hook or configuration edits. A negative result must distinguish transport failure from command rejection. This check has not been run.
3. Only if shell execution is established, inspect identity, firmware/build, runtime paths and file capabilities before selecting a root route.
4. Treat improved usability as its own test: measure Home responsiveness, app launch times and freezes. Package names alone cannot establish what is running or causing slowness. Prototype a launcher and reversible filtering before mass debloating; preserve working 4K/HDR playback as an acceptance criterion.

This review verifies the root-related sources and the saved baseline. It does not revalidate every product price, specification or unrelated claim in the earlier reports.
