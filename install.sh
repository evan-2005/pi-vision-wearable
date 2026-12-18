#!/usr/bin/env bash
# =============================================================================
# FYP Assistive Vision Wearable - one-command installer
# =============================================================================
# Target: Raspberry Pi 5, Raspberry Pi OS Bookworm 64-bit, Camera Module 3
#
# Usage (on a freshly flashed Pi with network access):
#     git clone <your-repo-url> ~/fyp-src
#     cd ~/fyp-src && bash install.sh
#
# Re-running is safe: every step is idempotent (skips what already exists).
#
# What this does:
#   1. apt packages   (tesseract, bluez/bluealsa, python tooling, camera libs)
#   2. Disables PipeWire's Bluetooth module (it fights BlueALSA for the headset)
#   3. Stops NetworkManager's endless DHCP retry loop on eth0
#   4. ~/fyp project dir + Python venv (--system-site-packages: REQUIRED so
#      the apt-installed picamera2 stays importable inside the venv)
#   5. pip packages   (ultralytics, ncnn, opencv, pytesseract, piper-tts)
#   6. YOLOv8n download + NCNN export
#   7. Piper voice + feature models (face, emotion, offline speech-to-text)
#   8. Copies main.py and fypvision/ into ~/fyp
#   9. Installs a systemd service (disabled by default; see end of output)
#  10. Boot reliability: SD command queueing off, network-config guard,
#      Wi-Fi power save off, no online telemetry, optional phone hotspot
#      (set FYP_HOTSPOT_SSID to add one; the password is asked for, never stored here)
#
# What this does NOT do (one-time manual steps):
#   - Bluetooth pairing: pair/trust/connect your headset via bluetoothctl.
#     Whichever paired headset is connected gets used; no MAC to configure.
#   - Enabling the service: do that only after the GPIO button is wired.
# =============================================================================
set -euo pipefail

FYP_DIR="$HOME/fyp"
VENV="$FYP_DIR/venv"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log()  { echo -e "\n\033[1;32m==> $*\033[0m"; }
warn() { echo -e "\033[1;33m[warn]\033[0m $*"; }

# -----------------------------------------------------------------------------
log "1/10 Installing apt packages"
# -----------------------------------------------------------------------------
sudo apt-get update
sudo apt-get install -y \
    python3-pip python3-venv git \
    tesseract-ocr libtesseract-dev \
    bluez bluez-alsa-utils \
    unzip curl \
    python3-picamera2 rpicam-apps v4l-utils \
    alsa-utils

# -----------------------------------------------------------------------------
log "2/10 Configuring Bluetooth audio (PipeWire off, HFP on)"
# -----------------------------------------------------------------------------
# Raspberry Pi OS ships PipeWire + WirePlumber, which claim any paired headset
# and park it in HFP/mSBC over a SCO link as the default sink AND source. With
# BlueALSA also driving the same headset over A2DP you get two concurrent
# Bluetooth audio links to one device, fighting each other. BlueALSA owns audio
# here, so take PipeWire out of Bluetooth entirely.
sudo mkdir -p /etc/wireplumber/wireplumber.conf.d
sudo tee /etc/wireplumber/wireplumber.conf.d/50-disable-bluez.conf > /dev/null <<'WPEOF'
# Installed by the FYP wearable installer. BlueALSA drives the headset, so
# WirePlumber must not also claim it. Delete this file to hand Bluetooth back
# to PipeWire - and then use one stack or the other, never both.
wireplumber.profiles = {
  main = {
    monitor.bluez = disabled
    monitor.bluez.seat-monitoring = disabled
  }
}
WPEOF

if XDG_RUNTIME_DIR="/run/user/$(id -u)" \
   systemctl --user restart wireplumber pipewire-pulse 2>/dev/null; then
    echo "    wireplumber restarted - Bluetooth is now BlueALSA-only"
else
    warn "could not restart wireplumber from here; reboot to apply"
fi

# Voice input needs the headset microphone, which exists only over HFP. The Pi
# acts as the Audio Gateway (hfp-ag), the headset as the hands-free device.
# A2DP playback is unaffected: main.py never holds the mic open while speaking,
# because an SCO link plus A2DP music together are what made this headset
# stutter in the first place.
sudo mkdir -p /etc/systemd/system/bluealsa.service.d
sudo tee /etc/systemd/system/bluealsa.service.d/10-hfp.conf > /dev/null <<'HFPEOF'
# Installed by the FYP wearable installer: adds HFP so the headset mic can be
# recorded from. Delete this file to return to playback-only Bluetooth.
[Service]
ExecStart=
ExecStart=/usr/bin/bluealsa -S -p a2dp-source -p a2dp-sink -p hfp-ag
HFPEOF
sudo systemctl daemon-reload
sudo systemctl restart bluealsa || warn "bluealsa restart failed; reboot to apply"
echo "    BlueALSA restarted with HFP enabled (headset mic available)"

