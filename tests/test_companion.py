"""No LAN or third-party services required. Run python -m unittest discover -s tests."""
import datetime as dt
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from companion import app, dataset, weather


class SummaryTest(unittest.TestCase):
    def test_same_local_day_across_offsets_and_clients(self):
        def row(time, client="tv"):
            return {"time": time, "name": "logs.netflix.com", "client": client, "reason": "FilteredBlackList"}
        rows = [
            row("2026-06-10T04:59:59.987654321Z"), row("2026-06-10T05:00:00Z"),
            row("2026-06-10T10:00:00-05:00"), row("2026-06-10T12:00:00Z", "other"),
            row("2026-06-11T04:59:59Z"), row("2026-06-11T05:00:00Z")
        ]
        public, today = dataset.build(rows, "tv", "Test", *dataset.load_categories(),
                                      today="2026-06-10", tz=dt.timezone(dt.timedelta(hours=-5)))
        self.assertEqual(today, {"queries": 3, "blocked": 3})
        self.assertEqual([d["queries"] for d in public["daily"]], [1, 3, 1])
        self.assertNotIn("client", json.dumps(public))


class CompanionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.media = self.root / "videos"
        self.media.mkdir()
        (self.media / "A & B.mp4").write_bytes(b"0123456789")
        (self.media / ".hidden.mov").touch()
        (self.media / "private.txt").touch()
        (self.root / "shell").mkdir()
        (self.root / "shell" / "config.local.js").write_text("secret")
        (self.root / "devices.json").write_text(json.dumps({
            "bravia": {"client": "192.0.2.8"}, "samsung": {"client": "192.0.2.7"}}))
        self.config = self.root / "local.json"
        self.config.write_text('{"location":{"lat":12.34,"lon":-57.89}, "marine":{"lat":0,"lon":2}}')
        state = app.State(SimpleNamespace(data=str(self.root), shell=self.root / "shell", media=self.media,
                                         adguard="http://127.0.0.1", poll=600))
        state.summaries = {k: {"device": k, "day": dt.date.today().isoformat(),
                               "today": {"queries": 22, "blocked": n}} for k, n in (("bravia", 0), ("samsung", 14))}
        old_state = app.S
        app.S = state
        self.addCleanup(setattr, app, "S", old_state)
        self.http = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, args=(.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def request(self, path, status=200, method="GET", **headers):
        conn = http.client.HTTPConnection(*self.http.server_address, timeout=3)
        try:
            conn.request(method, path, headers=headers)
            res = conn.getresponse()
            self.assertEqual(res.status, status)
            return res.headers, res.read()
        finally:
            conn.close()

    def get(self, path, status=200):
        return json.loads(self.request(path, status)[1])

    def test_per_tv_summary_and_legacy_alias(self):
        for suffix, n in [("", 14), ("?device=samsung", 14), ("?device=bravia", 0)]:
            today = self.get("/api/summary" + suffix)["today"]
            self.assertEqual(today["blocked"], n)
            self.assertEqual(self.get("/api/stats" + suffix), today)
        self.assertEqual(app.S.summary(None, "192.0.2.8")["device"], "bravia")
        self.get("/api/summary?device=unknown", 503)
        app.S.summaries["samsung"]["day"] = "1999-12-31"
        self.assertEqual(self.get("/api/stats"), {"queries": 0, "blocked": 0})

    def test_private_files_are_never_web_content(self):
        for path in ("/config.local.js", "/local.json", "/api/weather/local.json"):
            self.request(path, 404)
        self.request("/%2e%2e/local.json", 403)
        self.config.unlink()
        self.get("/api/weather/forecast", 503)
        self.config.write_text('{"location":{"lat":91,"lon":0}}')
        self.get("/api/weather/forecast", 503)

    @patch("companion.weather.fetch")
    def test_private_weather_cache_and_redaction(self, fetch):
        raw = {"latitude": 12.34, "longitude": -57.89, "timezone": "private"}
        for group, keys in weather.FORECAST.items():
            raw[group] = {key: 1 for key in keys.split(",") + ["time"]}
        fetch.return_value = raw
        for _ in range(2):
            result = self.get("/api/weather/forecast")
            self.assertEqual(set(result), {"current", "daily", "hourly"})
        fetch.assert_called_once()
        self.assertIn("latitude=12.34", fetch.call_args.args[0])
        self.config.write_text('{"location":{"lat":1,"lon":2}}')
        fetch.side_effect = OSError("private location")
        self.assertEqual(self.get("/api/weather/forecast", 502), {"error": "weather unavailable"})

    @patch("companion.weather.fetch")
    def test_marine_units_and_alerts(self, fetch):
        fetch.return_value = {"current": {"time": "now", "wave_height": .3048, "sea_surface_temperature": 20},
                              "hourly": {"time": ["now", "later"], "sea_level_height_msl": [None, -.6096],
                                         "sea_surface_temperature": [20, None], "wave_height": [None, .3048]}}
        data = self.get("/api/weather/marine")
        self.assertIn("latitude=0&longitude=2", fetch.call_args.args[0])
        self.assertIn("cell_selection=sea", fetch.call_args.args[0])
        self.assertEqual(data["current"]["wave_height"], 1)
        self.assertEqual(data["current"]["sea_surface_temperature"], 68)
        self.assertEqual(data["hourly"]["sea_level_height_msl"], [None, -2])
        self.assertEqual(data["hourly"]["sea_surface_temperature"], [68, None])
        self.assertEqual(data["hourly"]["wave_height"], [None, 1])
        fetch.return_value = {"features": [{"properties": {"event": "Wind", "headline": "private"}}]}
        self.assertEqual(self.get("/api/weather/alerts"), ["Wind"])

    @patch("companion.weather.fetch")
    def test_only_known_maps_and_local_radar(self, fetch):
        fetch.side_effect = [{"properties": {"radarStation": "KABC"}}, b"GIF89a"]
        self.assertEqual(self.request("/api/weather/radar")[1], b"GIF89a")
        self.assertTrue(fetch.call_args.args[0].endswith("/KABC_loop.gif"))
        self.config.unlink()
        fetch.reset_mock()
        fetch.side_effect = None
        fetch.return_value = b"image"
        for key, url in weather.MAPS.items():
            for _ in range(2):
                headers, body = self.request("/api/weather/" + key + "?t=1")
                self.assertEqual(body, b"image")
                self.assertEqual(headers["Content-Type"], weather.IMAGE_TYPES[key])
            self.assertEqual(fetch.call_args.args[0], url)
        self.request("/api/weather/unknown", 404)
        self.assertEqual(fetch.call_count, len(weather.MAPS))

    @patch("companion.tv.rest_open", return_value=200)
    @patch("companion.tv.app_visible", return_value=False)
    def test_media_launch_is_limited_to_the_media_tv(self, visible, launch):
        path = "/api/media/launch?device=bravia"
        app.S.media_device = "samsung"
        self.request(path, 403, method="POST", Origin="https://example.com")
        with patch.object(app.Handler, "media_allowed", return_value=False):
            self.request(path, 403, method="POST")
        visible.assert_not_called()
        launch.assert_not_called()

        def opened():
            return json.loads(self.request(path, method="POST", Origin="http://127.0.0.1:8081")[1])["ok"]

        self.assertTrue(opened())
        visible.assert_called_once_with("192.0.2.7", "AprZAARz4r.Jellyfin", timeout=1.5)
        launch.assert_called_once_with("192.0.2.7", "AprZAARz4r.Jellyfin", timeout=2.5)
        launch.reset_mock()
        visible.return_value = None
        self.assertFalse(opened())
        visible.return_value = True
        self.assertTrue(opened())
        launch.assert_not_called()
        visible.return_value = False
        for error in (TimeoutError(), http.client.BadStatusLine("invalid")):
            launch.side_effect = error
            self.assertFalse(opened())
        launch.reset_mock()
        app.S.media_device = ""
        self.assertFalse(opened())
        launch.assert_not_called()

    def test_library_and_ranges(self):
        listing = self.get("/api/media")
        self.assertEqual(listing["files"], [{"name": "A & B.mp4", "size": 10}])
        for p in ("/api/media?path=..", "/stream/.hidden.mov", "/preview/private.txt", "/stream/../local.json"):
            self.request(p, 404)
        self.request("/api/media", 403, Origin="https://example.com")
        path = "/stream/A%20%26%20B.mp4"
        h, body = self.request(path, method="HEAD")
        self.assertEqual((h["Content-Length"], body), ("10", b""))
        for rng, wanted in [("2-5", b"2345"), ("8-", b"89"), ("-3", b"789"), ("8-100", b"89")]:
            headers, body = self.request(path, 206, Range="bytes=" + rng)
            self.assertEqual(body, wanted)
            self.assertTrue(headers["Content-Range"].endswith("/10"))
        for bad in ("bytes=x", "bytes=-", "bytes=-0", "bytes=10-", "bytes=2-1", "bytes=1-2,4-5"):
            self.request(path, 416, Range=bad)
        with patch.object(app.Handler, "media_allowed", return_value=False):
            for p in (path, "/api/media", "/preview/test.mp4"):
                self.request(p, 403)


if __name__ == "__main__":
    unittest.main()
