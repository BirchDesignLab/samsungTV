# Rotate a video on the TV

The Media tile can open the standard Jellyfin app. This optional client build adds **Settings → Rotate video** during playback. Turn a sideways clip 90° left or right, turn an upside-down clip 180°, or choose **Original** to clear the correction.

Every video starts in its original orientation unless the viewer saved a correction for it. The TV stores the angle locally by server, viewer, item and video source. The controls stay upright and the media file stays unchanged. If storage is unavailable, the angle lasts for the current playback session.

## Build and check the player

The build uses [Jellyfin Web 12.4.0](https://github.com/jellyfin/jellyfin-web/tree/0a580ce8df89282dfd120b6d5efb8e106da23bd5) with its locked dependencies installed. A Webpack loader adds the control to the HTML video player and its settings menu during compilation. It checks the insertion points against that revision.

The following PowerShell commands run from this repository’s root and use a prepared Web source tree under `build`.

```powershell
$root = (Get-Location).Path
$web = Join-Path $root 'build/jellyfin-tizen-12.4/jellyfin-web'
$env:USE_SYSTEM_FONTS = '1'
$env:NODE_ENV = 'production'
Push-Location -LiteralPath $web
try {
    node ./node_modules/webpack/bin/webpack.js --config "$root/scripts/tv/jellyfin/webpack.cjs"
    if ($LASTEXITCODE -ne 0) { throw 'Jellyfin Web build failed' }
} finally {
    Pop-Location
}
node tests/jellyfin-rotation.cjs $web
```

The browser check uses Playwright, Chrome, pngjs and FFmpeg with libx264. It generates a portrait clip in memory and checks all four corners after each turn. It also verifies that corrections survive reopening a clip and stay separate across videos and viewers.

The [Jellyfin Tizen wrapper](https://github.com/jellyfin/jellyfin-tizen/tree/31408c121e34e73c9f50c4e201c05e95140675df) accepts the absolute path to `build/jellyfin-rotation/web` as `JELLYFIN_WEB_DIR`. Packaging and signing are separate from releasing Home. Keep server settings and signing material local.

On the TV, use a clip that already plays. Check that the picture turns, then reopen the clip and try an unrelated portrait video. Browser tests cannot verify the Samsung hardware video layer.
