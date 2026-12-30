from types import SimpleNamespace

import pytest

from gestures import FINGERS, key_for, next_track, recognize_gesture


def hand(*raised):
    """A hand with the named fingers up and the others folded."""
    points = [SimpleNamespace(y=0.5) for _ in range(21)]
    for name, (tip, _) in FINGERS.items():
        points[tip].y = 0.2 if name in raised else 0.8
    return points


@pytest.mark.parametrize(
    ("raised", "gesture"),
    [
        (["index"], "INDEX_UP"),
        (["index", "middle"], "PEACE"),
        (["index", "middle", "ring", "pinky"], "OPEN_PALM"),
        ([], "FIST"),
        (["pinky"], None),
        (["index", "middle", "ring"], None),
    ],
)
def test_recognizes_each_gesture(raised, gesture):
    assert recognize_gesture(hand(*raised)) == gesture


@pytest.mark.parametrize(
    ("gesture", "mode", "key"),
    [
        ("INDEX_UP", "System Media", "playpause"),
        ("PEACE", "System Media", "prevtrack"),
        ("OPEN_PALM", "Presentation Slides", "right"),
        ("PEACE", "Presentation Slides", "left"),
        ("FIST", "System Media", None),
    ],
)
def test_each_mode_presses_the_right_key(gesture, mode, key):
    assert key_for(gesture, mode) == key


def test_changing_songs_wraps_around():
    assert next_track("OPEN_PALM", 2, 3) == 0
    assert next_track("PEACE", 0, 3) == 2


def test_other_gestures_do_not_change_the_song():
    assert next_track("INDEX_UP", 1, 3) is None
    assert next_track("OPEN_PALM", 0, 0) is None
