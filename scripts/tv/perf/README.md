Frame-time probes for the shell on the TV. Pass one to the inspector after attaching (see `../inspect-shell.py`):

    python scripts/tv/inspect-shell.py --eval "$(Get-Content -Raw scripts/tv/perf/fps-weather.js)"

- `fps-weather.js` — median/p90 frame time for each weather and time of day (calls `Sky.render`, then restores the real weather).
- `fps-probe.js` — removes layers one at a time to find what costs frames (reload the app afterwards).
- `fps-rain.js` — compares rain variants; reloads the app when done.

17 ms is about 60 fps. Record the median and p90 on the target TV for both
`?motion=full` and `?motion=low`. Without that override, Home samples 36 frame
intervals after a scene change and switches to low motion for the visit if
more than half take longer than 42 ms. Desktop timings cannot predict TV timings.

For historical context, the earlier renderer on the RU7100 measured a median
of 17 ms in clear, partly cloudy, sunset and night scenes on 2026-11-17.
Rain varied from 17 to 30 ms across runs. Measure the current panorama renderer
on the TV before drawing performance conclusions.

## Rules for the TV

Limits of the RU7100 (Chromium 63, weak 2019 chip, 1920 × 1080). Keep these
for any screen; the findings come from the earlier renderer.

- ES5 only: no `let`/`const`, arrows, template strings, modules or `fetch`.
- No `backdrop-filter`, flex `gap`, WebAssembly or blend modes.
- Animate only `transform` and `opacity`, and only on small layers. Never
  animate anything full-screen.
- GPU memory is limited. When it runs out the TV silently skips parts of the
  screen. Set layers that show nothing to `display: none`, not `opacity: 0`.
- Never use `-webkit-box-reflect`: on this TV an element with it vanishes when
  its opacity changes. Use a flipped copy.
