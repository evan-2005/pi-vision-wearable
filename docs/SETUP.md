# Setup and use

How to install, pair, wire, configure and fix the device. For what it is and what it does, see the [README](../README.md).

## Software

- Raspberry Pi OS Trixie (64-bit)
- Python 3.13
- `picamera2` (from apt, which is why the venv is created with
  `--system-site-packages`)
- `ultralytics` + `ncnn` for detection
- `pytesseract` + the `tesseract-ocr` apt package for OCR
- `piper-tts` for speech
- `vosk` for offline voice commands
- OpenCV with the YuNet and FER+ models for facial expression
- `bluez` + `bluez-alsa-utils` for the audio link

## Installation

On a freshly flashed Pi with network access:

```bash
git clone https://github.com/evan-2005/pi-vision-wearable.git ~/fyp-src
cd ~/fyp-src
bash install.sh
```

`install.sh` is safe to run again: it skips whatever already exists. It:

1. Installs the apt packages (Tesseract, BlueZ/BlueALSA, camera libs, ALSA).
2. Creates `~/fyp` and a `--system-site-packages` virtual environment.
3. Installs the Python dependencies.
4. Downloads YOLOv8n and exports it to NCNN (runs on-device, a few minutes).
5. Downloads the Piper voice model.
6. Copies `main.py` into `~/fyp`.
7. Installs a `systemd` service, left **disabled** until the button is wired,
   and a sudoers rule that lets it power the Pi off.
8. Makes it start reliably offline: turns off SD command queueing (it froze
   boot for about 60 s on the test card; boot is now 14.5 s, button ready at
   22.8 s), installs `netplan-guard` to restore network settings an unclean
   power-off has emptied, turns Wi-Fi power save, Raspberry Pi Connect and
   Ultralytics telemetry off.

To add your phone's hotspot as the preferred network for setup, run
`FYP_HOTSPOT_SSID="My iPhone" bash install.sh`. The password is asked for and
never written into the repository.

### Pair the Bluetooth headset (one-time)

```bash
bluetoothctl
power on
scan on            # note your headset's MAC, then:
scan off
pair <MAC>
trust <MAC>        # required for auto-reconnect after reboot
connect <MAC>
exit
```

There is no MAC to configure: speech goes to whichever paired headset is
connected at that moment, so the headset can be switched on after the Pi, or
swapped for another paired one.

## Usage

### Bench test (no button needed)

`main.py` has a keyboard mode so you can test everything before the GPIO button
is wired:

```bash
cd ~/fyp && source venv/bin/activate && python3 main.py
```

```
ENTER          → scene detection
l  then ENTER  → OCR / read text
e  then ENTER  → facial expression
c  then ENTER  → banknote
v  then ENTER  → voice command through the headset
f bottle       → find a named object
q  then ENTER  → quit
```

For bench testing over the 3.5 mm / HDMI output instead of Bluetooth:

```bash
FYP_AUDIO_DEVICE=default python3 main.py
```

### On the wearable

With `FYP_USE_GPIO=1` the button takes over from the keyboard: press to detect,
double press to read text, hold for 0.8 s to give a voice command. A press is
acted on 0.4 s after release, the time it takes to be sure it is not the first
half of a double press. Set `FYP_LONG_PRESS=read` to make holding read text
instead, for a headset with no usable microphone. Holding on for 5 s in
total asks "Turn off?" and powers the Pi off on a spoken "yes" (the voice
prompt it opened on the way is dropped).

### Wiring the button

A bare push button goes between GPIO17 (pin 11) and any GND pin.

A 3-pin button module (GND / VCC / OUT, sometimes labelled G / V / S) is wired:

| Module pin | Pi pin |
|------------|--------|
| GND | GND (pin 9) |
| VCC (middle) | **3.3 V (pin 1)**, never 5 V: the output would put 5 V on a GPIO pin, which damages the Pi |
| OUT / S | GPIO17 (pin 11) |

Some modules pull their output high when pressed and some low. `main.py` works
out which at start-up from the pin's resting level, so **do not hold the button
while the program starts**. To force it, set `FYP_BUTTON_ACTIVE=low` or `high`.

### Run as a service

Once the button is wired (GPIO17 ↔ GND) and tested:

```bash
sudo systemctl enable --now fyp.service
journalctl -u fyp.service -f      # live logs
```

From then on the wearable starts by itself on every power-on. The service
turns report images off (`FYP_REPORT=0`) so daily use does not fill the SD
card; run `main.py` by hand when you want them for the write-up.

## Configuration

Most behaviour is controlled by constants at the top of `main.py`, each
overridable by an environment variable so the systemd unit can set them without
editing code.

