"""Save one raw frame exactly as handle_currency sees it, for offline debugging.

    venv/bin/python tools/grab_frame.py RM20_back   # -> ~/fyp/bench/frames/RM20_back.png
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main  # noqa: E402

out = Path.home() / "fyp" / "bench" / "frames"
out.mkdir(parents=True, exist_ok=True)
picam2 = main.init_camera()
try:
    picam2.autofocus_cycle()
    path = out / f"{sys.argv[1]}.png"
    cv2.imwrite(str(path), main.capture_frame(picam2, full_res=True))
    print(f"saved {path}")
finally:
    picam2.stop()
