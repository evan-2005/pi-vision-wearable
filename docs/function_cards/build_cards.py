"""One explainer card per wearable function, built from real device captures.
Run from the repo root:  python docs/function_cards/build_cards.py
Cards land in docs/function_cards/out/. Needs Pillow and the Windows Segoe UI fonts.

The face and banknote cards use phone photos run through the device's own code:
scan_photos.py writes captures/*_scan.jpg and scan_results.json for them.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fypvision import distance, finder  # noqa: E402  (real phrasing for the find card)

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
SHOTS = ROOT / "test-shots"
CAPTURES = HERE / "captures"
PHOTO_LABEL = "ON A PHONE PHOTO"
PHOTO_SOURCE = "Phone photo, run through the device code on a laptop"

W, H = 1920, 1080
BG, INK, MUTED, CARD, LINE = "#F6F4EF", "#1B1B1F", "#6B6A66", "#FFFFFF", "#D9D5CC"
PRESS, DOUBLE, HOLD, POWER = "#1F5FBF", "#1E7F47", "#C2541A", "#B3261E"
FONTS = "C:/Windows/Fonts/"


def font(name, size):
    return ImageFont.truetype(FONTS + name, size)


def tint(hex_colour, amount=0.88):
    """Mix a colour toward white, for bubble fills."""
    rgb = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]
    return tuple(int(c + (255 - c) * amount) for c in rgb)


def wrap(draw, text, fnt, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=fnt) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


def text_block(draw, xy, text, fnt, width, fill=INK, gap=1.25):
    """Draw wrapped text; return the y below it."""
    x, y = xy
    for line in wrap(draw, text, fnt, width):
        draw.text((x, y), line, font=fnt, fill=fill)
        y += int(fnt.size * gap)
    return y


# ---------------------------------------------------------------- captures
def crop(path, box):
    return Image.open(path).convert("RGB").crop(box)


def find_capture():
    """Full-res frame with only the bottle boxed, plus the sentence the finder code gives."""
    img = Image.open(SHOTS / "2026-11-16/ocr-frame.jpg").convert("RGB")
    box = (1150, 103, 1285, 571)  # YOLOv8n's bottle box from detection-annotated.jpg, at full res
    det = [{"label": "bottle", "box": box, "conf": 0.79, "distance_m": 1.1}]
    said = finder.find_in_detections(det, finder.normalise_target("where is my bottle"),
                                     img.width, distance.describe_direction,
                                     distance.describe_distance)
    d = ImageDraw.Draw(img)
    d.rectangle(box, outline=HOLD, width=9)
    label = "bottle 0.79  ~1.1m"
    f = font("segoeuib.ttf", 46)
    tw = d.textlength(label, font=f)
    d.rectangle((box[0], box[1] - 62, box[0] + tw + 24, box[1]), fill=HOLD)
    d.text((box[0] + 12, box[1] - 60), label, font=f, fill="white")
    return img, said


def scan_result(key):
    """Overlay image and result that scan_photos.py saved for one photo ("face" or "note")."""
    results = json.loads((CAPTURES / "scan_results.json").read_text())
    return Image.open(CAPTURES / f"{key}_scan.jpg").convert("RGB"), results[key]


# ---------------------------------------------------------------- panels
def panel(draw, x, y, w, h, label):
    draw.text((x, y - 44), label, font=font("seguisb.ttf", 24), fill=MUTED)
    draw.rounded_rectangle((x, y, x + w, y + h), 22, fill=CARD, outline=LINE, width=2)


def trigger_panel(draw, x, y, w, h, c):
    panel(draw, x, y, w, h, "1  TRIGGER")
    cx, cy = x + w // 2, y + 120
    draw.ellipse((cx - 78, cy - 78, cx + 78, cy + 78), fill=tint(c["colour"], 0.75))
    draw.ellipse((cx - 60, cy - 60, cx + 60, cy + 60), fill=c["colour"])
    draw.text((cx, cy), c["badge"], font=font("segoeuib.ttf", 40), fill="white", anchor="mm")

    # timing strip: button down = raised segment
    ty, base = y + 270, y + 300
    draw.text((x + 24, ty - 30), "button", font=font("segoeui.ttf", 20), fill=MUTED)
    pts, sx = [(x + 24, base)], x + 24
    for start, end in c["pulses"]:
        pts += [(sx + start, base), (sx + start, ty), (sx + end, ty), (sx + end, base)]
    pts.append((x + w - 24, base))
    draw.line(pts, fill=c["colour"], width=5, joint="curve")
    yy = text_block(draw, (x + 24, base + 10), c["timing"], font("segoeui.ttf", 20), w - 48,
                    fill=MUTED)

    yy = max(yy + 30, y + 380)
    if c.get("you_say"):
        draw.text((x + 24, yy), "Then say", font=font("seguisb.ttf", 24), fill=MUTED)
        yy += 40
        for phrase in c["you_say"]:
            yy = text_block(draw, (x + 24, yy), f"\u201c{phrase}\u201d",
                            font("segoeuii.ttf", 30), w - 48) + 14
    text_block(draw, (x + 24, max(yy + 10, y + h - 150)), c["trigger_note"],
               font("segoeui.ttf", 22), w - 48, fill=MUTED)


def camera_panel(img, draw, x, y, w, h, c):
    panel(draw, x, y, w, h, "2  " + c.get("cam_label", "WHAT THE CAMERA SEES"))
    inner = w - 40
    if c.get("timeline"):
        bottom = timeline(draw, x + 20, y + 20, inner, c)
    elif c.get("image") is None:
        ph = int(inner * 9 / 16)
        draw.rounded_rectangle((x + 20, y + 20, x + 20 + inner, y + 20 + ph), 14,
                               fill="#EFEDE7", outline=c["colour"], width=4)
        draw.text((x + w // 2, y + 20 + ph // 2), c["placeholder"],
                  font=font("seguisb.ttf", 34), fill=c["colour"], anchor="mm", align="center")
        bottom = y + 20 + ph
    else:
        shot = c["image"].copy()
        shot.thumbnail((inner, int(h * 0.62)), Image.LANCZOS)
        ox = x + 20 + (inner - shot.width) // 2
        img.paste(shot, (ox, y + 20))
        bottom = y + 20 + shot.height
    text_block(draw, (x + 24, bottom + 22), c["caption"], font("segoeui.ttf", 25), w - 48)
    fs = font("segoeuii.ttf", 20)
    n = len(wrap(draw, c["source"], fs, w - 48))
    text_block(draw, (x + 24, y + h - 20 - n * 25), c["source"], fs, w - 48, fill=MUTED)


def timeline(draw, x, y, w, c):
    """Button-hold timeline in place of a camera frame; returns the y below it."""
    h = int(w * 9 / 16)
    draw.rounded_rectangle((x, y, x + w, y + h), 14, fill="#EFEDE7")
    draw.text((x + 30, y + 26), "What a long hold does", font=font("seguisb.ttf", 28), fill=INK)
    bx0, bx1, by = x + 50, x + w - 50, y + 170
    draw.rounded_rectangle((bx0, by - 12, bx1, by + 12), 12, fill=tint(c["colour"], 0.7))
    span, col = c["timeline"][-1][0], (w - 60) // len(c["timeline"])
    for i, (t, head, body) in enumerate(c["timeline"]):
        mx = bx0 + (bx1 - bx0) * t / span
        draw.ellipse((mx - 22, by - 22, mx + 22, by + 22), fill=c["colour"])
        draw.text((mx, by - 44), f"{t:g} s", font=font("segoeuib.ttf", 26), fill=c["colour"],
                  anchor="ms")
        # labels sit in even columns: 0 s and 0.8 s are too close to label under the dots
        tx = x + 30 + i * col
        draw.line((mx, by + 22, tx + 12, by + 70), fill=c["colour"], width=2)
        draw.text((tx, by + 76), head, font=font("seguisb.ttf", 24), fill=INK)
        text_block(draw, (tx, by + 112), body, font("segoeui.ttf", 21), col - 24, fill=MUTED)
    return y + h


def pipeline_panel(draw, x, y, w, h, c):
    panel(draw, x, y, w, h, "3  INSIDE THE PI")
    steps = c["steps"]
    gap = 34
    bh = min(112, (h - 40 - gap * (len(steps) - 1)) // len(steps))
    by = y + 20 + (h - 40 - bh * len(steps) - gap * (len(steps) - 1)) // 2
    f, fs = font("seguisb.ttf", 23), font("segoeui.ttf", 19)
    for i, (title, sub) in enumerate(steps):
        draw.rounded_rectangle((x + 20, by, x + w - 20, by + bh), 14,
                               fill=tint(c["colour"], 0.9), outline=c["colour"], width=2)
        draw.text((x + 36, by + 16), title, font=f, fill=INK)
        text_block(draw, (x + 36, by + 50), sub, fs, w - 72, fill=MUTED, gap=1.2)
        if i < len(steps) - 1:
            ax, ay = x + w // 2, by + bh
            draw.line((ax, ay + 4, ax, ay + gap - 6), fill=c["colour"], width=3)
            draw.polygon([(ax - 8, ay + gap - 12), (ax + 8, ay + gap - 12), (ax, ay + gap - 2)],
                         fill=c["colour"])
        by += bh + gap


def speech_panel(draw, x, y, w, h, c):
    panel(draw, x, y, w, h, "4  IT SAYS")
    draw.text((x + 24, y + 24), c["said_label"], font=font("seguisb.ttf", 22), fill=c["colour"])
    fq = font("seguisb.ttf", 32 if len(c["said"]) < 70 else 27)
    lines = wrap(draw, f"\u201c{c['said']}\u201d", fq, w - 92)
    bh = len(lines) * int(fq.size * 1.3) + 50
    bx, by = x + 20, y + 66
    draw.rounded_rectangle((bx, by, x + w - 20, by + bh), 26, fill=tint(c["colour"], 0.86))
    draw.polygon([(bx + 46, by + bh), (bx + 92, by + bh), (bx + 40, by + bh + 34)],
                 fill=tint(c["colour"], 0.86))
    ty = by + 24
    for line in lines:
        draw.text((bx + 26, ty), line, font=fq, fill=INK)
        ty += int(fq.size * 1.3)

    ny = by + bh + 70
    for head, body in c["notes"]:
        draw.text((x + 24, ny), head, font=font("seguisb.ttf", 22), fill=MUTED)
        ny = text_block(draw, (x + 24, ny + 32), body, font("segoeui.ttf", 22), w - 48) + 20


def arrow(draw, x, y):
    draw.polygon([(x - 9, y - 16), (x + 9, y), (x - 9, y + 16)], fill=LINE)


def render(c):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 22, H), fill=c["colour"])
    d.text((70, 44), c["num"], font=font("segoeuib.ttf", 64), fill=c["colour"])
    d.text((170, 40), c["title"], font=font("segoeuib.ttf", 64), fill=INK)
    d.text((172, 124), c["gesture"], font=font("seguisb.ttf", 32), fill=c["colour"])
    d.text((W - 60, 58), "Pi Vision Wearable", font=font("seguisb.ttf", 26), fill=MUTED, anchor="ra")
    d.text((W - 60, 96), "function guide", font=font("segoeui.ttf", 22), fill=MUTED, anchor="ra")

    top, ph = 250, 730
    cols = [(70, 320), (430, 760), (1230, 300), (1570, 300)]
    trigger_panel(d, *cols[0][:1], top, cols[0][1], ph, c)
    camera_panel(img, d, cols[1][0], top, cols[1][1], ph, c)
    pipeline_panel(d, cols[2][0], top, cols[2][1], ph, c)
    speech_panel(d, cols[3][0], top, cols[3][1], ph, c)
    for (x, wdt), _ in zip(cols, cols[1:]):
        arrow(d, x + wdt + 20, top + ph // 2)

    d.line((70, H - 64, W - 60, H - 64), fill=LINE, width=2)
    d.text((70, H - 50), "Runs entirely on the Raspberry Pi 5. No internet, and no image ever leaves the device.",
           font=font("segoeui.ttf", 22), fill=MUTED)
    return img


# ---------------------------------------------------------------- the cards
def cards():
    find_img, find_said = find_capture()
    face_img, face = scan_result("face")
    note_img, note = scan_result("note")
    spoken = min(len(face["faces"]), 3)
    voice_steps = ("Listen", "Headset mic, offline Vosk speech recognition")
    return [
        dict(num="01", title="Describe the scene", gesture="Press once", colour=PRESS,
             badge="1\u00d7", pulses=[(30, 70)], timing="acted on 0.4 s after release",
             trigger_note="The everyday action: what is around me, and how far away.",
             image=crop(SHOTS / "2026-11-16/detection-sidebyside.jpg", (1286, 0, 2566, 720)),
             caption="YOLOv8n found a person, a bottle, a keyboard and the desk (read as a "
                     "\u201cbed\u201d at low confidence), each with an estimated distance.",
             source="Real capture from the device, 16 Nov 2026",
             steps=[("Capture", "Camera Module 3 frame, 2304\u00d71296"),
                    ("Detect objects", "YOLOv8n on NCNN, about 85 ms on the Pi 5 CPU"),
                    ("Measure distance", "RealSense depth if plugged in, else box size"),
                    ("Build a sentence", "Count by class, name the nearest one"),
                    ("Speak", "Piper voice to the Bluetooth headset")],
             said_label="DEVICE SAID",
             said="1 person, 1 bottle, 1 keyboard and 1 bed ahead. Nearest bed straight ahead, less than a metre.",
             notes=[("Directions", "\u201cto your left\u201d, \u201cstraight ahead\u201d or "
                                   "\u201cto your right\u201d, by where the object sits in the frame.")]),
        dict(num="02", title="Read text", gesture="Press twice, or hold and say \u201cread this\u201d",
             colour=DOUBLE, badge="2\u00d7", pulses=[(30, 60), (100, 130)],
             timing="two presses within 0.4 s",
             trigger_note="Works without speech, for signs, labels and book pages.",
             image=crop(SHOTS / "2026-12-04/ocr-blocks.jpg", (0, 42, 1382, 778)),
             caption="Every text block it found. Green was read; red and orange were rejected. "
                     "The card lay sideways, so it read the frame again turned 90\u00b0.",
             source="Real capture from the device, 4 Dec 2026",
             steps=[("Lock focus", "One autofocus cycle, wait for it to settle"),
                    ("Find text blocks", "Line-shaped blobs grouped into blocks"),
                    ("Level each block", "Rotate flat, scale letters to a readable size"),
                    ("Read", "Tesseract on each block, in parallel"),
                    ("Filter", "Drop low-confidence words and noise")],
             said_label="DEVICE SAID", said="Race Recreation PN2000-3299 BT, BV",
             notes=[("Tip", "Hold text 20\u201330 cm from the camera. Small print at arm\u2019s "
                            "length is the current limit.")]),
        dict(num="03", title="Find an object", gesture="Hold, then ask for it", colour=HOLD,
             badge="HOLD", pulses=[(30, 200)], timing="held 0.8 s, then speak after the beep",
             you_say=["where is my bottle", "find my phone"],
             trigger_note="Stops listening when you stop talking.",
             image=find_img,
             caption="Only the object asked for is reported: its direction, and how far away it is.",
             source="Real frame from the device, 16 Nov 2026; sentence from the finder code",
             steps=[voice_steps,
                    ("Understand", "\u201cmy bottle\u201d becomes the class bottle"),
                    ("Detect objects", "YOLOv8n, keep only bottles"),
                    ("Pick the nearest", "Closest match, or most confident"),
                    ("Speak", "Direction plus rough distance")],
             said_label="IT SAYS FOR THIS FRAME", said=find_said,
             notes=[("If it is not there", "\u201cNo bottle in view.\u201d"),
                    ("Can find", "phone, bottle, cup, chair, bag, laptop, book, people and more")]),
        dict(num="04", title="Read a facial expression", gesture="Hold, then ask how they look",
             colour=HOLD, badge="HOLD", pulses=[(30, 200)],
             timing="held 0.8 s, then speak after the beep",
             you_say=["how does she look", "how does he look"],
             trigger_note="Face the person; frontal, well-lit faces read best.",
             image=face_img,
             caption=f"YuNet found {len(face['faces'])} faces and FER+ read each one. The "
                     f"{spoken} biggest, so nearest, are spoken; numbers show the order.",
             source=PHOTO_SOURCE,
             steps=[voice_steps,
                    ("Understand", "\u201chow does she look\u201d means expression"),
                    ("Find faces", "YuNet face detector"),
                    ("Read expression", "FER+, eight expressions"),
                    ("Hedge", "\u201clooks happy\u201d, never \u201cis happy\u201d")],
             said_label=PHOTO_LABEL, said=face["said"],
             notes=[("No face in view", "\u201cI cannot see anyone\u2019s face.\u201d"),
                    ("Note", "An expression is not a feeling, so it says \u201clooks\u201d.")]),
        dict(num="05", title="Identify a banknote", gesture="Hold, then ask what note it is",
             colour=HOLD, badge="HOLD", pulses=[(30, 200)],
             timing="held 0.8 s, then speak after the beep",
             you_say=["what note is this", "how much is this"],
             trigger_note="Malaysian ringgit: RM1, RM5, RM10, RM20, RM50, RM100.",
             image=note_img,
             caption="It read the issuer (blue) and the value 20 (amber). With both, it answers "
                     "without hedging.",
             source=PHOTO_SOURCE,
             steps=[voice_steps,
                    ("Find the note", "Largest strongly coloured patch in the frame"),
                    ("Read it", "Tesseract, sparse text, upright and flipped"),
                    ("Check the issuer", "Needs \u201cBank Negara\u201d or \u201cringgit\u201d"),
                    ("Answer", "The value, or a hedge when it is unsure")],
             said_label=PHOTO_LABEL, said=note["said"],
             notes=[("On the device, a RM50 on a white card","\u201cI can see 50. It may be a 50 ringgit "
                                                   "note, but I am not sure.\u201d"),
                    ("Limit", "Reads the value only. It cannot tell if a note is genuine.")]),
        dict(num="06", title="Turn off safely", gesture="Keep holding for 5 seconds",
             colour=POWER, badge="5 s", pulses=[(30, 250)], timing="held for 5 s in total",
             you_say=["yes"],
             trigger_note="Say yes after the beep. With no headset it powers off without asking.",
             cam_label="HOW THE HOLD WORKS (NO CAMERA)",
             timeline=[(0, "Press", "The button goes down"),
                       (0.8, "Voice hold", "A spoken command would start here"),
                       (5, "Turn off?", "It asks before powering off")],
             caption="The 5-second hold passes through a voice hold on the way, so the device "
                     "always asks before it turns off. Anything but \u201cyes\u201d keeps it on.",
             source="Wait about 10 seconds before unplugging the power bank",
             steps=[("Hold 5 s", "Long enough that it is never an accident"),
                    ("Ask", "\u201cTurn off? Say yes after the beep.\u201d"),
                    ("Listen", "Vosk waits for a spoken yes"),
                    ("Shut down", "Clean systemctl poweroff, SD card safe")],
             said_label="IT SAYS", said="Turn off? Say yes after the beep.",
             notes=[("You say \u201cyes\u201d", "\u201cShutting down.\u201d"),
                    ("Anything else, or silence", "\u201cStaying on.\u201d")]),
    ]


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for c in cards():
        name = OUT / f"card_{c['num']}_{c['title'].lower().replace(' ', '_')}.png"
        render(c).save(name, optimize=True)
        print(name.relative_to(ROOT))