| Variable | Default | Purpose |
|----------|---------|---------|
| `FYP_USE_GPIO` | `0` | `1` = GPIO button, `0` = keyboard test mode |
| `FYP_BUTTON_ACTIVE` | `auto` | Pin level when pressed: `low`, `high`, or detect at start-up |
| `FYP_LONG_PRESS` | `voice` | What holding the button does: `voice` or `read` |
| `FYP_CAMERA_FOCAL_PX` | from the lens (982) | Measured focal length in pixels, for more accurate distances |
| `FYP_AUDIO_DEVICE` | BlueALSA A2DP | `default` routes to 3.5 mm/HDMI for bench tests |
| `FYP_HEADSET_MAC` | none | Headset to try when no connected one is detected; normally not needed |
| `FYP_REPORT` | `1` | `0` stops saving report images (the service sets this) |
| `FYP_REPORT_DIR` | `~/fyp/reports` | Where report images go |
| `FYP_CURRENCY` | `MYR` | Which currency to recognise |
| `FYP_LISTEN_SECONDS` | `7` | Longest the microphone stays open |
| `FYP_CAMERA_ROTATION` | `0` | Degrees to turn each frame so it is upright (`180` if the camera is mounted upside-down) |
| `FYP_DEPTH_OFFSET_X`, `FYP_DEPTH_OFFSET_Y` | `0` | Depth-camera alignment, in depth-image pixels (see calibration below) |
| `FYP_DEPTH_ROTATION` | `0` | `180` if the depth camera is mounted upside-down |
| `FYP_DEPTH_HFOV` | `87` | Horizontal field of view of the depth image, in degrees |

OCR tuning constants (in `fypvision/ocr.py`):

| Constant | Default | Meaning |
|----------|---------|---------|
| `OCR_PSM` | `6` | Tesseract page-segmentation mode for each text block |
| `OCR_MIN_CONF` | `60` | Drop words Tesseract is less than this % sure of |
| `OCR_MIN_KEPT` | `0.5` | Discard a block if fewer than this share of its words survive |
| `OCR_TIMEOUT_S` | `8` | Cap on one Tesseract call |
| `OCR_BUDGET_S` | `12` | Cap on a whole read |

How text blocks are found (line sizes, tilt limit, target letter height) is
tuned in `fypvision/textregions.py`.

To run the unit tests (no camera needed): `python -m pytest tests`.

To repeat a measurement on the Pi, stop the service and run, from `~/fyp`,
`venv/bin/python tools/benchmark.py <mode> <n> --label <label>` where mode is
`infer`, `detect`, `find`, `read`, `note`, `face` or `soak`. Results go to
`~/fyp/bench/<mode>.csv`.

### Distance accuracy and calibration

Distance comes from how large a recognised object looks, given a typical real
size for its class (`fypvision/distance.py`). Expect roughly ±20%: people and
chairs come in different sizes. An object that runs out of the frame cannot be
measured, so it is reported as a limit instead ("within about 2 metres").

To remove the lens part of the error, measure the focal length once: stand an
object of known height `H` metres upright in the middle of the view at a known
distance `D` metres, run a detection, read its box height `h` in pixels off the
report image (at the full 2304-pixel width), and set

    FYP_CAMERA_FOCAL_PX = h × D / H

**With a RealSense D435i plugged in**, detection and object finding use its
measured depth instead, for any object and not only the classes with a known
size (`fypvision/depth.py`). Nothing needs switching on: the depth image is
taken alongside the picture, and whenever there is none (camera unplugged, or
a hole in the reading from glass, sunlight or anything nearer than about
0.3 m) the size-based estimate above is used as before. The console says
which one was used (`[DEPTH] measured` or `[DEPTH] none; estimating from
size`). The depth image is read with `v4l2-ctl`, so `pyrealsense2` is not
needed. Check the camera on its own with `python -m fypvision.depth`.

The two cameras must be fixed side by side, facing the same way. If they are
not perfectly parallel, set `FYP_DEPTH_OFFSET_X` / `FYP_DEPTH_OFFSET_Y`: put
one object about a metre straight ahead of the Camera Module, and enter how
many pixels right and down of centre it appears in the 848×480 depth image.
A depth reading adds about a second per detection on a USB 2 port.

## Troubleshooting

- **No speech, but console prints the text**: the headset isn't connected.
  `bluetoothctl devices Connected` should list it; the log shows
  `[AUDIO] no headset connected; not spoken`. While none is connected the Pi
  asks each paired headset to connect every 15 s, and says "Ready" once one
  does.
- **Holding the button does not power off**: the log shows
  `[SHUTDOWN] poweroff failed`; re-run `install.sh`, which adds the sudoers
  rule that allows it.
- **OCR is blurry or empty**: check `/tmp/capture.jpg` (the last capture is
  always saved there). If it's out of focus, the autofocus cycle didn't settle;
  if it's dark, add light. The console logs how many text blocks were found,
  how long the read took and the raw recognized text.
- **Left and right are swapped, or nothing is detected**: the frames are
  upside-down. Look at `/tmp/capture.jpg`; if it is inverted, set
  `FYP_CAMERA_ROTATION` to match how the camera is mounted.
- **`picamera2` import fails inside the venv**: the venv must be created with
  `--system-site-packages`; `install.sh` does this, but a hand-rolled venv
  won't have it.
