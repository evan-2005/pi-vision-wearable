import pytest

from fypvision import currency

ISSUER = "BANK NEGARA MALAYSIA"


@pytest.mark.parametrize("text, colour, expected", [
    (f"{ISSUER} 20", None, "This looks like a 20 ringgit note."),
    (f"{ISSUER} 20", "orange", "This looks like a 20 ringgit note."),
    (f"{ISSUER} 20", "red",
     "I read 20, but the colour looks like a 10 ringgit note, so I am not sure which it is."),
    (ISSUER, None, "That looks like a ringgit note, but I cannot read the value."),
    (ISSUER, "green",
     "That looks like a ringgit note. I cannot read the value, but its colour suggests 5 ringgit."),
    ("", "red", "I cannot read the note, but going by its colour it may be a 10 ringgit note."),
    ("", None, "I cannot read the note."),
    ("esas", "orange",
     "I cannot read the note, but going by its colour it may be a 20 ringgit note."),
    ("esas", None, "I cannot tell if that is a banknote."),
    # Untested colours never become a value.
    (ISSUER, "blue", "That looks like a ringgit note, but I cannot read the value."),
    ("", "purple", "I cannot read the note."),
    ("17", None, "I cannot tell if that is a banknote."),
    ("5", None, "I can see 5. It may be a 5 ringgit note, but I am not sure."),
])
def test_identify_combines_text_and_colour(text, colour, expected):
    assert currency.identify(text, colour=colour) == expected


def test_serial_words_do_not_read_as_digits():
    assert currency.identify(f"{ISSUER} SERIAL") == (
        "That looks like a ringgit note, but I cannot read the value.")
