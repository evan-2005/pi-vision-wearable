"""Power-off confirmation: only a clear spoken "yes" counts."""

import pytest

from fypvision import voice


@pytest.fixture
def heard(monkeypatch, tmp_path):
    """Pretend the mic opened and Vosk heard (text, weakest confidence)."""
    monkeypatch.setattr(voice, "_load_model", lambda: object())
    monkeypatch.setattr(voice, "record", lambda mac, seconds: tmp_path / "x.wav")
    monkeypatch.setattr(voice, "_speech_pcm", lambda path: b"\x01\x00")

    def set_result(text, weakest=1.0):
        monkeypatch.setattr(voice, "_decode", lambda data, phrases: (text, weakest))
    return set_result


@pytest.mark.parametrize("text, weakest, expected", [
    ("yes", 1.0, True),
    ("yes", 0.5, False),       # a forced, unsure match
    ("no", 1.0, False),
    ("yes no", 1.0, False),
    ("", 1.0, False),
])
def test_only_a_confident_yes_confirms(heard, text, weakest, expected):
    heard(text, weakest)
    assert voice.confirm("AA:BB") is expected


def test_silence_is_not_a_yes(heard, monkeypatch):
    monkeypatch.setattr(voice, "_speech_pcm", lambda path: b"")
    assert voice.confirm("AA:BB") is False


def test_unopenable_mic_is_reported_as_no_answer(heard, monkeypatch):
    monkeypatch.setattr(voice, "record", lambda mac, seconds: None)
    assert voice.confirm("AA:BB") is None
