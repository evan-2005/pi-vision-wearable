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
    # RM1, RM50 and RM100: colour alone is a hedged guess...
    (ISSUER, "blue",
     "That looks like a ringgit note. I cannot read the value, but its colour suggests 1 ringgit."),
    ("", "cyan", "I cannot read the note, but going by its colour it may be a 50 ringgit note."),
    ("", "purple", "I cannot read the note, but going by its colour it may be a 100 ringgit note."),
    # ...and a misread "100" is caught rather than spoken as ten times too little.
    (f"{ISSUER} 10", "purple",
     "I read 10, but the colour looks like a 100 ringgit note, so I am not sure which it is."),
    ("17", None, "I cannot tell if that is a banknote."),
    ("5", None, "I can see 5. It may be a 5 ringgit note, but I am not sure."),
])
def test_identify_combines_text_and_colour(text, colour, expected):
    assert currency.identify(text, colour=colour) == expected


def test_serial_words_do_not_read_as_digits():
    assert currency.identify(f"{ISSUER} SERIAL") == (
        "That looks like a ringgit note, but I cannot read the value.")


@pytest.mark.parametrize("value", [5, 10, 20, 50, 100])
def test_every_printed_numeral_is_spoken(value):
    assert currency.identify(f"{ISSUER} {value}") == f"This looks like a {value} ringgit note."


@pytest.mark.parametrize("words, value", [
    ("SATU RINGGIT", 1), ("SEPULUH RINGGIT", 10),
    ("LIMA PULUH RINGGIT", 50), ("SERATUS RINGGIT", 100),
])
def test_value_printed_in_malay_words(words, value):
    assert currency.identify(f"{ISSUER} {words}") == f"This looks like a {value} ringgit note."


def test_lone_lima_is_not_read_as_five():
    """On an RM50 whose "PULUH" was missed, "LIMA RINGGIT" would be ten times too little."""
    assert currency.identify("LIMA RINGGIT") == (
        "That looks like a ringgit note, but I cannot read the value.")


def test_number_and_words_that_disagree_are_not_trusted():
    assert currency.identify(f"{ISSUER} 10 SERATUS RINGGIT") == (
        "I read both 10 and 100, so I am not sure which note it is.")


@pytest.mark.parametrize("text, colour, expected", [
    (f"{ISSUER} 1", None, "I can see 1. It may be a 1 ringgit note, but I am not sure."),
    (f"{ISSUER} 1", "blue", "This looks like a 1 ringgit note."),
    (f"{ISSUER} 1 SATU RINGGIT", None, "This looks like a 1 ringgit note."),
    (f"{ISSUER} 1 20", None, "This looks like a 20 ringgit note."),
])
def test_a_lone_1_needs_support(text, colour, expected):
    """A thin printed stroke can read as "1"."""
    assert currency.identify(text, colour=colour) == expected
