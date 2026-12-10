#!/bin/sh
# Turn off Bravia (Android TV) bloat over ADB, run from the Linux box. No root.
# `pm disable-user` keeps the app on the TV; `enable` puts it back. A factory reset also restores all.
#
#   sh scripts/linux/bravia-debloat.sh status    # which listed apps are on/off
#   sh scripts/linux/bravia-debloat.sh disable   # turn the list off
#   sh scripts/linux/bravia-debloat.sh enable    # undo
#
# Needs: Developer options -> USB debugging on the TV, and `adb connect <TV>:5555` authorized.
# Kept on purpose: AirPlay, Chromecast (mediashell), antenna tuner, Bravia Sync/CEC (soundbar),
# IP control, system update, Play services/Store, WebView, launcher.
set -eu
TV="${BRAVIA:-192.168.1.75:5555}"

PKGS="
tv.samba.ssm
tv.samba.ssm.ui
com.sonyericsson.idd.agent
com.sony.dtv.promos
com.sony.dtv.sonyselect
com.sony.dtv.privacypolicy
com.sony.dtv.demosupport
com.sony.dtv.demosystemsupport
com.sony.dtv.multiscreendemo
com.sony.dtv.smarthomesettings
com.sony.dtv.seeds.iot
com.sony.dtv.seeds.iot.remotestart
com.sony.dtv.livingfit
com.sony.dtv.b2b.hotelmode
com.sony.dtv.b2b.rs232csupport
com.sony.dtv.b2b.prosettings
com.sony.dtv.b2b.importexport
com.sony.dtv.sensingcamera.fwupdate
com.sony.dtv.sensingcamera.settings
com.uei.quicksetsdk.sony
com.google.android.tvrecommendations
com.google.android.videos
com.google.android.play.games
com.google.android.katniss
com.sony.dtv.voicesearch
com.sony.dtv.voicerecognitionconfirmation
com.sony.dtv.assistantadapter
"
# What each is: Samba TV = ACR (identifies what's on screen); idd.agent = Sony usage telemetry;
# promos/sonyselect/demo* = ads and store-demo mode; smarthome/seeds.iot/livingfit = Sony IoT features;
# b2b.* = hotel/pro install features; sensingcamera = camera this TV doesn't have;
# uei.quicksetsdk = IR-blaster control of other devices; tvrecommendations = home-screen promo feed;
# videos/play.games = dead Google apps; katniss/voice*/assistantadapter = Google Assistant + voice.

a() { adb -s "$TV" shell "$@"; }
adb connect "$TV" >/dev/null 2>&1 || true

case "${1:-}" in
status)
    off=$(a pm list packages -d | sed 's/package://' | tr -d '\r')
    all=$(a pm list packages | sed 's/package://' | tr -d '\r')
    for p in $PKGS; do
        if ! echo "$all" | grep -qx "$p"; then s="absent"
        elif echo "$off" | grep -qx "$p"; then s="off"; else s="on"; fi
        printf '%-7s %s\n' "$s" "$p"
    done ;;
disable)
    for p in $PKGS; do printf '%s: ' "$p"; a pm disable-user --user 0 "$p" 2>&1 | tr -d '\r' | tail -1; done ;;
enable)
    for p in $PKGS; do printf '%s: ' "$p"; a pm enable "$p" 2>&1 | tr -d '\r' | tail -1; done ;;
*)
    sed -n 2,10p "$0"; exit 1 ;;
esac
