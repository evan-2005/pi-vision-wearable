"""Run the device's real face and banknote code on two phone photos and draw
what it found as a "device view" overlay. Every box, label and number on the
overlay comes from the code's own output.

Needs: OpenCV, pytesseract + Tesseract on PATH, and FYP_MODEL_DIR pointing at
face_detection_yunet_2023mar.onnx and emotion-ferplus-8.onnx (see install.sh).
Run from the repo root:  python docs/function_cards/scan_photos.py
Writes captures/face_scan.jpg, captures/note_scan.jpg and captures/scan_results.json.
"""
import json

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageDraw, ImageEnhance

import build_cards as B  # fonts; also puts the repo root on sys.path
from fypvision import currency, emotion, ocr  # noqa: E402

FACE_PHOTO, NOTE_PHOTO = B.CAPTURES / "group.jpg", B.CAPTURES / "rm20.jpg"
CYAN, AMBER, WHITE, DIM = (0, 229, 255), (255, 184, 0), (255, 255, 255), (150, 160, 170)
ISSUER_WORDS = {"bank", "negara", "malaysia", "ringgit"}


# ---------------------------------------------------------------- drawing
def device_look(bgr):
    """Cooler, darker frame with faint scanlines, so the overlay reads as the device's view."""
    im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(0.55)).enhance(0.8)
    im = Image.blend(im, Image.new("RGB", im.size, (0, 40, 60)), 0.18)
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, im.height, 4):
        d.line((0, y, im.width, y), fill=(0, 0, 0, 28))
    return im


def brackets(d, box, colour, width=4):
    """Viewfinder corners instead of a full rectangle."""
    x0, y0, x1, y1 = box
    n = max(10, int(min(x1 - x0, y1 - y0) * 0.28))
    for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((cx, cy, cx + dx * n, cy), fill=colour, width=width)
        d.line((cx, cy, cx, cy + dy * n), fill=colour, width=width)


def chip(d, x, y, text, colour, size=20, above=True):
    """Dark label with a coloured outline; returns its (x0, y0, x1, y1)."""
    f = B.font("seguisb.ttf", size)
    w, h = d.textlength(text, font=f) + 16, size + 12
    y0 = y - h if above else y
    d.rectangle((x, y0, x + w, y0 + h), fill=(10, 14, 20, 225), outline=colour, width=2)
    d.text((x + 8, y0 + 4), text, font=f, fill=colour)
    return x, y0, x + w, y0 + h


def bar(d, x, y, w, value, colour):
    d.rectangle((x, y, x + w, y + 6), fill=(255, 255, 255, 70))
    d.rectangle((x, y, x + int(w * value), y + 6), fill=colour)


def crop_16x9(im, box, pad):
    """16:9 crop around box, kept inside the image."""
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    w = max(x1 - x0, (y1 - y0) * 16 / 9)
    w = min(w, im.width)
    h = min(w * 9 / 16, im.height)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    left = int(min(max(cx - w / 2, 0), im.width - w))
    top = int(min(max(cy - h / 2, 0), im.height - h))
    return im.crop((left, top, left + int(w), top + int(h)))


