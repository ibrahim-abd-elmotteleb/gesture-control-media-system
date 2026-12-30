"""Control music and slides with hand gestures, after a face check.

Start it with:  python gesture_media_app.py
"""

import threading
import time
import urllib.request
from pathlib import Path

import cv2
import gradio as gr
import mediapipe as mp
import numpy as np
from deepface import DeepFace
from deepface.modules.verification import find_cosine_distance
from mediapipe.tasks.python import BaseOptions, vision

import media_keys
from gestures import key_for, next_track, recognize_gesture

FOLDER = Path(__file__).parent
SONGS = sorted((FOLDER / "songs").glob("*.mp3"))
HAND_MODEL = FOLDER / "models" / "hand_landmarker.task"
HAND_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)

FRAME_INTERVAL = 0.08  # seconds between processed frames, about 12 per second
COMMAND_COOLDOWN = 2.5  # seconds between two commands
KEY_DELAY = 2.0  # time to switch to the window that should receive the key
EXPRESSION_INTERVAL = 3.0
FACE_MODEL, FACE_DETECTOR = "SFace", "yunet"
# Largest distance that counts as the same person. DeepFace suggests 0.593, but that accepted 15% of
# strangers in a test with photos of 40 people. This accepted 0.4%.
FACE_THRESHOLD = 0.40
MIN_FACE_CONFIDENCE = 0.8

LOCKED = "Locked. Show a registered face to unlock."
GREEN, RED, YELLOW = (0, 200, 0), (220, 0, 0), (255, 200, 0)
PALM = [(0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)]
FINGER_BONES = [
    (joint, joint + 1) for first in (1, 5, 9, 13, 17) for joint in range(first, first + 3)
]

# The app controls the computer it runs on, so it has one user and one shared state.
faces = {}  # name -> face encoding, kept in memory only
state = {
    "user": None,
    "expression": "unknown",
    "command": "none",
    "track": 0,
    "last_frame": 0.0,
    "last_command": 0.0,
    "last_expression": 0.0,
}


def load_hand_model() -> vision.HandLandmarker:
    if not HAND_MODEL.exists():
        print("Downloading the hand model (8 MB)...")
        HAND_MODEL.parent.mkdir(exist_ok=True)
        partial = HAND_MODEL.with_suffix(".part")
        urllib.request.urlretrieve(HAND_MODEL_URL, partial)
        partial.replace(HAND_MODEL)
    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=HAND_MODEL.read_bytes()),
        num_hands=1,
        min_hand_detection_confidence=0.7,
        min_tracking_confidence=0.7,
    )
    return vision.HandLandmarker.create_from_options(options)


hand_model = load_hand_model()


def find_faces(picture) -> list[tuple[list[float], dict]]:
    """Return the encoding and position of each face. DeepFace expects blue-green-red pictures."""
    results = DeepFace.represent(
        cv2.cvtColor(picture, cv2.COLOR_RGB2BGR),
        model_name=FACE_MODEL,
        detector_backend=FACE_DETECTOR,
        enforce_detection=False,  # an empty picture gives no faces instead of an error
    )
    return [
        (face["embedding"], face["facial_area"])
        for face in results
        if face["face_confidence"] >= MIN_FACE_CONFIDENCE
    ]


def match_face(encoding) -> str | None:
    """Name the registered person closest to this face, if close enough."""
    distances = {name: find_cosine_distance(known, encoding) for name, known in faces.items()}
    closest = min(distances, key=distances.get, default=None)
    return closest if closest and distances[closest] <= FACE_THRESHOLD else None


def register_face(photo, name):
    name = (name or "").strip()
    if photo is None or not name:
        return "Add both a photo and a name."
    found = find_faces(photo)
    if len(found) != 1:
        return f"The photo must show exactly one face. This one shows {len(found)}."
    faces[name] = found[0][0]
    return f"Registered: {', '.join(faces)}"


def lock():
    state.update(user=None, command="none", expression="unknown")
    return LOCKED


def status() -> str:
    if state["user"] is None:
        return LOCKED
    return (
        f"Unlocked by {state['user']}. "
        f"Expression: {state['expression']}. Last command: {state['command']}."
    )


def unlock(frame) -> None:
    """Look for a registered face, and mark every face in the picture."""
    for encoding, area in find_faces(frame):
        name = match_face(encoding)
        if name:
            state["user"] = name
        left, top = area["x"], area["y"]
        color = GREEN if name else RED
        cv2.rectangle(frame, (left, top), (left + area["w"], top + area["h"]), color, 2)
        write(frame, name or "Unknown", (left, top - 10), color)


def dominant_expression(picture) -> str:
    result = DeepFace.analyze(
        cv2.cvtColor(picture, cv2.COLOR_RGB2BGR),
        actions=["emotion"],
        detector_backend=FACE_DETECTOR,
        enforce_detection=False,
        silent=True,
    )
    return result[0]["dominant_emotion"]


def read_expression(frame) -> None:
    try:
        state["expression"] = dominant_expression(frame)
    except Exception as error:
        state["expression"] = "unknown"
        print(f"Expression recognition failed: {error}")