# -----------------------------------------------------------------------------
log "3/10 Stabilising eth0 addressing"
# -----------------------------------------------------------------------------
# eth0 is usually a direct Pi-to-laptop debug cable with no DHCP server on it.
# NetworkManager's default (dhcp4: true) then fails and retries forever:
#
#   ip-config -> failed -> disconnected -> prepare -> config -> ip-config
#
# Every pass through 'disconnected' tears down the interface's addresses and
# kills any SSH session over that cable - which looks exactly like the Pi
# crashing and recovering every ~45 seconds. It is not a crash; uptime never
# resets.
#
# A dedicated 'eth0-cable' profile with IPv4 off and IPv6 link-local only
# activates instantly, so the cycle never starts. eui64 keeps the address fixed
# (derived from the MAC), so the laptop can always reach the Pi at
# fe80::8aa2:9eff:fe10:8758%<laptop interface>. Patching whatever profile
# existed was not enough: when that profile was lost, NetworkManager made a
# default 'Wired connection 1' and the 45 s loop came back (2026-12-18).
#
# Trade-off: plugged into a real router, eth0 gets no IPv4. To use one:
#     sudo nmcli connection modify eth0-cable ipv4.method auto
if ! nmcli -t -f NAME connection show 2>/dev/null | grep -qx eth0-cable; then
    sudo nmcli connection add type ethernet ifname eth0 con-name eth0-cable \
        ipv4.method disabled ipv6.method link-local ipv6.addr-gen-mode eui64 \
        connection.autoconnect-priority 10 > /dev/null \
        || warn "could not create eth0-cable profile"
    sudo nmcli connection delete "Wired connection 1" > /dev/null 2>&1 || true
    sudo nmcli connection up eth0-cable > /dev/null 2>&1 || true
    echo "    eth0-cable profile created (fixed link-local address, no DHCP loop)"
else
    warn "eth0-cable profile already exists, skipping"
fi

# -----------------------------------------------------------------------------
log "4/10 Creating project directory and virtual environment"
# -----------------------------------------------------------------------------
mkdir -p "$FYP_DIR/voices"

if [ ! -d "$VENV" ]; then
    # --system-site-packages is NOT optional: picamera2 comes from apt and
    # must remain importable inside the venv on Bookworm.
    python3 -m venv --system-site-packages "$VENV"
else
    warn "venv already exists, skipping creation"
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"

# -----------------------------------------------------------------------------
log "5/10 Installing Python packages"
# -----------------------------------------------------------------------------
pip install --upgrade pip
pip install \
    "ultralytics>=8.4" \
    ncnn \
    opencv-python \
    pytesseract \
    "piper-tts>=1.4" \
    vosk

# -----------------------------------------------------------------------------
log "6/10 YOLOv8n -> NCNN export"
# -----------------------------------------------------------------------------
cd "$FYP_DIR"
if [ ! -d "$FYP_DIR/yolov8n_ncnn_model" ]; then
    # Downloads yolov8n.pt automatically if absent, then exports.
    # Export runs on-device; takes a few minutes on a Pi 5.
    yolo export model=yolov8n.pt format=ncnn
else
    warn "yolov8n_ncnn_model already exists, skipping export"
fi

# -----------------------------------------------------------------------------
log "7/10 Downloading voice and feature models"
# -----------------------------------------------------------------------------
if [ ! -f "$FYP_DIR/voices/en_US-lessac-medium.onnx" ]; then
    cd "$FYP_DIR/voices"
    python -m piper.download_voices en_US-lessac-medium
else
    warn "voice model already present, skipping download"
fi

# Models for the emotion and voice-command features. Each is optional: the
# matching feature reports itself unavailable rather than crashing when a file
# is missing, so a failed download here never breaks the wearable.
MODEL_DIR="$FYP_DIR/models"
mkdir -p "$MODEL_DIR"
cd "$MODEL_DIR"

