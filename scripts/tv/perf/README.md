Frame-time probes for the shell on the TV. Pass one to the inspector after attaching (see `../inspect-shell.py`):

    python scripts/tv/inspect-shell.py --eval "$(Get-Content -Raw scripts/tv/perf/fps-weather.js)"

- `fps-weather.js` — median/p90 frame time for each weather and time of day (calls `Sky.render`, then restores the real weather).
- `fps-probe.js` — removes layers one at a time to find what costs frames (reload the app afterwards).
- `fps-rain.js` — compares rain variants; reloads the app when done.

17 ms is about 60 fps. Record the median and p90 on the target TV for both
`?motion=full` and `?motion=low`. Without that override, Home samples 36 frame
intervals after a scene change and switches to low motion for the visit if
more than half take longer than 42 ms. The 2026-11-17 measurements in the root
README are for the earlier renderer. Desktop timings cannot predict TV timings.