def load_face_models() -> None:
    """Load the models before the camera starts. The first run downloads them."""
    print("Loading the face models...")
    empty = np.zeros((224, 224, 3), np.uint8)
    find_faces(empty)
    dominant_expression(empty)


def press_later(key: str) -> None:
    time.sleep(KEY_DELAY)
    try:
        media_keys.press(key)
    except Exception as error:
        print(f"Could not press {key}: {error}")


def find_gesture(frame) -> str | None:
    result = hand_model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame.copy()))
    if not result.hand_landmarks:
        return None
    hand = result.hand_landmarks[0]
    height, width = frame.shape[:2]
    points = [(int(point.x * width), int(point.y * height)) for point in hand]
    for start, end in PALM + FINGER_BONES:
        cv2.line(frame, points[start], points[end], GREEN, 2)
    return recognize_gesture(hand)


def write(frame, text, position, color) -> None:
    cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)


def process_frame(frame, mode):
    """Handle one camera picture. Returns the marked picture, the status and a player command."""
    now = time.time()
    if frame is None or now - state["last_frame"] < FRAME_INTERVAL:
        return gr.skip(), gr.skip(), gr.skip()
    state["last_frame"] = now
    frame = cv2.flip(frame, 1).copy()  # mirror the picture, as people expect

    if state["user"] is None:
        unlock(frame)
        return frame, status(), ""

    if now - state["last_expression"] > EXPRESSION_INTERVAL:
        state["last_expression"] = now
        threading.Thread(target=read_expression, args=(frame.copy(),), daemon=True).start()

    gesture = find_gesture(frame)
    player_command = ""
    if gesture:
        write(frame, gesture, (30, 60), YELLOW)
        ready = now - state["last_command"] > COMMAND_COOLDOWN
        if ready and key_for(gesture, mode):
            state.update(last_command=now, command=gesture)
            if mode == "In-App Player":
                player_command = gesture
            else:
                key = key_for(gesture, mode)
                threading.Thread(target=press_later, args=(key,), daemon=True).start()
    return frame, status(), player_command


def change_track(gesture):
    track = next_track(gesture, state["track"], len(SONGS))
    return gr.skip() if track is None else SONGS[track].stem


def choose_song(title):
    state["track"] = [song.stem for song in SONGS].index(title)
    return gr.Audio(value=str(SONGS[state["track"]]), label=title, autoplay=True)


# Play and pause happen in the browser, where the music plays.
TOGGLE_PLAY = """
(gesture) => {
    if (gesture === "INDEX_UP") {
        document.querySelector("#player .play-pause-button")?.click();
    }
}
"""

HELP = """
| Gesture | In-App Player | System Media | Presentation Slides |
| --- | --- | --- | --- |
| Index finger up | Play or pause | Play or pause | Space |
| Peace sign | Previous song | Previous track | Previous slide |
| Open palm | Next song | Next track | Next slide |
"""

with gr.Blocks(title="Gesture media control") as demo:
    gr.Markdown(
        "# Gesture media control\nRegister your face, turn on the camera, then use a gesture."
    )
    with gr.Row():
        with gr.Column(scale=2):
            photo = gr.Image(label="Your photo", height=220)
            name = gr.Textbox(label="Your name")
            register = gr.Button("Register face", variant="primary")
            registered = gr.Textbox(label="Registered faces", interactive=False)
            mode = gr.Dropdown(
                ["In-App Player", "System Media", "Presentation Slides"],
                value="In-App Player",
                label="Control",
                info=f"The last two press a key after {KEY_DELAY:.0f} seconds, "
                "so you can switch to the other app.",
            )
            lock_button = gr.Button("Lock")
        with gr.Column(scale=3):
            camera = gr.Image(sources=["webcam"], streaming=True, label="Camera")
            marked = gr.Image(label="What the app sees", interactive=False)
            status_box = gr.Textbox(LOCKED, label="Status", interactive=False)
    if SONGS:
        song = gr.Dropdown([path.stem for path in SONGS], value=SONGS[0].stem, label="Song")
        player = gr.Audio(str(SONGS[0]), label=SONGS[0].stem, elem_id="player", interactive=False)
        gr.Markdown("Press play once yourself, so the browser allows sound.")
    else:
        gr.Markdown("To use the in-app player, put MP3 files in the `songs` folder and restart.")
    gr.Markdown(HELP)
    command = gr.Textbox(visible="hidden")  # carries a gesture to the music player

    register.click(register_face, [photo, name], registered)
    lock_button.click(lock, None, status_box)
    camera.stream(
        process_frame,
        [camera, mode],
        [marked, status_box, command],
        stream_every=0.1,
        concurrency_limit=1,
        show_progress="hidden",
    )
    if SONGS:
        command.change(change_track, command, song)
        command.change(None, command, None, js=TOGGLE_PLAY)
        song.change(choose_song, song, player)


if __name__ == "__main__":
    load_face_models()
    with hand_model:
        demo.launch()