# ---------------------------------------------------------------- faces
def scan_faces():
    bgr = cv2.imread(str(FACE_PHOTO))
    if not emotion.available():
        raise SystemExit("face models not found: set FYP_MODEL_DIR")
    faces = emotion.detect_faces(bgr)
    said = emotion.describe(faces)
    # describe() speaks the biggest (nearest) faces first, up to MAX_FACES_SPOKEN.
    order = sorted(faces, key=lambda f: (f["box"][2] - f["box"][0]) * (f["box"][3] - f["box"][1]),
                   reverse=True)

    im = device_look(bgr)
    d = ImageDraw.Draw(im, "RGBA")
    ranked = list(enumerate(order, 1))
    colours = {rank: ((AMBER if f["label"] == "happy" else CYAN)
                      if rank <= emotion.MAX_FACES_SPOKEN else DIM) for rank, f in ranked}
    for rank, face in ranked:
        brackets(d, face["box"], colours[rank])
    for rank, face in reversed(ranked):  # spoken faces' labels end up on top
        x0, y0 = face["box"][:2]
        if rank <= emotion.MAX_FACES_SPOKEN:
            text = f"{rank}  {face['label'] or 'too small'} {face['conf'] * 100:.0f}%"
        else:
            text = f"{rank}  not spoken"
        _, cy0, cx1, _ = chip(d, x0, y0 - 6, text, colours[rank])
        bar(d, x0, cy0 - 10, cx1 - x0, face["conf"], colours[rank])

    union = (min(f["box"][0] for f in faces), min(f["box"][1] for f in faces) - 60,
             max(f["box"][2] for f in faces), max(f["box"][3] for f in faces))
    out = crop_16x9(im, union, pad=70)
    d = ImageDraw.Draw(out, "RGBA")
    chip(d, 14, 14, "FACE MODE", WHITE, above=False)
    chip(d, 14, out.height - 14,
         f"{len(faces)} FACES · NEAREST {min(len(faces), emotion.MAX_FACES_SPOKEN)} SPOKEN", WHITE)
    out.save(B.CAPTURES / "face_scan.jpg", quality=92)
    return {"said": said, "faces": [{"label": f["label"], "conf": round(f["conf"], 2)} for f in order]}


# ---------------------------------------------------------------- banknote
def word_boxes(bgr):
    """Words the banknote reader keeps, with where they are: the whole-frame,
    upright, 1600 px pass of run_ocr_sparse, with boxes asked for this time."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    factor = ocr.OCR_SPARSE_TARGET_SIZES[0] / max(gray.shape)
    img = cv2.resize(gray, None, fx=factor, fy=factor,
                     interpolation=cv2.INTER_CUBIC if factor > 1 else cv2.INTER_AREA)
    img = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(img)
    data = pytesseract.image_to_data(img, config="--psm 11", output_type=pytesseract.Output.DICT)
    found = []
    for i, word in enumerate(data["text"]):
        conf = float(data["conf"][i])
        tokens = ocr._meaningful_tokens(word, conf) if conf >= 0 else []
        if tokens:
            x, y, w, h = (int(data[k][i] / factor) for k in ("left", "top", "width", "height"))
            found.append((" ".join(tokens), conf, (x, y, x + w, y + h)))
    return found


def scan_note():
    bgr = cv2.imread(str(NOTE_PHOTO))
    text = ocr.run_ocr_sparse(bgr)
    read = "" if text == ocr.NO_TEXT_PHRASE else text
    said = currency.identify(read)
    words = word_boxes(bgr)

    im = device_look(bgr)
    d = ImageDraw.Draw(im, "RGBA")
    for word, conf, (x0, y0, x1, y1) in words:
        if word.isdigit():
            brackets(d, (x0 - 10, y0 - 10, x1 + 10, y1 + 10), AMBER, width=5)
            chip(d, x0 - 10, y0 - 18, f"VALUE {word}  {conf:.0f}%", AMBER, size=24)
        elif word.lower() in ISSUER_WORDS:
            d.rectangle((x0 - 4, y0 - 4, x1 + 4, y1 + 4), outline=CYAN, width=3)
        else:
            d.rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), outline=DIM + (200,), width=2)

    issuer = [b for w, _, b in words if w.lower() in ISSUER_WORDS]
    if issuer:
        x0, y0 = min(b[0] for b in issuer), min(b[1] for b in issuer)
        chip(d, x0 - 4, y0 - 10, "ISSUER", CYAN)
    note_area = (min(b[0] for _, _, b in words), min(b[1] for _, _, b in words),
                 max(b[2] for _, _, b in words), max(b[3] for _, _, b in words))
    out = crop_16x9(im, note_area, pad=90)
    d = ImageDraw.Draw(out, "RGBA")
    chip(d, 14, 14, "BANKNOTE MODE", WHITE, above=False)
    value = next((w for w, _, _ in words if w.isdigit()), None)
    if value and "looks like a" in said and "not sure" not in said:
        chip(d, 14, out.height - 14, f"RESULT: RM{value}", AMBER, size=24)
    out.save(B.CAPTURES / "note_scan.jpg", quality=92)
    return {"said": said, "read": read}


if __name__ == "__main__":
    results = {"face": scan_faces(), "note": scan_note()}
    (B.CAPTURES / "scan_results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
