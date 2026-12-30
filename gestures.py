"""Turns hand landmarks into a gesture. Pure logic, so it can be tested without a camera."""

# Positions in MediaPipe's list of 21 hand landmarks: (fingertip, middle joint)
FINGERS = {
    "index": (8, 6),
    "middle": (12, 10),
    "ring": (16, 14),
    "pinky": (20, 18),
}

GESTURES = {
    frozenset({"index"}): "INDEX_UP",
    frozenset({"index", "middle"}): "PEACE",
    frozenset(FINGERS): "OPEN_PALM",
    frozenset(): "FIST",
}

MEDIA_KEYS = {"INDEX_UP": "playpause", "PEACE": "prevtrack", "OPEN_PALM": "nexttrack"}
SLIDE_KEYS = {"INDEX_UP": "space", "PEACE": "left", "OPEN_PALM": "right"}


def recognize_gesture(landmarks) -> str | None:
    """Name the gesture made by an upright hand, or return None if it is not a known one.

    A finger counts as raised when its tip is above its middle joint. Image y grows downwards.
    """
    raised = frozenset(
        name for name, (tip, joint) in FINGERS.items() if landmarks[tip].y < landmarks[joint].y
    )
    return GESTURES.get(raised)


def key_for(gesture: str, mode: str) -> str | None:
    """The key to press for a gesture in one of the two modes that control other apps."""
    keys = MEDIA_KEYS if mode == "System Media" else SLIDE_KEYS
    return keys.get(gesture)


def next_track(gesture: str, current: int, total: int) -> int | None:
    """The song to play after a gesture, or None if the gesture does not change the song."""
    step = {"OPEN_PALM": 1, "PEACE": -1}.get(gesture)
    if step is None or total == 0:
        return None
    return (current + step) % total
