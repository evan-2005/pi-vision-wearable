"""Identify a banknote's denomination by reading it.

YOLO's COCO classes contain no banknotes, and training a detector needs a
labelled dataset. Notes are, however, covered in large high-contrast
numerals and issuer text - exactly what the OCR pipeline already handles.
So this reads the note rather than recognising it as an image.

That choice has real limits, and callers should present results as "looks
like" rather than a certainty:
  - a worn, folded or badly lit note may not read at all
  - it verifies denomination, NOT authenticity; it cannot spot a forgery
  - a photo or drawing of a note reads exactly like a real one

Defaults to Malaysian ringgit. Set FYP_CURRENCY to another configured code.
"""

import os
import re

# Denominations, plus the words that identify the issuer. Requiring an
# issuer word stops random numbers in the scene reading as money.
CURRENCIES = {
    "MYR": {
        "name": "ringgit",
        "denominations": [1, 5, 10, 20, 50, 100],
        "keywords": ["ringgit", "malaysia", "bank negara", "negara"],
        "symbols": ["rm"],
        # Print colour (ocr.note_colour) -> value. Green, red and orange were
        # measured on the device.
        # shortcut: blue, cyan and purple were measured on published photos;
        # check them on the device once the notes are to hand.
        "colours": {"green": 5, "red": 10, "orange": 20,
                    "blue": 1, "cyan": 50, "purple": 100},
        # Value in words. "LIMA" alone is left out: it is also half of an
        # RM50's "LIMA PULUH". "DUA PULUH" is too short for the OCR filter.
        "value_words": {"satu": 1, "sepuluh": 10, "lima puluh": 50,
                        "seratus": 100},
    },
    "SGD": {
        "name": "dollars",
        "denominations": [2, 5, 10, 50, 100],
        "keywords": ["singapore", "monetary authority"],
        "symbols": ["sgd", "$"],
    },
    "USD": {
        "name": "dollars",
        "denominations": [1, 2, 5, 10, 20, 50, 100],
        "keywords": ["united states", "federal reserve", "america"],
        "symbols": ["usd", "$"],
    },
    "EUR": {
        "name": "euro",
        "denominations": [5, 10, 20, 50, 100, 200],
        "keywords": ["euro", " euro ", "bce", "ecb"],
        "symbols": ["eur"],
    },
}

ACTIVE = os.environ.get("FYP_CURRENCY", "MYR").upper()

# OCR routinely confuses these inside numerals; normalise before matching.
_DIGIT_FIXES = {"o": "0", "O": "0", "l": "1", "I": "1", "S": "5", "B": "8"}


def _denomination_candidates(text: str, config) -> set:
    """Numbers in `text` that could plausibly be a printed denomination.

    Digit corrections are applied per token and only kept when the token
    turns out to be entirely numeric. Applying them blindly to the whole
    string rewrites ordinary words - "SERIAL" becomes "5ERIAL" and the note
    reads as a 5.
    """
    values = set()
    alpha_symbols = tuple(s for s in config["symbols"] if s.isalpha())

    for raw in re.split(r"[^0-9A-Za-z$]+", text):
        token = raw.strip("$")
        if not token:
            continue
        # "RM10" / "rm1O": drop the currency prefix before reading the value.
        low = token.lower()
        for sym in alpha_symbols:
            if low.startswith(sym) and len(token) > len(sym):
                token = token[len(sym):]
                break
        if not any(ch.isdigit() for ch in token):
            continue
        fixed = "".join(_DIGIT_FIXES.get(ch, ch) for ch in token)
        # Cap at 3 digits so serial numbers and years cannot masquerade as
        # a denomination, and "1000" never reads as "100".
        if fixed.isdigit() and len(fixed) <= 3:
            values.add(int(fixed))
    return values


def _word_values(lowered: str, config) -> set:
    """Values spelled out on the note, e.g. "SERATUS RINGGIT" -> {100}."""
    tokens = set(re.findall(r"[a-z]+", lowered))
    return {value for words, value in config.get("value_words", {}).items()
            if set(words.split()) <= tokens}


def identify(ocr_text: str, currency: str = None, colour: str = None) -> str:
    """Describe the note in `ocr_text`, or say it could not be read.

    `colour` (from ocr.note_colour) is a weaker second clue: it fills in a
    hedged guess when no value was read, and flags a read value whose colour
    disagrees. A colour alone is never stated as a fact.
    """
    config = CURRENCIES.get((currency or ACTIVE).upper())
    if config is None:
        return "Currency recognition is not configured."
    by_colour = config.get("colours", {}).get(colour)
    name = config["name"]
    if not ocr_text:
        if by_colour:
            return (f"I cannot read the note, but going by its colour it may "
                    f"be a {by_colour} {name} note.")
        return "I cannot read the note."

    lowered = ocr_text.lower()
    has_issuer = any(k in lowered for k in config["keywords"])
    has_symbol = any(sym in lowered for sym in config["symbols"])

    found = _denomination_candidates(ocr_text, config)
    candidates = sorted(found & set(config["denominations"]), reverse=True)
    in_words = _word_values(lowered, config)
    if len(in_words) == 1:
        word_value = next(iter(in_words))
        # A stray "1" is often a printed stroke, so it does not count against.
        others = [c for c in candidates if c not in (1, word_value)]
        if others:
            return (f"I read both {others[0]} and {word_value}, "
                    f"so I am not sure which note it is.")
        candidates = [word_value]

    if not candidates:
        if has_issuer or has_symbol:
            if by_colour:
                return (f"That looks like a {name} note. I cannot read the "
                        f"value, but its colour suggests {by_colour} {name}.")
            return (f"That looks like a {name} note, "
                    f"but I cannot read the value.")
        if by_colour:
            return (f"I cannot read the note, but going by its colour it may "
                    f"be a {by_colour} {name} note.")
        return "I cannot tell if that is a banknote."

    value = candidates[0]
    phrase = f"{value} {name}"
    if by_colour and by_colour != value:
        return (f"I read {value}, but the colour looks like a {by_colour} "
                f"{name} note, so I am not sure which it is.")
    lone_stroke = (value == 1 and "value_words" in config
                   and 1 not in in_words and by_colour != 1)
    if (has_issuer or has_symbol) and not lone_stroke:
        return f"This looks like a {phrase} note."
    # A bare number with no issuer text is weak evidence - hedge harder.
    return f"I can see {value}. It may be a {phrase} note, but I am not sure."
