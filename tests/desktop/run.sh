#!/bin/sh
# Starts qBittorrent with the theme from $THEME (a .qbtheme path; empty for the default look) on
# a system in $SCHEME mode (Light or Dark, from 5.2 on), and lets the probe photograph it into /out. The profile lives and dies with the container, and so does
# its password ("throwaway"): the web API refuses to start without one.
set -e
conf=/profile/qBittorrent/config
mkdir -p "$conf" /out
cat > "$conf/qBittorrent.conf" <<CONF
[LegalNotice]
Accepted=true

[BitTorrent]
Session\DHTEnabled=false
Session\LSDEnabled=false
Session\PeXEnabled=false
Session\DefaultSavePath=/data
Session\QueueingSystemEnabled=true
Session\MaxActiveDownloads=20
Session\MaxActiveTorrents=40
Session\MaxActiveUploads=20
Session\AddTrackersEnabled=false

[Preferences]
General\CustomUIThemePath=$THEME
General\UseCustomUITheme=$([ -n "$THEME" ] && echo true || echo false)
General\CloseToTrayNotified=true
General\ExitConfirm=false
General\StatusbarExternalIPDisplayed=true
Search\SearchEnabled=true
WebUI\Enabled=true
WebUI\Port=8080
WebUI\Username=lab
WebUI\Password_PBKDF2="@ByteArray(Y3V0aWViaXR0b3JyZW50IQ==:ZFD2NrCDa9LXKMOEbYeS1xe2dshSpV4sW4KHelatqhnri+7MbxrZ8KHGu0YeAj/ycHgBnc+0W8C9rwImMMzZiA==)"
WebUI\LocalHostAuth=false
WebUI\AuthSubnetWhitelistEnabled=true
WebUI\AuthSubnetWhitelist=0.0.0.0/0
WebUI\HostHeaderValidation=false
WebUI\CSRFProtection=false

[RSS]
Session\EnableProcessing=true

[Appearance]
ColorScheme=$SCHEME

[GUI]
Qt6\RSSWidget\Enabled=true
RSSWidget\Enabled=true
Log\Enabled=true
CONF
g++ -std=c++20 -O0 -fPIC -shared -o /tmp/probe.so /probe/probe.cpp $(pkg-config --cflags --libs Qt6Widgets)
export QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb PROBE_OUT=/out
exec xvfb-run -a -s "-screen 0 3200x2200x24" env LD_PRELOAD=/tmp/probe.so qbittorrent --profile=/profile
