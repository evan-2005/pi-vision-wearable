"""Evaluation harness for the CP2 report: runs the real handlers, logs timings.

Run on the Pi from ~/fyp with the service stopped (it needs the camera):

    venv/bin/python tools/benchmark.py infer 100              # inference only
    venv/bin/python tools/benchmark.py detect 50 --label desk  # press, timed
    venv/bin/python tools/benchmark.py read 5 --label page1     # double press
    venv/bin/python tools/benchmark.py note 3 --label RM20      # banknote
    venv/bin/python tools/benchmark.py face 10 --label group
    venv/bin/python tools/benchmark.py soak --target cup        # simulated wearer until power dies

One CSV row per trial goes to ~/fyp/bench/<mode>.csv, flushed and fsynced so
a soak run on a battery keeps every row up to the moment power is lost.
Times are from the trigger: t_cue = the spoken cue ("Detecting.") starts,
t_answer = the answer starts playing, which is what the wearer waits for.
"""
import argparse
import csv
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main  # noqa: E402  (the wearable itself; nothing runs on import)
from fypvision import currency, depth, distance, emotion, finder, ocr  # noqa: E402

OUT_DIR = Path.home() / "fyp" / "bench"
# Soak usage mix (a guess at everyday use, not measured from real wearers).
SOAK_MIX = {"detect": 50, "read": 20, "find": 15, "note": 5, "face": 10}
SOAK_GAP_S = (10.0, 60.0)
SOAK_SEED = 2026
TRIAL_GAP_S = 2.0

_trial = {}


def _vc(*args: str) -> str:
    try:
        return subprocess.run(["vcgencmd", *args], capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def health() -> dict:
    """CPU temperature, throttle flags and the 5 V input voltage."""
    temp = re.search(r"([\d.]+)", _vc("measure_temp"))
    volts = re.search(r"EXT5V_V.*?=([\d.]+)V", _vc("pmic_read_adc"))
    return {"temp_c": float(temp.group(1)) if temp else None,
            "throttled": _vc("get_throttled").split("=")[-1],
            "ext5v_v": float(volts.group(1)) if volts else None}


def _wrap(module, name: str, after) -> None:
    """Replace module.name with a version that calls after(result, args, secs)."""
    original = getattr(module, name)

    def wrapper(*args, **kwargs):
        t = time.monotonic()
        result = original(*args, **kwargs)
        after(result, args, time.monotonic() - t)
        return result
    setattr(module, name, wrapper)


def _install_probes() -> None:
    original_play = main.play_wav

    def play(path):
        _trial.setdefault("plays", []).append(time.monotonic() - _trial["t0"])
        return original_play(path)
    main.play_wav = play

    def on_detect(result, args, _secs):
        phrase, detections = result
        h, w = args[0].shape[:2]
        _trial["phrase"] = phrase
        _trial["detections"] = [{
            "label": d["label"], "conf": round(d["conf"], 3),
            "box": [round(v) for v in d["box"]],
            "distance_m": d["distance_m"],
            # What the size prior alone would have said, for comparison.
            "size_estimate_m": getattr(distance.estimate_distance(
                d["label"], d["box"], w, h), "metres", None),
        } for d in detections]
    _wrap(main, "run_detection", on_detect)

    def on_grab(result, _args, secs):
        _trial["depth"] = result is not None
        _trial["depth_s"] = round(secs, 3)
    _wrap(depth, "grab", on_grab)

    def on_text(result, _args, secs):
        _trial["text"] = result
        _trial["ocr_s"] = round(secs, 3)
    _wrap(ocr, "run_ocr", on_text)
    _wrap(ocr, "run_ocr_sparse", on_text)

    def on_answer(result, _args, _secs):
        _trial["phrase"] = result
    _wrap(currency, "identify", on_answer)
    _wrap(finder, "find_in_detections", on_answer)  # find's answer, not the scene's

    def add_time(key):
        def after(_result, _args, secs):
            _trial[key] = round(_trial.get(key, 0.0) + secs, 3)
        return after
    _wrap(main, "capture_frame", add_time("capture_s"))
    _wrap(main, "synthesize", add_time("tts_s"))       # summed over cue + answer
    _wrap(main, "save_report", add_time("report_s"))

    def on_faces(result, _args, secs):
        _trial["faces"] = [{"label": f.get("label"), "conf": f.get("conf")}
                           for f in result]
        _trial["faces_s"] = round(secs, 3)
    _wrap(emotion, "detect_faces", on_faces)


def _timed_predict(model):
    original = model.predict

    def predict(*args, **kwargs):
        t = time.monotonic()
        result = original(*args, **kwargs)
        _trial["infer_ms"] = round((time.monotonic() - t) * 1000, 1)
        return result
    model.predict = predict


def run_trial(writer, fh, mode: str, label: str, n: int, handler) -> None:
    _trial.clear()
    _trial["t0"] = time.monotonic()
    error = ""
    try:
        handler()
    except Exception as e:  # logged, not raised: one bad trial must not end a soak
        error = f"{type(e).__name__}: {e}"
    total = time.monotonic() - _trial["t0"]
    plays = _trial.get("plays", [])
    row = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": mode,
        "label": label, "trial": n,
        "t_cue_s": round(plays[0], 3) if plays else None,
        "t_answer_s": round(plays[-1], 3) if len(plays) > 1 else None,
        "total_s": round(total, 3),
        "infer_ms": _trial.get("infer_ms"), "depth": _trial.get("depth"),
        "depth_s": _trial.get("depth_s"), "ocr_s": _trial.get("ocr_s"),
        "faces_s": _trial.get("faces_s"), "capture_s": _trial.get("capture_s"),
        "tts_s": _trial.get("tts_s"), "report_s": _trial.get("report_s"),
        "phrase": _trial.get("phrase"), "text": _trial.get("text"),
        "detections": json.dumps(_trial.get("detections")),
        "faces": json.dumps(_trial.get("faces")),
        "error": error, **health(),
    }
    writer.writerow(row)
    fh.flush()
    os.fsync(fh.fileno())
    print(f"[BENCH] {mode} {label} #{n}: answer {row['t_answer_s']} s, "
          f"infer {row['infer_ms']} ms, {row['phrase'] or row['text']!r}")


