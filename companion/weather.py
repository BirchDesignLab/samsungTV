"""Location stays in <COMPANION_DATA>/local.json. Never serve upstream URLs,
coordinates, point metadata, raw alerts, or provider error text to the TV.
"""
import json
import math
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

FORECAST = {
    "current": "temperature_2m,apparent_temperature,cloud_cover,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
    "hourly": "temperature_2m,precipitation_probability,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
}
MARINE = {"current": "wave_height,sea_surface_temperature",
          "hourly": "sea_level_height_msl,wave_height,sea_surface_temperature"}
MAPS = {
    "regional": "https://radar.weather.gov/ridge/standard/SOUTHMISSVLY_loop.gif",
    "atlantic-7": "https://www.nhc.noaa.gov/xgtwo/two_atl_7d0.png",
    "atlantic-2": "https://www.nhc.noaa.gov/xgtwo/two_atl_2d0.png",
}
IMAGE_TYPES = {"radar": "image/gif", "regional": "image/gif",
               "atlantic-7": "image/png", "atlantic-2": "image/png"}
TTL = {"forecast": 600, "marine": 600, "alerts": 300, **dict.fromkeys(IMAGE_TYPES, 300)}


class NotConfigured(Exception):
    pass


def point(cfg):
    lat, lon = cfg["lat"], cfg["lon"]
    if not all(type(v) in (float, int) and math.isfinite(v) for v in (lat, lon)):
        raise ValueError
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError
    return lat, lon


def fetch(url, image=False):
    req = urllib.request.Request(url, headers={"User-Agent": "LivingSkyTV/1.0 (github.com/BirchDesignLab/samsungTV)"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        if image:
            data = resp.read(8 * 1024 * 1024 + 1)
            magic = b"\x89PNG\r\n\x1a\n" if url.endswith(".png") else b"GIF8"
            if not data.startswith(magic) or len(data) > 8 * 1024 * 1024:
                raise ValueError
            return data
        return json.load(resp)


def meteo(coords, marine):
    fields = MARINE if marine else FORECAST
    params = dict(fields, latitude=coords[0], longitude=coords[1], timezone="auto",
                  forecast_days=3 if marine else 7)
    if marine:
        # Use the nearest sea grid, or a separately chosen offshore point.
        # Request native SI units and convert here for a consistent TV chart.
        params.update(cell_selection="sea", length_unit="metric")
        url = "https://marine-api.open-meteo.com/v1/marine?"
    else:
        params.update(temperature_unit="fahrenheit", wind_speed_unit="mph")
        url = "https://api.open-meteo.com/v1/forecast?"
    raw = fetch(url + urllib.parse.urlencode(params))
    result = {group: {key: raw[group][key] for key in ["time"] + keys.split(",")}
              for group, keys in fields.items()}
    if marine:
        def imperial(field, value):
            if value is None:
                return None
            if field == "sea_surface_temperature":
                return value * 1.8 + 32
            return value / 0.3048

        for field in MARINE["current"].split(","):
            result["current"][field] = imperial(field, result["current"][field])
        for field in MARINE["hourly"].split(","):
            result["hourly"][field] = [imperial(field, v) for v in result["hourly"][field]]
    return result


class Weather:
    def __init__(self, data):
        self.path = Path(data) / "local.json"
        self.locks = {k: threading.Lock() for k in TTL}
        self.cache = {}

    def get(self, kind):
        with self.locks[kind]:
            # Fixed public maps still work if the private point is unavailable.
            key = None if kind in MAPS else self.settings(kind)
            cached = self.cache.get(kind)
            if cached and key == cached[0] and time.monotonic() < cached[1]:
                return cached[2]
            if kind in MAPS:
                value = fetch(MAPS[kind], image=True)
            elif kind in ("forecast", "marine"):
                value = meteo(key[0], kind == "marine")
            else:
                coords = "%.4f,%.4f" % key[0]
                if kind == "alerts":
                    alerts = fetch("https://api.weather.gov/alerts/active?point=" + coords)
                    value = [f["properties"]["event"] for f in alerts["features"]]
                else:
                    station = key[1]
                    if not station:
                        station = fetch("https://api.weather.gov/points/" + coords)["properties"]["radarStation"]
                    if not re.fullmatch(r"[A-Z][A-Z0-9]{3}", station):
                        raise ValueError
                    value = fetch("https://radar.weather.gov/ridge/standard/" + station + "_loop.gif", image=True)
            self.cache[kind] = key, time.monotonic() + TTL[kind], value
            return value

    def settings(self, kind):
        try:
            cfg = json.loads(self.path.read_text(encoding="utf-8-sig"))
            coords = cfg["marine"] if kind == "marine" and "marine" in cfg else cfg["location"]
            return point(coords), cfg.get("radar") if kind == "radar" else None
        except (OSError, KeyError, ValueError, TypeError):
            raise NotConfigured from None
