Frame-time probes for the shell on the TV. Pass one to the inspector after attaching (see `../inspect-shell.py`):

    python scripts/tv/inspect-shell.py --eval "$(cat scripts/tv/perf/fps-weather.js)"

- `fps-weather.js` — median/p90 frame time for each weather and time of day (calls `Sky.render`, then restores the real weather).
- `fps-probe.js` — removes layers one at a time to find what costs frames (reload the app afterwards).
- `fps-rain.js` — compares rain variants; reloads the app when done.

17 ms = 60 fps (vsync). Findings from 2026-11-17 are in the root README under "On the TV".