fetch() {   # fetch <file> <url> <description>
    if [ -e "$1" ]; then
        warn "$1 already present, skipping"
        return 0
    fi
    echo "    downloading $3 ..."
    # Download to .part and rename, so an interrupted transfer is never
    # mistaken for a complete model on the next run.
    if curl -sSL -m 600 -o "$1.part" "$2"; then
        mv "$1.part" "$1"
    else
        rm -f "$1.part"
        warn "could not download $3; that feature will stay disabled"
    fi
}

fetch face_detection_yunet_2023mar.onnx \
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" \
    "YuNet face detector (230 KB)"

fetch emotion-ferplus-8.onnx \
    "https://github.com/onnx/models/raw/main/validated/vision/body_analysis/emotion_ferplus/model/emotion-ferplus-8.onnx" \
    "FER+ emotion classifier (34 MB)"

if [ ! -d vosk-model-small-en-us-0.15 ]; then
    fetch vosk-small.zip \
        "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip" \
        "Vosk offline speech model (40 MB)"
    [ -f vosk-small.zip ] && { unzip -q vosk-small.zip && rm -f vosk-small.zip; }
else
    warn "vosk speech model already present, skipping"
fi
cd "$FYP_DIR"

# -----------------------------------------------------------------------------
log "8/10 Installing main.py"
# -----------------------------------------------------------------------------
if [ -f "$REPO_DIR/main.py" ]; then
    cp "$REPO_DIR/main.py" "$FYP_DIR/main.py"
else
    warn "main.py not found next to install.sh; copy it to $FYP_DIR manually"
fi

# Feature modules: distance, finder, emotion, currency, voice, reporting.
if [ -d "$REPO_DIR/fypvision" ]; then
    rm -rf "$FYP_DIR/fypvision"
    cp -r "$REPO_DIR/fypvision" "$FYP_DIR/fypvision"
    echo "    installed fypvision/ feature modules"
else
    warn "fypvision/ not found next to install.sh; features will not import"
fi

# -----------------------------------------------------------------------------
log "9/10 Installing systemd service (left disabled)"
# -----------------------------------------------------------------------------
sudo tee /etc/systemd/system/fyp.service > /dev/null <<EOF
[Unit]
Description=FYP Assistive Vision Wearable
# Bluetooth must be up before we try to speak through it
After=bluetooth.target sound.target
Wants=bluetooth.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$FYP_DIR
Environment=FYP_USE_GPIO=1
# Without this Python buffers its output and journalctl lags behind.
Environment=PYTHONUNBUFFERED=1
# Report images are for the write-up; in daily use they would fill the card.
Environment=FYP_REPORT=0
ExecStart=$VENV/bin/python $FYP_DIR/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload

# Holding the button for 5 seconds powers the Pi off. The service does not run
# as root, so allow that one command - and nothing else - without a password.
SUDOERS_TMP="$(mktemp)"
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff" > "$SUDOERS_TMP"
if sudo visudo -cf "$SUDOERS_TMP" > /dev/null; then
    sudo install -m 0440 -o root -g root "$SUDOERS_TMP" /etc/sudoers.d/fyp-poweroff
    echo "    button-hold power-off enabled"
else
    warn "sudoers rule failed validation; button-hold power-off will not work"
fi
rm -f "$SUDOERS_TMP"

# -----------------------------------------------------------------------------
log "10/10 Boot reliability (SD card, network config, offline use)"
# -----------------------------------------------------------------------------
# Some SD cards hang with command queueing: the kernel logged
# "mmc0: cqhci: timeout" and every disk read stalled ~60 s, so the app started
# 76 s after power-on instead of ~20 s and SSH logins were reset. Takes effect
# after the next reboot.
BOOTCFG=/boot/firmware/config.txt
if ! grep -q '^dtparam=sd_cqe=off' "$BOOTCFG"; then
    sudo cp -p "$BOOTCFG" "$BOOTCFG.bak-before-sd_cqe"
    printf '\n[all]\n# SD card froze ~60 s at boot (cqhci timeout) with command queueing on\ndtparam=sd_cqe=off\n' \
        | sudo tee -a "$BOOTCFG" > /dev/null
    echo "    SD command queueing off (reboot to apply)"
else
    warn "sd_cqe=off already set, skipping"
fi

