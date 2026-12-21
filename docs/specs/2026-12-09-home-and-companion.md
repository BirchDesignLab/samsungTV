# Home + Companion: one product for anyone (directions #7 + #5)

Status: draft for review, 2026-12-09. Lives in this repo until it's ready to split out.

## What it is

Two parts that ship together:

- **Home** (on the TV, TizenBrew app module): a fast, ad-free home screen plus a "What your TV asks" screen.
- **Companion** (Docker container on any always-on box, next to AdGuard Home or Pi-hole): reads the DNS log, keeps an archive, serves live numbers to the TV, builds the public story page, and re-opens Home at power-on.

Today's pieces map onto it. `brain/server.py` (helper: watcher, media, stats) plus `scripts/analytics/*` (archive, dataset) become the Companion. `shell/` becomes Home. The hallmark page becomes the Companion's story page.

## Home (TV)

- **First-run setup on the TV**, driven by the remote:
  - Location: city search through the Open-Meteo geocoding API (free, no key, CORS).
  - Apps: a bundled catalog of known store IDs. Each is probed with `GET :8001/api/v2/applications/<id>`, and only installed apps are offered for the dock. No pairing is needed.
  - Companion address: optional, typed as digits on the remote. Without it, Home still works; it just has no stats.
  - Settings are stored in `localStorage`. The setup screen can be reopened from Home.
- **Remove what's personal or hardcoded:** location, helper IP, TV IP (read from TizenBrew's `GET 127.0.0.1:8081/`), dock list. The Gulf landscape stays as the default scene.
- **"What your TV asks" screen** (the lobotomized view):
  - Today and all-time: lookups and refused.
  - A slow ticker of named trackers.
  - Category bars.
  - One accent colour, no full-screen animation (see [TV perf rules](../../scripts/tv/perf/README.md#rules-for-the-tv)).
  - Opened from a Home tile.

## Companion (Docker)

- `docker run --network host -v data:/data ghcr.io/<owner>/tv-companion`. Host networking is needed because the container must reach the TV and the DNS server's API on the LAN.
- **Adapters:** AdGuard Home (`/control/querylog`, as today) first, then Pi-hole v6 (`/api/queries`).
- **Archive:** the current month-file ndjson, deduplicated. Polled every N minutes instead of once a night.
- **Devices:** `devices.json`, one entry per TV (client IP, label). Bravia can be added later with no code change.
- **HTTP API:**
  - `/api/summary?device=` for the TV screen;
  - `/api/dataset/<device>.json`;
  - `/` the story page (LAN, live);
  - the existing media and launch endpoints.
- **Public snapshot export** (`companion export`) with a privacy floor:
  - no hours;
  - an optional weekly-bucket mode;
  - a minimum count per named host;
  - an optional publish lag of N days;
  - always states that blocking was on.
- **Power-on watcher** (today's `open_until_visible`): opt-in per device.
- **Categories:** `categories.json` bundled, plus a user override file.

## Out of scope

No TLS interception, no root, and nothing is uploaded anywhere: the public snapshot is a file the user chooses to publish. No modifying the TV beyond what Developer Mode + TizenBrew allow.

## Milestones

1. **Companion v0 on the Linux box:**
   - one Python service in Docker that merges brain + analytics;
   - replaces the `samsungtv-brain` service and the `tv-analytics` timer;
   - same data, same endpoints, plus `/api/summary`.
2. **"What your TV asks" screen** in Home, fed by `/api/summary`.
3. **Home setup flow:** location search, app probe, Companion address. Nothing personal hardcoded.
4. **For others:**
   - Pi-hole adapter;
   - image published to GHCR;
   - install README (TizenBrew module URL + one `docker run`);
   - a demo GIF.
5. **Split** into its own repo once it's something to show.

## Open questions

- Media player: keep it in the product, or leave it as a personal extra?
- Name (repo and module).
- Whether the experiment script (#4) and packet capture (#3) plug into the Companion later, as "lab" features.
