# Technical notes and results

The numbers and the inner workings behind the [README](../README.md). Section and table numbers refer to my
Capstone 2 report, *Wearable System for Real-Time Multi-Class Object Detection with Assistive Feedback*
(December 2026), which is not stored in this repository.

## Measured results

Measured on the finished device (Pi 5 8 GB, chest pod v0.6.1, D435i on USB 2)
on 18 December 2026 with `tools/benchmark.py`, which calls the same
handlers as the button and logs one CSV row per trial. Expression accuracy was
scored offline on a laptop.

| Function | Works? | Measurement |
|----------|--------|-------------|
| Describe the scene | Yes | Answer median 3.85 s with depth and the headset playing (n = 50); YOLOv8n 142.9 ms mean (n = 100) |
| Find an object | Yes | Found in 23 of 24 presses; answer median 3.95 s with depth and the headset playing (n = 10) |
| Distance | Yes | Mug at 0.50 m: 0.42 m from depth, 0.45 m from box size (one object, one distance) |
| Read text (25-30 cm) | Yes | CER 0 at 36 pt (5/5 exact), 0.052 at 18 pt, 0.013 at 12 pt |
| No false text | Mostly | 9 of 10 reads of a scene without target text stayed silent |
| Banknote value | Partly | Fronts of RM5/RM10/RM20 read in 9 of 15 presses; **0 wrong values in 48 trials**; backs not readable by OCR |
| Facial expression | Yes | 74.8% of 3,546 labelled FER2013 faces right (offline); weak on sad, afraid, disgusted and contemptuous faces |
| Button and voice | Yes | Spoken cue about 0.5 s after a single press (0.4 s double-press wait + 0.14 s median) |
| Power | Yes | 1 h simulated use: 91 uses, 0 errors, no throttling, about 3 W. Still running after 6 h on a 37 Wh bank; estimated 10-11 h |

**Answer times depend on the headset.** The device plays its cue ("Detecting")
to the end before it takes the picture. With no headset connected it skips that
wait, so those runs measure processing only:

| Function | Headset playing | No headset (processing only) |
|----------|-----------------|------------------------------|
| Describe, with depth | 3.85 s (n = 50) | 2.46 s (n = 20) |
| Describe, without depth | not measured | 1.22 s (n = 20) |
| Find, with depth | 3.95 s (n = 10) | 2.14 s (n = 14) |
| Read text at 36 / 18 / 12 pt | not measured | 2.56 / 4.04 / 4.45 s (n = 5 each) |
| Expression | not measured | 1.20 s (n = 9) |
| Banknote | 10.23 s (n = 6) | 7.04 s (n = 15) |

The 2 s answer target from Capstone 1 is therefore not met in normal use. Playing
the cue, opening the depth stream (about 1.25 s per press) and speech synthesis
(about 0.9 s) each cost far more than detection. The first sentence after a start
takes about 2.5 s longer while the voice loads; in normal use "Ready" absorbs this.
Inference is slower than the 86-114 ms measured in Capstone 1, and I have not found out why.

The samples are small and come from two indoor desk scenes. Section 4.4 of the report checks each
requirement and gives confidence intervals; Section 4.5 lists the limits.

**Banknotes.** The reader accepts all six notes (RM1, 5, 10, 20, 50, 100) from
the printed numeral or the Malay words SATU, SEPULUH, LIMA PULUH and SERATUS.
A lone "1" stays hedged unless SATU or a blue note supports it. When the value
cannot be read, the note's colour gives a hedged guess ("going by its colour it
may be a 20 ringgit note"). The tint of the light is removed first. On 90
altered copies of five saved note frames this raised right guesses from 50 to
67, with no wrong ones.

These colour and flower checks were added after the 48 live trials and have been
tested offline only, not yet live on the device: five real note fronts (RM5,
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
RM100 colours are not yet checked on the camera. Section 4.2.4 of the report traces
each fault and fix.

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
├── hardware/
│   └── chest_pod_v0.6/  # chest pod CAD: CadQuery source, STEP/STL/3MF, assembly guide
├── docs/                # setup guide, this file, README images, function cards
├── preview_capture.py   # dev tool: live MJPEG preview + click-to-OCR in a browser
├── install.sh           # one-command Pi setup (apt, venv, models, systemd unit)
├── .gitignore
└── README.md
```

`preview_capture.py` is a small development aid, not part of the wearable. It
serves a live camera preview on `http://<pi-ip>:8000` with a CAPTURE button that
runs OCR on the shot, handy for aiming the camera and eyeballing what Tesseract
actually sees while tuning.

## Limitations & roadmap

- English only for now (single Piper voice, Latin-script OCR).
- OCR assumes reasonably flat, reasonably lit text. It's an assistive reader,
  not a document scanner. Text seen at a steep angle (perspective, not just
  tilt), text tilted past 45°, and a lone one- or two-character sign such as a
  bus number are not read.
- Detection vocabulary is the COCO class set that ships with YOLOv8n.

- Voice commands are matched against a fixed list of phrases; anything else
  is answered with "I did not catch that" rather than guessed at.
- Expression reading is a hint, not a fact: it needs a face at least 40 pixels
  wide, roughly facing the camera. The 74.8% above is on cropped public photos;
  expect less from the chest.
- Banknotes: the backs carry Jawi issuer text and outlined numerals that OCR
  cannot read, so only a colour guess is given; an answer takes about 10 s with
  the headset playing.
- The D435i runs at USB 2 speed with the current cables, and the colour and
  depth cameras are not yet calibrated against each other.
- It has not been tested with blind users, outdoors or while walking. It does not
  replace a white cane or a guide dog.

Next steps, in order (Section 5.2 of the report): test the newer banknote checks
live on all six notes, cut the depth delay with a USB 3 cable, calibrate the two
cameras, capture while the cue is still playing, detect more object types, run a
study with blind users once ethics approval is granted, and make the pod lighter
and more comfortable.
