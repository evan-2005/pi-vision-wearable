"""Read text out of a camera frame with Tesseract.

Two readers live here:

  run_ocr         signs, labels and pages - whatever text is in view
  run_ocr_sparse  the few scattered tokens on a banknote, for currency.py

Both return a plain string, or NO_TEXT_PHRASE when nothing could be read.
Neither touches the camera or the speaker, so they can be run on a saved
image for testing.
"""

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pytesseract

from fypvision import textregions

# Tesseract's own OpenMP threads cost more than they save on block-sized
# crops: on the Pi 5 one-thread Tesseract read the same frames 3.4x faster.
# The cores are used instead by reading several blocks at once (OCR_WORKERS).
# Inherited by every tesseract process pytesseract starts.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

OCR_PSM            = 6        # tesseract page segmentation mode (assume a block)
# Drop words Tesseract is less than this % sure of. Measured on this camera:
# words it really read score 85-96, words it made up from texture below 60.
OCR_MIN_CONF       = 60
# A read is discarded unless at least this share of the words Tesseract saw
# survived the confidence floor: a few confident words in a sea of rejects
# are coincidence, not text.
OCR_MIN_KEPT       = 0.5
# Hard cap on one Tesseract call. A real block of text reads in 1-4 s; on
# grainy texture Tesseract can grind for minutes over thousands of noise
# "words", and it is better to give up.
OCR_TIMEOUT_S      = 8
# Cap on a whole read, so a cluttered scene with no text in it still answers
# promptly. Checked before each block starts, so the true worst case is this
# plus one OCR_TIMEOUT_S.
OCR_BUDGET_S       = 12
# Blocks read at the same time, one single-threaded tesseract each: one per
# Pi 5 core. With the thread limit above, 6.7x faster than one at a time.
OCR_WORKERS        = 4
# If nothing reads upright, the blocks are tried upside-down (a page held the
# wrong way up). Only blocks where Tesseract saw some glyph group are worth
# that second read. Not more than one: a two-word sign upside-down reads as
# two garbled groups, and a higher bar skipped it.
OCR_RETRY_MIN_BOXES = 1
# Sparse-text pass (currency): sizes to read at, and the confidence floors a
# number or word must clear to be trusted (see _meaningful_tokens).
OCR_SPARSE_TARGET_SIZES = (1600, 800)   # longest side, px, of each read
OCR_DIGIT_MIN_CONF  = 90
OCR_WORD_MIN_CONF   = 50
# Banknote localisation: how colourful a pixel must be to count as note (white
# walls sit near 30, notes 50+), the width the search runs at, and the
# smallest blob, as a fraction of the frame, still treated as a note.
NOTE_MIN_SATURATION = 50
NOTE_SEARCH_WIDTH   = 640
NOTE_MIN_AREA_FRAC  = 0.02
# A pale band on a note (the RM5's white strip) splits it into two blobs at
# arm's length; a 15 px close at search width rejoins them (9 px did not).
NOTE_CLOSE_PX       = 15
# Preferred over a bigger blob: a filled rectangle about twice as wide as tall.
# Measured: notes fill 0.81-0.86 at aspect 2.0-2.2; a pillow 0.54 at 1.49.
NOTE_MIN_FILL       = 0.7
NOTE_ASPECT_RANGE   = (1.6, 2.6)
# Large-numeral pass: glyph groups this tall relative to the note crop
# (measured 0.13-0.14 for the RM5 "5" and RM20 "20"; a portrait is 0.41),
# and the values it may report. A lone "1" is left out: on the RM20 a thin
# printed stroke read as "1" at 93%.
NOTE_NUMERAL_HEIGHT = (0.08, 0.25)
NOTE_NUMERAL_VALUES = frozenset({"5", "10", "20", "50", "100"})
# Colour fallback (note_colour): inset from the note's edge, minimum sample,
# share one colour must hold, and the red/orange split for warm notes.
NOTE_COLOUR_INSET      = 0.2
NOTE_COLOUR_MIN_PIXELS = 500
NOTE_COLOUR_DOMINANCE  = 0.6
NOTE_RED_HUE_MAX       = 12
NOTE_RED_SHARE         = (0.1, 0.2)
# Light correction before the colour check: the Minkowski norm of the "Shades of
# Gray" white balance (6 is its published value). A blob this wide, as a share of
# the frame, is a tinted background and not a note.
NOTE_WB_NORM           = 6
NOTE_MAX_WIDTH_FRAC    = 0.98
# The red hibiscus printed on every note front. On pale notes (RM50, RM100) and
# the RM1, whose clear window cuts the blue area short, it is the only thing
# that stands out. Sizes are in px at NOTE_SEARCH_WIDTH; on published photos a
# note is about 6.3 flowers wide and 3.3 high. The colour is taken from a ring
# this many flowers wide around it, and needs this share of tinted pixels: most
# real flowers have 0.3-0.8, a red box on a desk had 0.2.
NOTE_FLOWER_SIZE       = (20, 130)
NOTE_FLOWER_ASPECT     = (0.6, 1.6)
NOTE_FLOWER_MIN_FILL   = 0.4
NOTE_FLOWER_REACH      = (3.9, 2.2)   # from its centre past either note edge
NOTE_FLOWER_RING       = 0.6
NOTE_FLOWER_MIN_TINT   = 0.25
NOTE_FLOWER_MIN_SATURATION = 25
# Spoken when OCR finds nothing. Shared so callers can tell "read something"
# from "read nothing" without matching a literal.
NO_TEXT_PHRASE     = "No readable text found."