# Pulling the power has twice left the network config empty and the Pi booted
# with no Wi-Fi. netplan-guard runs before NetworkManager and restores the
# last config that worked. It is only enabled once its self-test passes on a
# sandbox copy of this Pi's config.
if sudo sh "$REPO_DIR/tools/netplan_guard_selftest.sh" "$REPO_DIR/system/netplan-guard"; then
    sudo install -m 755 "$REPO_DIR/system/netplan-guard" /usr/local/sbin/netplan-guard
    sudo install -m 644 "$REPO_DIR/system/netplan-guard.service" /etc/systemd/system/netplan-guard.service
    sudo systemctl daemon-reload
    sudo systemctl enable --now netplan-guard.service > /dev/null 2>&1
    echo "    netplan-guard enabled"
else
    warn "netplan-guard self-test failed; NOT enabled (add a Wi-Fi profile first?)"
fi

# Optional phone hotspot, preferred over other Wi-Fi. iPhones name it with a
# curly apostrophe (Evan’s iPhone), so copy the name exactly. Turn on
# "Maximize Compatibility" on the iPhone: the Pi cannot see WPA3-only 5 GHz.
if [ -n "${FYP_HOTSPOT_SSID:-}" ]; then
    read -r -s -p "    Password for '$FYP_HOTSPOT_SSID': " HOTSPOT_PSK; echo
    sudo nmcli connection delete hotspot > /dev/null 2>&1 || true
    sudo nmcli connection add type wifi ifname wlan0 con-name hotspot \
        ssid "$FYP_HOTSPOT_SSID" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$HOTSPOT_PSK" \
        connection.autoconnect yes connection.autoconnect-priority 20 > /dev/null \
        && echo "    hotspot '$FYP_HOTSPOT_SSID' added (preferred)" \
        || warn "could not add hotspot '$FYP_HOTSPOT_SSID'"
    unset HOTSPOT_PSK
fi

# Wi-Fi power save made the Pi miss incoming SSH while still associated.
nmcli -t -f NAME,TYPE connection show | awk -F: '$2 == "802-11-wireless" { print $1 }' \
    | while IFS= read -r conn; do
        if sudo nmcli connection modify "$conn" 802-11-wireless.powersave 2; then
            echo "    Wi-Fi power save off: $conn"
        else
            warn "could not turn off power save for $conn"
        fi
    done

# Runs offline: stop Ultralytics sending usage statistics.
"$VENV/bin/python" -c "from ultralytics.utils import SETTINGS; SETTINGS.update({'sync': False})" \
    && echo "    Ultralytics telemetry off"

# Raspberry Pi Connect needs the internet; on this Pi it crash-looped
# ("could not read device identity") at ~11,500 log lines a minute, pushing
# every other log out. Re-enable with: rpi-connect on
if command -v rpi-connect > /dev/null; then
    rpi-connect off > /dev/null 2>&1 || true
    systemctl --user disable --now rpi-connect.service rpi-connect-wayvnc.service \
        rpi-connect-signin.path > /dev/null 2>&1 || true
    echo "    Raspberry Pi Connect disabled"
fi
sync

# -----------------------------------------------------------------------------
echo
log "Install complete."
cat <<'DONE'

Manual steps remaining (one-time):

  1. Pair your Bluetooth headset (headset in pairing mode first):
         bluetoothctl
         power on
         scan on            # find your headset's MAC
         scan off
         pair <MAC>
         trust <MAC>        # required for auto-reconnect after reboot
         connect <MAC>
         exit
     Any paired headset that is switched on is used automatically.

  2. Bench test (keyboard mode, no button needed):
         cd ~/fyp && source venv/bin/activate && python3 main.py

  3. Once the GPIO button is wired (GPIO17 <-> GND) and tested:
         sudo systemctl enable --now fyp.service
         journalctl -u fyp.service -f      # live logs
     The Pi then starts the wearable on every power-on and says "Ready"
     when the headset connects. Hold the button 5 seconds to power off.

  4. Last of all, lock the SD card so pulling the power can never damage it
     (overlay filesystem: every write goes to RAM, the card is never written):
         sudo raspi-config nonint do_overlayfs 0 && sudo reboot
     While locked, NOTHING you change survives a reboot - code updates, new
     Wi-Fi networks, Bluetooth pairing, config.txt. To change anything:
         sudo raspi-config nonint do_overlayfs 1 && sudo reboot   # unlock
         sudo mount -o remount,rw /boot/firmware                  # if editing config.txt
         ... make the change ...
         sudo raspi-config nonint do_overlayfs 0 && sudo reboot   # lock again
     Check the state with:  findmnt /    (shows "overlayroot" when locked)

DONE
