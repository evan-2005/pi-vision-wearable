"""One-row report figure, panels (a)-(e), built from the same real captures as the cards.
Run from the repo root:  python docs/function_cards/build_figure.py
Writes docs/function_cards/out/figure_functions.png.
"""
from PIL import Image, ImageDraw

import build_cards as B

PANEL_W, IMG_H, GAP, MARGIN = 760, 428, 40, 40
TITLE, BODY = B.font("segoeuib.ttf", 34), B.font("segoeui.ttf", 27)
GREY, PANEL_BG = "#5F6368", "#F2F2F2"


def panels():
    find_img, find_said = B.find_capture()
    face_img, face = B.scan_result("face")
    note_img, note = B.scan_result("note")
    s = B.SHOTS
    return [
        ("Describe the scene", "Press",
         B.crop(s / "2026-11-16/detection-sidebyside.jpg", (1286, 0, 2566, 720)),
         "1 person, 1 bottle, 1 keyboard and 1 bed ahead. Nearest bed straight ahead, less than a metre."),
        ("Read text aloud", "Double press",
         B.crop(s / "2026-12-04/ocr-blocks.jpg", (0, 42, 1382, 778)),
         "Race Recreation PN2000-3299 BT, BV"),
        ("Find an object", "Hold, say “where is my bottle?”", find_img, find_said),
        ("Identify a banknote", "Hold, say “what note is this?”*", note_img, note["said"]),
        ("Read a facial expression", "Hold, say “how do they look?”*", face_img, face["said"]),
    ]


CREDIT = ("* Phone photos run through the device’s own banknote and face code on a laptop; "
          "the overlays show only what that code found.")


def render():
    items = panels()
    width = 2 * MARGIN + len(items) * PANEL_W + (len(items) - 1) * GAP
    img = Image.new("RGB", (width, 760), "white")
    d = ImageDraw.Draw(img)
    bottom = 0
    for i, (title, given, shot, said) in enumerate(items):
        x, y = MARGIN + i * (PANEL_W + GAP), MARGIN
        d.rectangle((x, y, x + PANEL_W, y + IMG_H), fill=PANEL_BG, outline="#D0D0D0", width=2)
        shot = shot.copy()
        shot.thumbnail((PANEL_W - 4, IMG_H - 4), Image.LANCZOS)
        img.paste(shot, (x + (PANEL_W - shot.width) // 2, y + (IMG_H - shot.height) // 2))

        ty = y + IMG_H + 24
        d.text((x, ty), f"({chr(97 + i)}) {title}", font=TITLE, fill=B.INK)
        d.text((x, ty + 50), f"Input: {given}", font=BODY, fill=GREY)
        lines = B.wrap(d, f"Output: “{said}”", BODY, PANEL_W)
        for j, line in enumerate(lines):
            d.text((x, ty + 88 + j * 34), line, font=BODY, fill=GREY)
        bottom = max(bottom, ty + 88 + len(lines) * 34)
    d.text((MARGIN, bottom + 24), CREDIT, font=B.font("segoeuii.ttf", 24), fill=GREY)
    return img.crop((0, 0, width, bottom + 24 + 30 + MARGIN))


if __name__ == "__main__":
    B.OUT.mkdir(parents=True, exist_ok=True)
    path = B.OUT / "figure_functions.png"
    render().save(path, optimize=True)
    print(path.relative_to(B.ROOT))