_ROTATIONS = {
    90:  cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def rotate_image(img, angle: int):
    """Rotate by a multiple of 90 degrees (0 returns the image unchanged)."""
    if angle == 0:
        return img
    return cv2.rotate(img, _ROTATIONS[angle])


def _ocr_gray(img_bgr):
    """Grayscale with sensor grain removed.

    The median blur matters more than it looks: grain turns into speckle
    that Tesseract 'reads' as thousands of tiny words, slowly.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    return cv2.medianBlur(gray, 3)


def clean_ocr_text(text: str) -> str:
    """Strip OCR junk so TTS doesn't read stray symbols."""
    text = re.sub(r"[|{}\[\]<>_~^`]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# What counts as content when scoring a read: a word of 3+ letters or a
# number of 2+ digits. Shorter fragments are what noise mostly looks like.
_CONTENT_RE = re.compile(r"[A-Za-z]{3,}|[0-9]{2,}")
_ONE_LETTER_WORDS = frozenset("aAI")


def _is_speakable(word: str) -> bool:
    """False for tokens that are OCR debris: bare punctuation, or a lone
    letter that is not a word in its own right ("f", "z")."""
    alnum = [ch for ch in word if ch.isalnum()]
    if not alnum:
        return False
    if len(alnum) == 1 and alnum[0].isalpha():
        return alnum[0] in _ONE_LETTER_WORDS
    return True


def _tesseract_words(processed, psm: int, extra: str = "") -> list:
    """(word, confidence) for everything Tesseract found, in reading order.

    `extra` is appended to the Tesseract config (e.g. a character whitelist).
    Returns an empty list if Tesseract times out or fails: a read that
    cannot finish is treated as "nothing here" rather than crashing the
    trigger.
    """
    try:
        data = pytesseract.image_to_data(
            processed,
            config=f"--psm {psm} {extra}".strip(),
            output_type=pytesseract.Output.DICT,
            timeout=OCR_TIMEOUT_S,
        )
    except RuntimeError as e:   # timeout, or tesseract itself failing
        print(f"[OCR] tesseract gave up (limit {OCR_TIMEOUT_S}s): {e}")
        return []
    found = []
    for word, conf in zip(data["text"], data["conf"]):
        try:
            c = float(conf)
        except (TypeError, ValueError):
            continue
        if c >= 0 and word.strip():     # conf -1 marks layout boxes, not words
            found.append((word, c))
    return found


def score_words(found: list) -> tuple:
    """Turn Tesseract's (word, confidence) pairs into (score, text).

    Words under OCR_MIN_CONF and debris tokens are dropped before they can
    reach TTS, and the whole read is discarded - (0.0, "") - when it has no
    real content or when most of what Tesseract saw had to be dropped.
    Otherwise score = mean confidence x content words x (share kept)^2, so a
    clean read of a sign beats a long stretch of half-recognised noise.
    """
    kept = [(w, c) for w, c in found
            if c >= OCR_MIN_CONF and _is_speakable(w)]
    if not kept:
        return 0.0, ""
    text = clean_ocr_text(" ".join(w for w, _ in kept))
    content = len(_CONTENT_RE.findall(text))
    # Share of the word-like tokens that survived. Bare symbols are left out
    # of the count: a sign's border routinely adds a "|" or "=" or two, and
    # that must not sink a one-word read like "EXIT".
    wordlike = sum(1 for w, _ in found if any(ch.isalnum() for ch in w))
    share_kept = len(kept) / wordlike
    if content == 0 or share_kept < OCR_MIN_KEPT:
        return 0.0, ""
    mean_conf = sum(c for _, c in kept) / len(kept)
    return mean_conf * content * share_kept ** 2, text


def _read_blocks(images: list, deadline: float) -> list:
    """OCR the images, OCR_WORKERS at a time; return [(text, boxes seen), ...]
    in the order given.

    A block not yet started when `deadline` (a time.time() value) passes is
    left unread, and so is every block after it, so the result is always a
    prefix of `images`.
    """
    def read(image):
        if time.time() > deadline:
            return None
        found = _tesseract_words(image, OCR_PSM)
        return score_words(found)[1], len(found)

    with ThreadPoolExecutor(max_workers=OCR_WORKERS) as pool:
        results = list(pool.map(read, images))
    reads = []
    for result in results:
        if result is None:
            break
        reads.append(result)
    if len(reads) < len(images):
        print(f"[OCR] out of time; {len(images) - len(reads)} "
              f"block(s) left unread")
    return reads


def _read_upright_or_flipped(gray, deadline: float) -> tuple:
    """(text, 0 or 180, blocks found) for one way of holding the frame.

    If nothing reads the right way up, the blocks that looked like text are
    read again upside-down, for a page or packet held the wrong way round.
    """
    blocks = textregions.find_blocks(gray)
    upright = _read_blocks([b.image for b in blocks], deadline)
    text = " ".join(t for t, _ in upright if t)
    if text:
        return text, 0, len(blocks)
    # Turning the frame over reverses the reading order of its blocks.
    candidates = [rotate_image(block.image, 180)
                  for block, (_, boxes) in zip(blocks, upright)
                  if boxes >= OCR_RETRY_MIN_BOXES]
    flipped = _read_blocks(candidates[::-1], deadline)
    return " ".join(t for t, _ in flipped if t), 180, len(blocks)


def run_ocr(frame_bgr) -> str:
    """Read the text in a frame, held any way round; NO_TEXT_PHRASE if none.

    The frame is searched for blocks of text and each is read on its own,
    levelled and at a sensible size (see fypvision.textregions). Giving
    Tesseract the whole scene instead took 20-80 s and returned noise.

    The block finder only sees text within 45 degrees of level, so when
    nothing reads the frame is tried again turned a quarter, which with the
    upside-down retry covers every orientation. (Counting text-line shapes
    to pick the likelier turn first was tried: stacked sideways letters
    count as lines too, so it guessed wrong.)
    """
    t0 = time.time()
    deadline = t0 + OCR_BUDGET_S
    gray = _ocr_gray(frame_bgr)
    for turn in (0, 90):
        text, flip, n_blocks = _read_upright_or_flipped(
            rotate_image(gray, turn), deadline)
        if text or time.time() > deadline:
            break

    print(f"[OCR] {n_blocks} block(s), {time.time() - t0:.1f}s, "
          f"read at {(turn + flip) % 360} deg: {text!r}")
    return text or NO_TEXT_PHRASE


def _note_shaped(contour) -> bool:
    """True for a well-filled rectangle with a banknote's proportions."""
    _, (rw, rh), _ = cv2.minAreaRect(contour)
    fill = cv2.contourArea(contour) / max(rw * rh, 1.0)
    aspect = max(rw, rh) / max(min(rw, rh), 1.0)
    return (fill >= NOTE_MIN_FILL
            and NOTE_ASPECT_RANGE[0] <= aspect <= NOTE_ASPECT_RANGE[1])


def find_note_region(frame_bgr):
    """Crop of the most banknote-like coloured blob in the frame, or None.

    Notes are printed in saturated colour, while the usual backdrop (white
    walls, black clothing) is not. Picking the note-shaped (else the largest)
    such blob and cropping to it keeps Tesseract from inventing "words" out of
    the shirt and wall texture around the note. Skin is not masked: the red
    RM10 (hue 11-20) and orange RM20 share skin's hues, and masking them hid
    86% of the RM10. With no note-shaped blob, the printed flower marks the spot.
    """
    hsv, big, scale = _coloured_blobs(frame_bgr)
    # A colourful cushion or bag can outsize the note; prefer note-shaped blobs.
    shaped = [c for c in big if _note_shaped(c)]
    flower = None if shaped else _printed_flower(hsv)
    if flower:
        cx, cy, size = flower
        reach_x, reach_y = (int(r * size) for r in NOTE_FLOWER_REACH)
        x, y, w, h, pad = cx - reach_x, cy - reach_y, 2 * reach_x, 2 * reach_y, 0
    elif big:
        x, y, w, h = cv2.boundingRect(max(shaped or big, key=cv2.contourArea))
        pad = int(0.08 * max(w, h))
    else:
        return None
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(hsv.shape[1], x + w + pad), min(hsv.shape[0], y + h + pad)
    inv = 1.0 / scale
    return frame_bgr[int(y0 * inv):int(y1 * inv), int(x0 * inv):int(x1 * inv)]


def _printed_flower(hsv):
    """(centre x, centre y, size) of the red patch most like the flower, or None.

    That is the one with the most tinted paper around it; a red bottle beside an
    RM50 is larger than its flower.
    """
    red = (((hsv[..., 0] <= 12) | (hsv[..., 0] >= 172))
           & (hsv[..., 1] > 90) & (hsv[..., 2] > 60)).astype(np.uint8)
    red = cv2.morphologyEx(red, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    red = cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(red)
    found = [(int(x + w / 2), int(y + h / 2), int(max(w, h)))
             for x, y, w, h, area in stats[1:]
             if NOTE_FLOWER_SIZE[0] <= max(w, h) <= NOTE_FLOWER_SIZE[1]
             and NOTE_FLOWER_ASPECT[0] <= w / h <= NOTE_FLOWER_ASPECT[1]
             and area >= NOTE_FLOWER_MIN_FILL * w * h]
    # The paper around it must be in view: a fingertip at the frame's edge is not it.
    rows, cols = red.shape
    inside = [f for f in found if f[2] <= f[0] <= cols - f[2]
              and f[2] <= f[1] <= rows - f[2]]
    best = max(inside, key=lambda f: _flower_ring(hsv, f)[1].mean(), default=None)
    if best is None or _flower_ring(hsv, best)[1].mean() < NOTE_FLOWER_MIN_TINT:
        return None
    return best


def _flower_ring(hsv, flower):
    """(pixels on and around the flower, mask of the tinted but not red ones)."""
    cx, cy, size = flower
    reach = int((0.5 + NOTE_FLOWER_RING) * size)
    ring = hsv[max(0, cy - reach):cy + reach, max(0, cx - reach):cx + reach]
    return ring, ((ring[..., 1] > NOTE_FLOWER_MIN_SATURATION) & (ring[..., 2] > 60)
                  & (ring[..., 0] > 30) & (ring[..., 0] < 170))


def _flower_colour(frame_bgr):
    """Paper colour around the printed flower: "cyan", "blue", "purple" or None.

    Only these three: the other notes are saturated enough for _shape_colour.
    """
    hsv = cv2.cvtColor(cv2.GaussianBlur(frame_bgr, (5, 5), 0), cv2.COLOR_BGR2HSV)
    flower = _printed_flower(hsv)
    if flower is None:
        return None
    ring, tinted = _flower_ring(hsv, flower)
    name = _classify_hues(ring[..., 0][tinted].astype(int))
    return name if name in ("cyan", "blue", "purple") else None


def _coloured_blobs(frame_bgr):
    """(small HSV image, large saturated blobs in it, scale) for the note search."""
    scale = NOTE_SEARCH_WIDTH / frame_bgr.shape[1]
    small = cv2.resize(frame_bgr, None, fx=scale, fy=scale,
                       interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(cv2.GaussianBlur(small, (5, 5), 0), cv2.COLOR_BGR2HSV)
    mask = _saturated(hsv).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                            np.ones((NOTE_CLOSE_PX, NOTE_CLOSE_PX), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    big = [c for c in contours
           if cv2.contourArea(c) >= NOTE_MIN_AREA_FRAC * mask.size]
    return hsv, big, scale


def _saturated(hsv):
    return (hsv[..., 1] > NOTE_MIN_SATURATION) & (hsv[..., 2] > 60)


def note_colour(frame_bgr):
    """Main print colour of a note-shaped region, else of the paper around the
    printed flower, or None if unsure.

    Returns "green", "red", "orange", "cyan", "blue" or "purple". Looks at the frame as
    captured and again with the light's tint removed: under a warm or cool lamp
    a white wall counts as coloured and hides the note.
    """
    scale = NOTE_SEARCH_WIDTH / frame_bgr.shape[1]
    small = cv2.resize(frame_bgr, None, fx=scale, fy=scale,
                       interpolation=cv2.INTER_AREA)
    balanced = _white_balance(small)
    return (_combine_colours(_shape_colour(small), _shape_colour(balanced))
            or _combine_colours(_flower_colour(small), _flower_colour(balanced)))


def _combine_colours(seen, corrected):
    """One colour from the raw and light-corrected views, or None if unsure.

    Red and orange lie a few hue steps apart, so a slight tint swaps them; they
    count only when the corrected view shows them. Cyan, blue and purple are
    close together and not calibrated on the camera, so both views must agree.
    """
    if {seen, corrected} & {"cyan", "blue", "purple"}:
        return seen if seen == corrected else None
    if corrected is None:
        return None if seen in ("red", "orange") else seen
    return corrected if seen in (None, corrected) else None


def _white_balance(img_bgr):
    """Remove the light's tint (Shades of Gray; clipped pixels are left out)."""
    pixels = img_bgr.reshape(-1, 3).astype(np.float64)
    unclipped = pixels[pixels.max(axis=1) < 250]
    if len(unclipped) < NOTE_COLOUR_MIN_PIXELS:
        return img_bgr
    light = (unclipped ** NOTE_WB_NORM).mean(axis=0) ** (1 / NOTE_WB_NORM)
    gains = light.mean() / np.maximum(light, 1.0)
    return np.clip(img_bgr * gains, 0, 255).astype(np.uint8)


def _shape_colour(frame_bgr):
    """Main colour inside the largest note-shaped blob of one view, or None.

    Only the inner part of the note is sampled, so fingers holding its edges do
    not count. Measured on the saved frames (OpenCV hue 0-179): RM5 green,
    median hue 53-58; RM10 red, 35% of its warm pixels at hue <= 12; RM20
    orange, 0-4%.
    """
    hsv, big, _ = _coloured_blobs(frame_bgr)
    max_width = NOTE_MAX_WIDTH_FRAC * hsv.shape[1]
    shaped = [c for c in big
              if _note_shaped(c) and cv2.boundingRect(c)[2] < max_width]
    if not shaped:
        return None
    best = max(shaped, key=cv2.contourArea)
    inner = np.zeros(hsv.shape[:2], np.uint8)
    cv2.drawContours(inner, [best], -1, 255, -1)
    _, (rw, rh), _ = cv2.minAreaRect(best)
    k = max(3, int(NOTE_COLOUR_INSET * min(rw, rh)))
    inner = cv2.erode(inner, np.ones((k, k), np.uint8)) > 0
    hue = hsv[..., 0][inner & _saturated(hsv)].astype(int)
    if hue.size < NOTE_COLOUR_MIN_PIXELS:
        return None
    return _classify_hues(hue)


def _classify_hues(hue):
    """Colour name for a set of OpenCV hues, or None when no colour dominates."""
    warm = (hue <= 30) | (hue >= 170)
    # RM5 measured 44-70 and RM50 mostly 77-98 on the device. Median hues in
    # published photos: RM50 83-103, RM1 104-112, RM100 127-163. 101-104 is left
    # unnamed because an RM50 back and an RM1 back meet there.
    groups = {"warm": warm, "green": (hue >= 35) & (hue <= 72),
              "cyan": (hue >= 73) & (hue <= 100),
              "blue": (hue >= 105) & (hue <= 114),
              "purple": (hue >= 115) & (hue <= 169)}
    name, members = max(groups.items(), key=lambda g: g[1].mean())
    if members.mean() < NOTE_COLOUR_DOMINANCE:
        return None
    if name != "warm":
        return name
    w = hue[warm]
    red_share = ((w <= NOTE_RED_HUE_MAX) | (w >= 170)).mean()
    if red_share >= NOTE_RED_SHARE[1]:
        return "red"
    if red_share <= NOTE_RED_SHARE[0]:
        return "orange"
    return None  # between red and orange: do not guess


_SPARSE_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _meaningful_tokens(word: str, conf: float) -> list:
    """Keep only tokens a banknote matcher can use, and only if Tesseract is
    sure of them: short numbers (a denomination) and words of 4+ letters
    (issuer / currency names). Numbers need a higher bar because a wrong one
    is spoken as a wrong amount - real numerals read at ~95 here, while
    texture noise and misreads (a "50" read as "20") sit at or below 85."""
    kept = []
    for token in _SPARSE_TOKEN_RE.findall(word):
        if token.isdigit() and len(token) <= 3 and conf >= OCR_DIGIT_MIN_CONF:
            kept.append(token)
        elif token.isalpha() and len(token) >= 4 and conf >= OCR_WORD_MIN_CONF:
            kept.append(token)
    return kept


def _sparse_read(gray, angles) -> list:
    """Sparse-text OCR of `gray` at each angle and scale; returns tokens."""
    def read(job):
        angle, target = job
        factor = target / max(gray.shape)
        img = cv2.resize(rotate_image(gray, angle), None, fx=factor, fy=factor,
                         interpolation=cv2.INTER_AREA if factor < 1
                         else cv2.INTER_CUBIC)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        found = []
        for word, conf in _tesseract_words(clahe.apply(img), psm=11):
            found += _meaningful_tokens(word, conf)
        print(f"[OCR] sparse {angle:>3} deg @{target}px: {found}")
        return found

    jobs = [(a, t) for a in angles for t in OCR_SPARSE_TARGET_SIZES]
    with ThreadPoolExecutor(max_workers=OCR_WORKERS) as pool:
        return [token for found in pool.map(read, jobs) for token in found]


def _numeral_boxes(gray) -> list:
    """Boxes (x, y, w, h) of large dark glyph groups in a note crop.

    Connected components of the Otsu ink mask whose height is a numeral's
    share of the crop; horizontal neighbours of similar height are merged so
    "20" is one box rather than two."""
    # Equalise first: the RM5's green "5" on green does not separate otherwise.
    flat = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
    _, ink = cv2.threshold(flat, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, _, stats, _ = cv2.connectedComponentsWithStats(ink)
    lo, hi = (f * gray.shape[0] for f in NOTE_NUMERAL_HEIGHT)
    boxes = sorted(tuple(int(v) for v in stats[i, :4]) for i in range(1, n)
                   if lo <= stats[i, 3] <= hi and stats[i, 2] <= 1.2 * stats[i, 3])
    groups = []
    for x, y, w, h in boxes:
        if groups:
            gx, gy, gw, gh = groups[-1]
            if (x - (gx + gw) < 0.6 * h and abs(h - gh) < 0.3 * gh
                    and abs(y - gy) < 0.3 * gh):
                nx, ny = min(gx, x), min(gy, y)
                groups[-1] = (nx, ny, max(gx + gw, x + w) - nx,
                              max(gy + gh, y + h) - ny)
                continue
        groups.append((x, y, w, h))
    return groups


def _numeral_values(reads) -> list:
    """Denominations from (text, conf) numeral reads, or [] if none is sure
    or two different values are: a wrong amount is worse than none."""
    values = {t for t, c in reads
              if t in NOTE_NUMERAL_VALUES and c >= OCR_DIGIT_MIN_CONF}
    return sorted(values) if len(values) == 1 else []


def _read_numerals(gray) -> list:
    """Read each large glyph group of a note crop as one digits-only word.

    Sparse mode returns the RM5's lone "5" at under 50% confidence; read on
    its own as a single word it comes back at 95%."""
    reads = []
    for angle in (0, 180):
        img = rotate_image(gray, angle)
        for x, y, w, h in _numeral_boxes(img):
            pad = int(0.35 * h)
            roi = img[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
            roi = cv2.resize(roi, None, fx=100 / h, fy=100 / h,
                             interpolation=cv2.INTER_CUBIC)
            reads += _tesseract_words(roi, psm=8,
                                      extra="-c tessedit_char_whitelist=0125")
    found = _numeral_values(reads)
    print(f"[OCR] numeral pass: {reads} -> {found}")
    return found


def run_ocr_sparse(frame_bgr) -> str:
    """Read scattered text such as a banknote held in view, in any rotation.

    --psm 6 assumes one tidy block of text and returns noise on a busy scene,
    so this uses --psm 11 (sparse text) on a crop of the note where one can
    be found, falling back to the whole frame. The note is read upright and
    upside-down first (people hold notes either way up); the sideways
    rotations are only tried if that yields no value and the crop is not
    clearly landscape. No further pass starts after OCR_BUDGET_S. Each crop is read at
    two sizes because a large numeral reads best small while fine print needs
    the detail. Tokens from every pass are pooled for the caller to
    keyword-match.
    """
    deadline = time.time() + OCR_BUDGET_S
    region = find_note_region(frame_bgr)
    source = frame_bgr if region is None else region
    print("[OCR] note region: " + (
        "none, using whole frame" if region is None
        else f"found {source.shape[1]}x{source.shape[0]}"))
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)

    # Only a real note value ends the search: an RM1's "1" often reads as "4".
    def keep_looking():
        return (time.time() < deadline
                and not any(t in NOTE_NUMERAL_VALUES for t in tokens))

    landscape = region is not None and gray.shape[1] >= 1.5 * gray.shape[0]

    tokens = _sparse_read(gray, (0, 180))
    if not landscape and keep_looking():
        tokens += _sparse_read(gray, (90, 270))
    # A lone large numeral (the RM5's "5") is missed by sparse mode.
    if region is not None and keep_looking():
        tokens += _read_numerals(gray)
    # No number means the crop may have missed the note, so read the whole
    # frame too.
    if region is not None and keep_looking():
        tokens += _sparse_read(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY),
                               (0, 180))
    return " ".join(tokens) if tokens else NO_TEXT_PHRASE