def main_cli() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["infer", "detect", "find", "read",
                                         "note", "face", "soak"])
    parser.add_argument("n", nargs="?", type=int, default=1)
    parser.add_argument("--label", default="")
    parser.add_argument("--target", default="bottle", help="for find mode")
    args = parser.parse_args()

    _install_probes()
    model = main.YOLO(str(main.MODEL_PATH), task="detect")
    picam2 = main.init_camera()
    model.predict(main.capture_frame(picam2), imgsz=640, verbose=False)  # warm-up
    _timed_predict(model)

    handlers = {
        "infer": lambda: model.predict(main.capture_frame(picam2), imgsz=640,
                                       verbose=False),
        "detect": lambda: main.handle_short_press(picam2, model),
        "find": lambda: main.handle_find_object(picam2, model, args.target),
        "read": lambda: main.handle_long_press(picam2),
        "note": lambda: main.handle_currency(picam2),
        "face": lambda: main.handle_emotion(picam2),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{args.mode}.csv"
    new = not out.exists()
    fields = ["time", "mode", "label", "trial", "t_cue_s", "t_answer_s",
              "total_s", "infer_ms", "depth", "depth_s", "ocr_s", "faces_s",
              "capture_s", "tts_s", "report_s",
              "phrase", "text", "detections", "faces", "error",
              "temp_c", "throttled", "ext5v_v"]
    with open(out, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        if new:
            writer.writeheader()
        try:
            if args.mode == "soak":
                # Simulated wearer: weighted random function, random idle gap.
                # Seeded so the same sequence can be replayed.
                rng = random.Random(SOAK_SEED)
                modes, weights = zip(*SOAK_MIX.items())
                n = 0
                while True:  # ends when the battery (or `timeout`) does
                    n += 1
                    mode = rng.choices(modes, weights)[0]
                    run_trial(writer, fh, mode, "soak", n, handlers[mode])
                    time.sleep(rng.uniform(*SOAK_GAP_S))
            for n in range(1, args.n + 1):
                run_trial(writer, fh, args.mode, args.label, n, handlers[args.mode])
                time.sleep(TRIAL_GAP_S)
        finally:
            picam2.stop()
    print(f"[BENCH] wrote {out}")


if __name__ == "__main__":
    main_cli()
