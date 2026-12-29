#!/bin/bash
# Installs Knit for you alone, without administrator rights.   install.sh | install.sh remove
set -e; cd "$(dirname "$0")"; S=${XDG_DATA_HOME:-$HOME/.local/share}; C=${XDG_CONFIG_HOME:-$HOME/.config}; B=$HOME/.local/bin; T=$S/knit; I=io.github.knit.Knit; N="$S/nautilus/scripts/Send with Knit"
ctl() { [ -n "$KNIT_NO_SERVICE" ] || systemctl --user "$@"; }
if [ "$1" = remove ]; then ctl disable --now knit.service 2>/dev/null || true; rm -rf "$T"; rm -f "$C/systemd/user/knit.service" "$B/knit" "$N" "$S/applications/$I.desktop" "$S"/icons/hicolor/*/apps/$I.png; ctl daemon-reload || true; update-desktop-database -q "$S/applications" 2>/dev/null || true; echo "Knit is removed. Paired devices are still in $C/knit, in case you come back."; [ ! -e /etc/modprobe.d/knit.conf ] || echo "The phone camera needs administrator rights to go: sudo rm /etc/modprobe.d/knit.conf /etc/modules-load.d/knit.conf"; ! grep -qs '"firewall": true' "$C/knit/settings.json" || echo "To close the firewall again: sudo ufw status numbered, then sudo ufw delete for each line named Knit."; exit; fi
/usr/bin/python3 - <<'P' || { echo "Something is missing. Install it with: sudo apt install python3-gi python3-cryptography gir1.2-adw-1 gstreamer1.0-pipewire gstreamer1.0-plugins-ugly gstreamer1.0-libav gstreamer1.0-plugins-bad gstreamer1.0-gtk4 pipewire-bin wireplumber"; exit 1; }
import cryptography, gi, shutil, sys
gi.require_version('Adw', '1'); gi.require_version('Gst', '1.0'); from gi.repository import Adw, Gst; Gst.init(None)
no = [x for x in ('pipewiresrc', 'x264enc', 'avdec_h264', 'h264parse', 'gtk4paintablesink', 'v4l2sink') if not Gst.ElementFactory.find(x)] + [x for x in ('pw-cat', 'wpctl', 'setpriv') if not shutil.which(x)]; print('missing:', *no) if no else None; sys.exit(bool(no))
P
mkdir -p "$B" "$S/applications" "$C/systemd/user" "$S/nautilus/scripts" "$T"; rm -rf "$T/app"; mkdir -p "$T/app"; cp -r linux/knit "$T/app/"; rm -rf "$T/app/knit/__pycache__"; cp out/Knit.apk README.md LICENSE "$T/"
for n in 32 48 128 256; do mkdir -p "$S/icons/hicolor/${n}x$n/apps"; cp icons/knit-$n.png "$S/icons/hicolor/${n}x$n/apps/$I.png"; done
printf '#!/bin/sh\nPYTHONPATH="%s/app" exec /usr/bin/python3 -P -m knit "$@"\n' "$T" > "$B/knit"; chmod 755 "$B/knit"
printf '#!/bin/sh\nexec "%s/knit" send "$@"\n' "$B" > "$N"; chmod 755 "$N"
sed "s#@BIN@#\"$B/knit\"#" knit.desktop > "$S/applications/$I.desktop"
printf '[Unit]\nDescription=Knit: connects this laptop, your phone and your tablet\nPartOf=graphical-session.target\nAfter=graphical-session.target\n\n[Service]\nExecStart="%s/knit" service\nRestart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=graphical-session.target\n' "$B" > "$C/systemd/user/knit.service"
ctl daemon-reload; ctl enable -q knit.service; ctl restart knit.service
update-desktop-database -q "$S/applications" 2>/dev/null || true; gtk-update-icon-cache -q "$S/icons/hicolor" 2>/dev/null || true
env -u PYTHONDONTWRITEBYTECODE python3 -m compileall -q "$T/app" >/dev/null 2>&1 || true  # so that the first start is quick too
echo "Knit is installed. Find it in the menu, or run: knit"; ! grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf || echo "Your firewall is on. Knit offers to let your devices in when you add the first one."
