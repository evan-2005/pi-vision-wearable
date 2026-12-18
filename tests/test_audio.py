"""Where speech is sent, decided afresh for every utterance."""

import subprocess

import pytest

from fypvision import audio

MAC = "98:80:BB:80:4E:CA"


def _connected(monkeypatch, mac):
    monkeypatch.setattr(audio, "detect_headset_mac", lambda: mac)


def test_connected_headset_is_used(monkeypatch):
    _connected(monkeypatch, MAC)

    assert audio.output_device() == f"plug:'bluealsa:DEV={MAC},PROFILE=a2dp'"


def test_nowhere_to_play_when_no_headset_is_connected(monkeypatch):
    _connected(monkeypatch, None)

    assert audio.output_device() is None


def test_headset_that_connects_later_is_picked_up(monkeypatch):
    _connected(monkeypatch, None)
    before = audio.output_device()
    _connected(monkeypatch, MAC)

    assert before is None
    assert MAC in audio.output_device()


def test_configured_mac_is_only_a_fallback(monkeypatch):
    _connected(monkeypatch, None)
    assert "AA:AA" in audio.output_device(fallback_mac="AA:AA")

    _connected(monkeypatch, MAC)
    assert MAC in audio.output_device(fallback_mac="AA:AA")


@pytest.mark.parametrize("override", ["default", "none", "", "DEFAULT"])
def test_override_to_onboard_output_ignores_bluetooth(monkeypatch, override):
    _connected(monkeypatch, MAC)

    assert audio.output_device(override) == audio.ONBOARD_DEVICE


def test_other_override_is_used_verbatim(monkeypatch):
    _connected(monkeypatch, MAC)

    assert audio.output_device("null") == "null"


def test_detect_reads_the_first_connected_device(monkeypatch):
    listing = f"Device {MAC} SOUNDPEATS RunFree Lite2\n"
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=listing))

    assert audio.detect_headset_mac() == MAC


def test_detect_survives_a_missing_bluetoothctl(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("bluetoothctl")
    monkeypatch.setattr(subprocess, "run", missing)

    assert audio.detect_headset_mac() is None


def _fake_bluetoothctl(monkeypatch, paired, connect_reply):
    """bluetoothctl that lists `paired` and answers connect with `connect_reply`."""
    calls = []

    def run(cmd, *args, **kwargs):
        calls.append(cmd[1:])
        if cmd[1:] == ["devices", "Paired"]:
            out = "".join(f"Device {mac} Headset\n" for mac in paired)
        else:
            out = connect_reply
        return subprocess.CompletedProcess(cmd, 0, stdout=out)
    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_reconnect_calls_the_paired_headset(monkeypatch):
    calls = _fake_bluetoothctl(monkeypatch, [MAC], "Connection successful\n")

    assert audio.reconnect_paired() == MAC
    assert ["connect", MAC] in calls


def test_reconnect_reports_none_when_the_headset_is_off(monkeypatch):
    _fake_bluetoothctl(monkeypatch, [MAC],
                       "Failed to connect: org.bluez.Error.Failed\n")

    assert audio.reconnect_paired() is None


def test_reconnect_tries_the_next_paired_headset(monkeypatch):
    other = "AA:BB:CC:DD:EE:FF"
    replies = iter(["Failed to connect\n", "Connection successful\n"])

    def run(cmd, *args, **kwargs):
        if cmd[1:] == ["devices", "Paired"]:
            out = f"Device {other} Old\nDevice {MAC} New\n"
        else:
            out = next(replies)
        return subprocess.CompletedProcess(cmd, 0, stdout=out)
    monkeypatch.setattr(subprocess, "run", run)

    assert audio.reconnect_paired() == MAC


def test_reconnect_with_nothing_paired_calls_nobody(monkeypatch):
    calls = _fake_bluetoothctl(monkeypatch, [], "Connection successful\n")

    assert audio.reconnect_paired() is None
    assert calls == [["devices", "Paired"]]


def test_reconnect_survives_a_missing_bluetoothctl(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("bluetoothctl")
    monkeypatch.setattr(subprocess, "run", missing)

    assert audio.reconnect_paired() is None
