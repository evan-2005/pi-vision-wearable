"""Scoring and filtering of OCR output, plus an end-to-end read of a sign
(the latter only where the tesseract program is installed)."""

import shutil

import cv2
import numpy as np
import pytest

pytest.importorskip("pytesseract")
from fypvision import ocr  # noqa: E402


def _words(text: str, conf: float) -> list:
    return [(word, conf) for word in text.split()]


def test_confident_words_are_kept_in_order():
    score, text = ocr.score_words(_words("PUSH TO OPEN", 96))

    assert text == "PUSH TO OPEN"
    assert score > 0


def test_low_confidence_words_are_dropped():
    found = _words("Room 204", 95) + [("sagn", 31)]

    assert ocr.score_words(found)[1] == "Room 204"


def test_stray_letters_and_symbols_are_dropped():
    found = _words("EMERGENCY EXIT", 95) + [("f", 70), ("|", 86), ("=", 90)]

    assert ocr.score_words(found)[1] == "EMERGENCY EXIT"


def test_real_one_letter_words_survive():
    assert ocr.score_words(_words("I saw a bus", 92))[1] == "I saw a bus"


def test_read_is_discarded_when_most_of_it_was_noise():
    found = _words("in the app", 93) + _words("ee oS mee nee Ae ae Ne Oh", 20)

    assert ocr.score_words(found) == (0.0, "")


def test_read_with_no_content_is_discarded():
    assert ocr.score_words(_words("a 4 I 2", 90)) == (0.0, "")


def test_nothing_found_scores_zero():
    assert ocr.score_words([]) == (0.0, "")


def test_a_number_counts_as_content():
    assert ocr.score_words([("47", 95)])[1] == "47"


def test_clean_read_outscores_a_noisy_one():
    clean, _ = ocr.score_words(_words("KEEP CLEAR", 95))
    noisy, _ = ocr.score_words(_words("KEEP CLEAR", 95) + _words("xq zv", 10))

    assert clean > noisy > 0


def test_clean_ocr_text_strips_symbols_and_collapses_spaces():
    assert ocr.clean_ocr_text(" EXIT |  [here] ~ ") == "EXIT here"


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_rotate_image_turns_clockwise(angle):
    img = np.zeros((2, 3), np.uint8)
    img[0, 0] = 255                       # marker in the top-left corner

    turned = ocr.rotate_image(img, angle)

    corners = {0: (0, 0), 90: (0, -1), 180: (-1, -1), 270: (-1, 0)}
    assert turned[corners[angle]] == 255


@pytest.mark.skipif(shutil.which("tesseract") is None,
                    reason="needs the tesseract program")
@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_sign_reads_whichever_way_the_camera_is_turned(angle):
    frame = np.full((720, 1280, 3), 255, np.uint8)
    cv2.putText(frame, "EMERGENCY EXIT", (220, 380),
                cv2.FONT_HERSHEY_SIMPLEX, 2.5, (0, 0, 0), 8)

    text = ocr.run_ocr(ocr.rotate_image(frame, angle))

    assert "EXIT" in text


@pytest.mark.parametrize("word, conf, expected", [
    ("50", 95, ["50"]),
    ("50", 85, []),                       # numbers need the higher bar
    ("MALAYSIA", 60, ["MALAYSIA"]),
    ("RM50", 95, []),                     # mixed token: neither rule applies
    ("1234", 96, []),                     # serial-number length
    ("the", 96, []),                      # too short to be an issuer word
])
def test_meaningful_tokens_for_banknotes(word, conf, expected):
    assert ocr._meaningful_tokens(word, conf) == expected


def test_blocks_read_at_once_come_back_in_block_order(monkeypatch):
    # Later blocks finish first; the reads must still line up with the blocks.
    import time as _time

    names = ["alpha", "bravo", "charlie", "delta"]

    def fake_words(image, psm):
        _time.sleep(0.05 * (4 - image))
        return [(names[image], 95)]
    monkeypatch.setattr(ocr, "_tesseract_words", fake_words)
    reads = ocr._read_blocks([0, 1, 2, 3], deadline=_time.time() + 60)
    assert [text for text, _ in reads] == names


