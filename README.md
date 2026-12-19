# Pi Vision Wearable

An offline, wearable assistive-vision aid for people who are blind or have low
vision, built on a Raspberry Pi 5. Six functions (describe the scene, find an
object, read text, read a banknote, read a facial expression, turn off safely)
sit behind one button and offline voice commands:

- **Press** — describes what's in front of you, with the nearest object's
  direction and distance ("2 people and 1 chair ahead. Nearest person to your
  left, about 2 metres.").
- **Double press** — reads printed text out loud (signs, labels, a page of a book).
- **Hold** — listens for a spoken command through the headset (speak after
  the beep; it stops listening when you stop talking): "where is my
  bottle", "how does she look", "what note is this", "read this".
- **Keep holding for 5 seconds** — asks "Turn off?"; say "yes" after the beep
  and it powers the Pi off safely. Anything else (or silence) and it says
  "Staying on". With no headset connected it powers off without asking.
  Give it about ten seconds before unplugging.

Power it on, switch the headset on, and it says "Ready" when it can be heard.
It boots in about 15 s with no network, and if the headset was switched on
too early it keeps asking it to connect every 15 s until it does.

Everything runs on the device. There's no internet dependency, no cloud service,
and no image ever leaves the Pi. That was a hard requirement for me: the thing a
user points at the world all day should not be streaming that world to someone
else's server.

---

## Demo samples

Real captures from the device, as the camera saw them, with the output it
produced. The images are unedited apart from the drawn boxes and captions.

**Scene detection** (single press). Left: the camera frame. Right: what YOLOv8n
found, with confidence and estimated distance, and the sentence it spoke.
Note the desk surface read as a "bed" at 0.49 confidence; low-confidence
classes like this are why the phrase only lists a few objects.

![Scene detection: input frame and annotated output](test-shots/2026-11-16/detection-sidebyside.jpg)

**Depth** from the RealSense D435i (blue = near, red = far). When the depth
camera is connected, distances in the spoken phrase are measured from this
map instead of estimated from box size.

![RealSense depth map](test-shots/2026-11-16/depth-map.jpg)

**Text reading** (double press). Every text block the reader found: green
blocks were read, red and orange ones were found but rejected as unreadable.
The card here lies sideways, so nothing read upright (red) and the frame was
read again turned 90° (orange and green). Spoken: "Race Recreation
PN2000-3299 BT, BV". Small print at arm's length is the current limit; text
held 20-30 cm from the camera reads much better.

![OCR text blocks, read and rejected](test-shots/2026-12-04/ocr-blocks.jpg)

**Banknote** ("what note is this"). It read "50" and "BANK" off a RM50 note
and answered "I can see 50. It may be a 50 ringgit note, but I am not sure."
It hedges because the note's outline was not found against the white card
behind it, so it fell back to reading the whole frame. It reports the value only and cannot tell whether a note is genuine.

![Banknote reading: input frame and spoken answer](test-shots/2026-12-04/currency-sidebyside.jpg)

---

## Measured results

Measured on the finished device (Pi 5 8 GB, chest pod v0.6.1, D435i on USB 2)
on 17-18 December 2026 with `tools/benchmark.py`, which calls the same
handlers as the button and logs one CSV row per trial.

| Function | Works? | Measurement |
|----------|--------|-------------|
| Describe the scene | Yes | Answer median 1.22 s without depth, 2.46 s with the D435i (n = 20 each); YOLOv8n 142.9 ms mean (n = 100) |
| Find an object | Yes | "bottle" found 10/10, answer median 3.95 s with depth |
| Distance | Yes | Mug at 0.50 m: 0.42 m from depth, 0.45 m from box size |
| Read text (25-30 cm) | Yes | CER 0 at 36 pt (5/5 exact), 0.052 at 18 pt, 0.013 at 12 pt; answers 2.6-4.5 s |
| No false text | Mostly | 9 of 10 reads of a scene without target text stayed silent |
| Banknote value | Partly | Fronts of RM5/RM10/RM20 read in 9 of 15 presses; **0 wrong values in 48 trials**; backs not readable by OCR |
| Facial expression | Yes (not scored) | Answer median 1.20 s |
| Button and voice | Yes | Spoken cue median 0.14 s after a press |
| Power | Yes | 1 h simulated use: 91 uses, 0 errors, no throttling, about 3 W; estimated 10-12 h on a 37 Wh bank |

Where the time goes: opening the depth stream costs about 1.25 s per press
and speech synthesis about 0.9 s, far more than detection. Two things are not
explained yet: inference is slower than the 86-114 ms measured in Capstone 1, and the first press of a session is slow (cue after about 2.5 s).

**Banknotes.** The reader accepts all six notes (RM1, 5, 10, 20, 50, 100) from
the printed numeral or the Malay words SATU, SEPULUH, LIMA PULUH and SERATUS.
A lone "1" stays hedged unless SATU or a blue note supports it. When the value
cannot be read, the note's colour gives a hedged guess ("going by its colour it
may be a 20 ringgit note"). The tint of the light is removed first. On 90
altered copies of five saved note frames this raised right guesses from 50 to
67, with no wrong ones.

Tested offline only, not yet live on the device: five real note fronts (RM5,
RM10, RM20 twice, RM50) gave the right value.

I do not have every note, so the reader was also tested on published photos from
the [Ringgit Currency Detection](https://universe.roboflow.com/rafflesia/ringgit-currency-detection)
dataset by Rafflesia (CC BY 4.0). Most are scans placed on a plain wall, the rest
real scenes. It was adjusted on 45 views and then checked on 71 others:

| Note | Held-out views | Right before | Right after | Not sure / no value | Wrong after |
|---|---|---|---|---|---|
| RM1 | 12 | 2 | 8 | 3 | 1 |
| RM50 | 12 | 2 | 8 | 4 | 0 |
| RM100 | 17 | 8 | 10 | 6 | 1 |
| RM5 | 11 | 10 | 10 | 1 | 0 |
| RM10 | 7 | 7 | 7 | 0 | 0 |
| RM20 | 12 | 10 | 10 | 2 | 0 |
| Total | 71 | 39 | 53 | 16 | 2 |

Most right answers (38 of 53) are hedged ("it may be"), and so are both wrong ones.
There were 3 wrong before. The gain comes from the red hibiscus printed on every
front: the paper colour around it tells RM1, RM50 and RM100 apart when the numeral
cannot be read. It does not help with the backs, which stay at 8 right of 17. On 28
photos without a note, 2 still got a value, the same as before. The RM1, RM50 and
RM100 colours are not yet checked on the camera.

---

## How it works

The whole pipeline is one Python process driven by a single GPIO button (with a
keyboard fallback for bench testing).

```
                 ┌──────────────┐
   button ──────▶│  main.py     │
                 │  (dispatcher)│
                 └──────┬───────┘
          press         │      double press
        ┌───────────────┴────────────────┐
        ▼                                 ▼
  capture frame                     autofocus lock
  YOLOv8n (NCNN)                    capture frame
  build phrase                     find text blocks → Tesseract
        │                                 │
        └──────────────┬──────────────────┘
                       ▼
              Piper TTS → BlueALSA → Bluetooth headset
```

**Scene detection** uses YOLOv8n exported to NCNN, which runs at about 143 ms
per frame on the Pi 5 CPU (mean of 100 runs). Detections above a confidence threshold are counted
by class and turned into a short spoken phrase, capped at a few classes so it
doesn't ramble.

**Text reading (OCR)** is the harder half. A naive `image_to_string` call gives
garbage on real-world captures, so the OCR path does several things:

- **Autofocus lock before capture.** Continuous autofocus is usually still
  hunting at the moment you press the button, so the read triggers one focus
  cycle and waits for it to settle before grabbing the frame. This alone fixed
  most of the "blurry capture" failures.
- **Find the text first.** Handing Tesseract a whole camera frame took 20-80
  seconds and returned noise: most of a scene is not text, and Tesseract
  cannot read a line tilted more than about ten degrees. `fypvision/textregions.py`
  looks for text-line-shaped blobs, groups them into blocks, and returns each
  block cropped, rotated level and scaled to a letter size Tesseract likes.
  Each block is then read on its own (`fypvision/ocr.py`). A page or sign
  now reads in 2-8 seconds, level or tilted up to 45°.
- **Upright frames.** The chest pod v0.6.1 holds the camera the right way
  up; a mount that holds it upside-down sets `FYP_CAMERA_ROTATION=180` so
  every frame is turned upright at capture. If nothing reads
  the right way up, the text-like blocks are read once more upside-down, for
  a page held the wrong way round. Tesseract's own orientation detector is
  not used - it once read "2019" as an upside-down "6LOZ".
- **Confidence filtering.** The reader uses `image_to_data` and drops words
  below a confidence threshold and stray single characters, and throws a
  whole block away when most of what Tesseract saw in it was rejected, so
  texture that merely looks like lettering is never spoken.
- **Time limits.** One Tesseract call is capped at `OCR_TIMEOUT_S` and a
  whole read at `OCR_BUDGET_S`, so a cluttered scene with no text in it
  still answers promptly.

**Speech** is Piper (the `en_US-lessac-medium` voice) rendered to a WAV and
played through `aplay` over a BlueALSA A2DP link to a Bluetooth headset. Every
spoken line is also printed to the console, which makes headless debugging over
SSH painless.

---

## Hardware

| Part | Notes |
|------|-------|
| Raspberry Pi 5 | Runs the whole pipeline on CPU; no accelerator needed |
| Camera Module 3 | Autofocus is used directly by the OCR path |
| Push button | Bare switch (GPIO17 → GND) or a 3-pin button module; see *Wiring the button* |
| Bluetooth headset | A2DP; bone-conduction works well so ambient hearing stays open |
| Power bank | Any USB-C PD bank that can feed a Pi 5 |
| Intel RealSense D435i (optional) | Measures distance instead of estimating it; plug into a blue USB 3 port. See *Distance accuracy and calibration* |

Capture resolution is 2304×1296, chosen as a compromise that's sharp enough for
OCR while staying fast enough for detection.

## Software

- Raspberry Pi OS Trixie (64-bit)
- Python 3.13
- `picamera2` (from apt — this is why the venv is created with
  `--system-site-packages`)
- `ultralytics` + `ncnn` for detection
- `pytesseract` + the `tesseract-ocr` apt package for OCR
- `piper-tts` for speech
- `bluez` + `bluez-alsa-utils` for the audio link

---

## Repository layout

```
.
├── main.py              # the wearable: button → detect / OCR → speech
├── fypvision/           # feature modules
│   ├── textregions.py   #   finds blocks of text and levels them
│   ├── ocr.py           #   reads text blocks and banknotes with Tesseract
│   ├── audio.py         #   picks the connected headset for each utterance
│   ├── button.py        #   single / double / long press and the power-off hold
│   ├── depth.py         #   measured distance from an optional RealSense D435i
│   └── ...              #   distance, finder, emotion, currency, voice, reporting
├── tests/               # pytest unit tests (216, run without a camera)
├── tools/
│   ├── benchmark.py     #   evaluation harness: timed trials, one CSV row each
│   ├── grab_frame.py    #   saves one full-resolution frame for offline debugging
│   └── netplan_guard_selftest.sh
├── system/              # netplan-guard: restores network config emptied by a bad power-off
├── hardware/            # chest pod CAD
├── docs/                # function cards, RealSense plan
├── preview_capture.py   # dev tool: live MJPEG preview + click-to-OCR in a browser
├── install.sh           # one-command Pi setup (apt, venv, models, systemd unit)
├── .gitignore
└── README.md
```

`preview_capture.py` is a small development aid, not part of the wearable. It
serves a live camera preview on `http://<pi-ip>:8000` with a CAPTURE button that
runs OCR on the shot — handy for aiming the camera and eyeballing what Tesseract
actually sees while tuning.

---

## Installation

On a freshly flashed Pi with network access:

```bash
git clone https://github.com/evan-2005/pi-vision-wearable.git ~/fyp-src
cd ~/fyp-src
bash install.sh
```

`install.sh` is idempotent — re-running it skips whatever already exists. It:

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

---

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
| VCC (middle) | **3.3 V (pin 1)** — never 5 V: the output would put 5 V on a GPIO pin, which damages the Pi |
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

---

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
| `FYP_LISTEN_SECONDS` | `5` | Longest the microphone stays open |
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

---

## Troubleshooting

- **No speech, but console prints the text** — the headset isn't connected.
  `bluetoothctl devices Connected` should list it; the log shows
  `[AUDIO] no headset connected; not spoken`. While none is connected the Pi
  asks each paired headset to connect every 15 s, and says "Ready" once one
  does.
- **Holding the button does not power off** — the log shows
  `[SHUTDOWN] poweroff failed`; re-run `install.sh`, which adds the sudoers
  rule that allows it.
- **OCR is blurry or empty** — check `/tmp/capture.jpg` (the last capture is
  always saved there). If it's out of focus, the autofocus cycle didn't settle;
  if it's dark, add light. The console logs how many text blocks were found,
  how long the read took and the raw recognized text.
- **Left and right are swapped, or nothing is detected** — the frames are
  upside-down. Look at `/tmp/capture.jpg`; if it is inverted, set
  `FYP_CAMERA_ROTATION` to match how the camera is mounted.
- **`picamera2` import fails inside the venv** — the venv must be created with
  `--system-site-packages`; `install.sh` does this, but a hand-rolled venv
  won't have it.

---

## Limitations & roadmap

- English only for now (single Piper voice, Latin-script OCR).
- OCR assumes reasonably flat, reasonably lit text — it's an assistive reader,
  not a document scanner. Text seen at a steep angle (perspective, not just
  tilt), text tilted past 45°, and a lone one- or two-character sign such as a
  bus number are not read.
- Detection vocabulary is the COCO class set that ships with YOLOv8n.

- Voice commands are matched against a fixed list of phrases; anything else
  is answered with "I did not catch that" rather than guessed at.
- Expression reading is a hint, not a fact: it needs a face at least 40 pixels
  wide, roughly facing the camera. Its accuracy has not been measured.
- Banknotes: the backs carry Jawi issuer text and outlined numerals that OCR
  cannot read, so only a colour guess is given; an answer takes about 7 s.
- The D435i runs at USB 2 speed with the current cables, and the colour and
  depth cameras are not yet calibrated against each other.

Planned next steps: a barcode mode and a lighter wake-word alternative to the
physical button.

---

## Acknowledgements

Built as a final-year capstone project. Uses YOLOv8 (Ultralytics), Tesseract
OCR, Piper TTS, and the Raspberry Pi `picamera2` stack.