def test_blocks_not_started_by_the_deadline_are_left_unread(monkeypatch):
    monkeypatch.setattr(ocr, "_tesseract_words",
                        lambda image, psm: [("word", 95)])
    assert ocr._read_blocks([0, 1, 2], deadline=0) == []


def test_note_crop_with_no_number_falls_back_to_the_whole_frame(monkeypatch):
    # An orange RM20 is masked as skin, so the crop misses the note and reads
    # junk; the whole frame still holds the value.
    frame = np.zeros((400, 600, 3), np.uint8)
    monkeypatch.setattr(ocr, "find_note_region", lambda f: f[:100, :100])
    monkeypatch.setattr(ocr, "_sparse_read", lambda gray, angles: (
        ["BANK", "NEGARA", "20"] if gray.shape == (400, 600) else ["AWAYS"]))

    assert "20" in ocr.run_ocr_sparse(frame).split()


@pytest.mark.parametrize("reads, expected", [
    ([("5", 95)], ["5"]),
    ([("5", 85)], []),                    # numbers need the higher bar
    ([("1", 93)], []),                    # a lone "1" is any thin stroke
    ([("2", 99)], []),                    # not a denomination
    ([("5", 95), ("20", 96)], []),        # two values: say none
    ([("20", 95), ("20", 91), ("5", 40)], ["20"]),
])
def test_numeral_values_only_trust_one_sure_denomination(reads, expected):
    assert ocr._numeral_values(reads) == expected


def test_note_region_prefers_a_note_shaped_blob_over_a_bigger_one():
    frame = np.full((720, 1280, 3), 255, np.uint8)
    # Bigger, irregular, saturated blob (a cushion) and a smaller 2:1 note.
    cv2.circle(frame, (250, 400), 170, (200, 60, 60), -1)
    cv2.rectangle(frame, (700, 300), (1000, 450), (60, 200, 60), -1)

    region = ocr.find_note_region(frame)

    h, w = region.shape[:2]
    assert 1.6 <= w / h <= 2.6 and w < 400


def test_numeral_pass_runs_only_when_a_note_was_found_without_a_number(monkeypatch):
    frame = np.zeros((400, 600, 3), np.uint8)
    monkeypatch.setattr(ocr, "_sparse_read", lambda gray, angles: ["BANK"])
    monkeypatch.setattr(ocr, "_read_numerals", lambda gray: ["5"])

    monkeypatch.setattr(ocr, "find_note_region", lambda f: f[:100, :200])
    assert "5" in ocr.run_ocr_sparse(frame).split()

    monkeypatch.setattr(ocr, "find_note_region", lambda f: None)
    assert "5" not in ocr.run_ocr_sparse(frame).split()


@pytest.mark.parametrize("hues, expected", [
    ([55] * 90 + [15] * 10, "green"),
    ([5] * 40 + [20] * 60, "red"),         # 40% red among warm pixels
    ([24] * 97 + [8] * 3, "orange"),
    ([5] * 15 + [22] * 85, None),          # between red and orange
    ([55] * 50 + [110] * 50, None),        # no colour dominates
    ([175] * 30 + [20] * 70, "red"),       # red wraps round past 170
    ([140] * 100, "purple"),
    ([84] * 100, "cyan"),                  # RM50
    ([108] * 100, "blue"),                 # RM1
    ([99] * 100, "cyan"),                  # RM50 back, was misread as RM1
    ([102] * 100, None),                   # where RM50 and RM1 backs meet
])
def test_classify_hues(hues, expected):
    assert ocr._classify_hues(np.array(hues)) == expected


def _scene(shape_fn):
    frame = np.full((720, 1280, 3), 255, np.uint8)
    shape_fn(frame)
    return frame


def test_note_colour_reads_a_note_shaped_region():
    green = _scene(lambda f: cv2.rectangle(f, (400, 250), (800, 450), (60, 180, 40), -1))
    assert ocr.note_colour(green) == "green"


def test_note_colour_ignores_blobs_not_shaped_like_a_note():
    disc = _scene(lambda f: cv2.circle(f, (640, 360), 200, (60, 180, 40), -1))
    assert ocr.note_colour(disc) is None
    assert ocr.note_colour(np.full((720, 1280, 3), 255, np.uint8)) is None


def _tint(frame, b, g, r):
    return np.clip(frame * np.array([b, g, r]), 0, 255).astype(np.uint8)


@pytest.mark.parametrize("cast", [(0.8, 1, 1.2), (1.2, 1, 0.8)])
def test_note_colour_survives_tinted_light(cast):
    """A cast makes the pale wall count as coloured, which used to hide the note."""
    wall = np.full((720, 1280, 3), 200, np.uint8)
    cv2.rectangle(wall, (400, 250), (800, 450), (60, 160, 60), -1)
    assert ocr.note_colour(_tint(wall, *cast)) == "green"


def test_note_colour_never_takes_the_whole_frame_for_a_note():
    tinted_wall = np.full((720, 1280, 3), (120, 170, 210), np.uint8)
    assert ocr._shape_colour(tinted_wall) is None


@pytest.mark.parametrize("seen, corrected, expected", [
    ("green", "green", "green"),
    ("green", None, "green"),      # green is far from the other note colours
    (None, "orange", "orange"),
    ("red", None, None),           # red/orange must survive the light correction
    ("orange", "red", None),
    ("cyan", "cyan", "cyan"),
    (None, "cyan", None),          # uncalibrated colours need both views
    ("blue", None, None),
    ("green", "cyan", None),
    (None, None, None),
])
def test_combine_colours(seen, corrected, expected):
    assert ocr._combine_colours(seen, corrected) == expected


def _pale_note(paper_bgr, flower_bgr=(40, 40, 210)):
    """A pale note on a grey wall: too little colour for the shape check."""
    frame = np.full((720, 1280, 3), 200, np.uint8)
    cv2.rectangle(frame, (320, 210), (960, 510), paper_bgr, -1)
    cv2.circle(frame, (590, 390), 48, flower_bgr, -1)
    return frame


@pytest.mark.parametrize("paper, expected", [
    ((215, 215, 180), "cyan"),      # RM50
    ((215, 185, 195), "purple"),    # RM100
    ((200, 200, 200), None),        # a red disc on a plain wall is no note
])
def test_printed_flower_gives_the_colour_of_a_pale_note(paper, expected):
    assert ocr.note_colour(_pale_note(paper)) == expected


def test_a_red_patch_at_the_frame_edge_is_not_the_flower():
    """A fingertip beside an RM50 back once made it an RM1."""
    frame = np.full((720, 1280, 3), (200, 170, 150), np.uint8)
    cv2.circle(frame, (35, 400), 35, (40, 40, 210), -1)
    assert ocr._flower_colour(frame) is None


def test_a_larger_red_object_does_not_hide_the_flower():
    frame = _pale_note((215, 215, 180))
    cv2.circle(frame, (1130, 360), 80, (40, 40, 210), -1)
    assert ocr.note_colour(frame) == "cyan"


def test_printed_flower_locates_a_pale_note():
    region = ocr.find_note_region(_pale_note((215, 215, 180)))
    assert region is not None and region.shape[1] < 1280


def test_a_misread_digit_does_not_stop_the_search(monkeypatch):
    angles_read = []
    def fake_read(gray, angles):
        angles_read.append(angles)
        return ["4"] if angles == (0, 180) else ["50"]
    monkeypatch.setattr(ocr, "_sparse_read", fake_read)
    assert "50" in ocr.run_ocr_sparse(np.full((720, 1280, 3), 200, np.uint8)).split()
    assert angles_read == [(0, 180), (90, 270)]
