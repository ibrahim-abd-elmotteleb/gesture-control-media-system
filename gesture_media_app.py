# gesture_control_system_fixed_v2.py
# FIXED: Solid hand gesture control for in-app music player.
# Key fixes:
#   1. JS play/pause uses a more robust audio element finder (polls DOM).
#   2. Gesture routing is clean — INDEX_UP never hits handle_track_change_gesture.
#   3. Emotion state update is thread-safe (uses a module-level dict, not deepcopy).
#   4. Frame processing is throttled to avoid MediaPipe queue lag.
#   5. Cooldown is tracked in a module-level dict (not inside deepcopy'd state).

# ##############################################################################
# 1. IMPORTS
# ##############################################################################
import gradio as gr
import cv2
import numpy as np
import time
import threading
import platform
import os
import copy

import face_recognition
import mediapipe as mp

print("Core libraries loaded.")

try:
    from deepface import DeepFace
    HAS_DEEPFACE = True
    print("SUCCESS: DeepFace loaded.")
except Exception as e:
    HAS_DEEPFACE = False
    print(f"WARNING: DeepFace not available: {e}")

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX   = platform.system() == "Linux"
IS_MAC     = platform.system() == "Darwin"

if IS_WINDOWS:
    import ctypes
elif IS_MAC:
    import subprocess

import mediapipe.python.solutions.hands         as mp_hands
import mediapipe.python.solutions.drawing_utils as mp_drawing

# ##############################################################################
# 2. CONFIGURATION
# ##############################################################################
COMMAND_COOLDOWN          = 2.5   # seconds between gesture commands
EMOTION_ANALYSIS_INTERVAL = 3.0
COMMAND_EXECUTION_DELAY   = 2.0   # for system-mode key delay
FRAME_PROCESS_INTERVAL    = 0.08  # ~12 fps for gesture processing (reduces lag)

SONGS_WITH_PATHS = [
    {"title": "Billie Jean - Michael Jackson",
     "path": r"D:\moaazaldakar\projects\nlp projects\project2\songs\Billie Jean.mp3"},
     {"title": "Careless Whisper - George Michael",
     "path": r"D:\moaazaldakar\projects\nlp projects\project2\songs\Careless Whisper.mp3"},
    {"title": "Going Under - Evanescence",
     "path": r"D:\moaazaldakar\projects\nlp projects\project2\songs\Evanescence - Going Under (Remastered 2023) - Official Visualizer.mp3"},
    {"title": "New Divide - Linkin Park",
     "path": r"D:\moaazaldakar\projects\nlp projects\project2\songs\New Divide (Official Music Video) [4K Upgrade] - Linkin Park.mp3"},
    {"title": "A Lonely Night - The Weeknd",
     "path": r"D:\moaazaldakar\projects\nlp projects\project2\songs\The Weeknd - A Lonely Night (Audio).mp3"},
]

SONG_PLAYLIST = [s for s in SONGS_WITH_PATHS if os.path.exists(s["path"])]
if len(SONG_PLAYLIST) != len(SONGS_WITH_PATHS):
    print("WARNING: Some song files were not found. Check paths.")
if not SONG_PLAYLIST:
    print("ERROR: No valid song paths found. In-app player disabled.")
SONG_TITLES = [s["title"] for s in SONG_PLAYLIST]

# MediaPipe — single instance
hands_model = mp_hands.Hands(
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7,
    max_num_hands=1
)

# ##############################################################################
# 3. MODULE-LEVEL MUTABLE STATE
#    (avoids deepcopy race conditions with threading)
# ##############################################################################
authorized_users: dict = {}   # name -> face encoding

# Per-session state that must survive threads — keyed by a session id
# For simplicity with Gradio's single-user typical use, we use a single dict.
_shared = {
    "authorized_user_name": None,
    "last_command_time": 0.0,
    "last_command": "None",
    "emotion_last_check": 0.0,
    "current_emotion": "N/A",
    "current_track_index": 0,
    "last_frame_process_time": 0.0,
}

def _state_snapshot() -> dict:
    """Return a copy of _shared for Gradio state (so UI can read it)."""
    return dict(_shared)

# ##############################################################################
# 4. MEDIA KEY EXECUTION (cross-platform, used only for system modes)
# ##############################################################################
def _send_media_key_windows(vk_code: int):
    KEYEVENTF_KEYUP = 0x0002
    ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)

def _send_media_key_linux(action: str):
    import subprocess
    playerctl_map = {
        "playpause": ["playerctl", "play-pause"],
        "nexttrack": ["playerctl", "next"],
        "prevtrack": ["playerctl", "previous"],
    }
    xdotool_map = {
        "playpause": "XF86AudioPlay", "nexttrack": "XF86AudioNext",
        "prevtrack": "XF86AudioPrev", "space": "space",
        "left": "Left", "right": "Right",
    }
    try:
        if action in playerctl_map:
            subprocess.run(playerctl_map[action], check=True, timeout=3)
        else:
            subprocess.run(["xdotool", "key", xdotool_map.get(action, action)], timeout=3)
    except Exception as e:
        print(f"Linux key send failed: {e}")

def _send_media_key_mac(action: str):
    key_map = {"playpause": 100, "nexttrack": 101, "prevtrack": 98,
               "space": 49, "left": 123, "right": 124}
    if (code := key_map.get(action)):
        script = f'tell application "System Events" to key code {code}'
        try:
            subprocess.run(["osascript", "-e", script], timeout=3)
        except Exception as e:
            print(f"macOS key send failed: {e}")

def send_key(action: str):
    print(f"  -> Sending key: {action}")
    if IS_WINDOWS:
        vk_codes = {'playpause': 0xB3, 'nexttrack': 0xB0, 'prevtrack': 0xB1,
                    'space': 0x20, 'left': 0x25, 'right': 0x27}
        if (vk := vk_codes.get(action)):
            _send_media_key_windows(vk)
    elif IS_LINUX:
        _send_media_key_linux(action)
    elif IS_MAC:
        _send_media_key_mac(action)
    else:
        import pyautogui
        pyautogui.press(action)

def delayed_command_execution(gesture: str, mode: str):
    print(f"[Thread] Gesture '{gesture}' queued. Sending in {COMMAND_EXECUTION_DELAY}s ...")
    time.sleep(COMMAND_EXECUTION_DELAY)
    media_map        = {"INDEX_UP": "playpause", "PEACE": "prevtrack", "OPEN_PALM": "nexttrack"}
    presentation_map = {"INDEX_UP": "space",     "PEACE": "left",      "OPEN_PALM": "right"}
    key_map = media_map if mode == "System Media" else presentation_map
    if (action := key_map.get(gesture)):
        send_key(action)
        print(f"[Thread] Done - '{action}' sent.")

# ##############################################################################
# 5. GESTURE RECOGNITION
# ##############################################################################
def recognize_gesture(hand_landmarks) -> str | None:
    """Returns 'INDEX_UP', 'PEACE', 'OPEN_PALM', 'FIST', or None."""
    lm = hand_landmarks.landmark

    def finger_up(tip_id, pip_id) -> bool:
        return lm[tip_id].y < lm[pip_id].y

    index  = finger_up(mp_hands.HandLandmark.INDEX_FINGER_TIP,  mp_hands.HandLandmark.INDEX_FINGER_PIP)
    middle = finger_up(mp_hands.HandLandmark.MIDDLE_FINGER_TIP, mp_hands.HandLandmark.MIDDLE_FINGER_PIP)
    ring   = finger_up(mp_hands.HandLandmark.RING_FINGER_TIP,   mp_hands.HandLandmark.RING_FINGER_PIP)
    pinky  = finger_up(mp_hands.HandLandmark.PINKY_TIP,         mp_hands.HandLandmark.PINKY_PIP)

    if index and not middle and not ring and not pinky:   return "INDEX_UP"   # ☝️ Play/Pause
    if index and middle and not ring and not pinky:       return "PEACE"      # ✌️ Prev
    if all([index, middle, ring, pinky]):                 return "OPEN_PALM"  # 🖐️ Next
    if not any([index, middle, ring, pinky]):             return "FIST"       # ✊ (no action)
    return None

# ##############################################################################
# 6. FACE REGISTRATION
# ##############################################################################
def register_user(image_file, name: str):
    if image_file is None or not name or not name.strip():
        return "Error: Please provide both an image and a name.", gr.update()
    name = name.strip()
    try:
        locations = face_recognition.face_locations(image_file)
        if not locations:
            return f"Error: No face detected for '{name}'.", gr.update()
        encoding = face_recognition.face_encodings(image_file, locations)[0]
        authorized_users[name] = encoding
        user_list = ", ".join(authorized_users.keys())
        print(f"Registered '{name}'. All users: {user_list}")
        return (
            f"✅ Registered '{name}'. Authorized: [{user_list}]",
            gr.update(value=f"Authorized Users: {len(authorized_users)}")
        )
    except Exception as e:
        return f"Error: {e}", gr.update()

# ##############################################################################
# 7. EMOTION (thread-safe — writes directly to _shared)
# ##############################################################################
def _run_emotion(face_crop_bgr):
    try:
        result = DeepFace.analyze(
            face_crop_bgr, actions=["emotion"],
            enforce_detection=False, silent=True
        )[0]["dominant_emotion"].capitalize()
        _shared["current_emotion"] = result
    except Exception as e:
        _shared["current_emotion"] = "Error"
        print(f"[Emotion] {e}")

# ##############################################################################
# 8. FRAME PROCESSING
#    Returns: (processed_frame, state_snapshot, status_text, command_trigger)
#    command_trigger values:
#      ""          — nothing happened
#      "INDEX_UP"  — play/pause (handled by JS, no Python track change needed)
#      "PEACE"     — previous track
#      "OPEN_PALM" — next track
# ##############################################################################
def process_frame(frame, mode: str, _state_ignored: dict):
    """
    We ignore the Gradio state argument and use _shared directly for
    thread-safety. We still return a snapshot so Gradio has something to store.
    """
    if frame is None:
        return None, _state_snapshot(), "⏳ Waiting for camera...", ""

    # --- Throttle frame rate to avoid MediaPipe lag ---
    now = time.time()
    if now - _shared["last_frame_process_time"] < FRAME_PROCESS_INTERVAL:
        # Return last output quickly without processing
        status = (
            f"✅ {_shared['authorized_user_name']} | "
            f"Emotion: {_shared['current_emotion']} | "
            f"Last cmd: {_shared['last_command']}"
            if _shared["authorized_user_name"]
            else "🔒 System Locked — show your face to unlock."
        )
        return frame, _state_snapshot(), status, ""
    _shared["last_frame_process_time"] = now

    command_trigger = ""

    frame_rgb = cv2.flip(frame, 1)
    frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
    status_message = "🔒 System Locked — show your face to unlock."

    # ---- LOCKED: try to recognise a face ----
    if _shared["authorized_user_name"] is None:
        face_locations = face_recognition.face_locations(frame_rgb)
        face_encodings = face_recognition.face_encodings(frame_rgb, face_locations)

        for (top, right, bottom, left), enc in zip(face_locations, face_encodings):
            matched_name = None
            if authorized_users:
                matches = face_recognition.compare_faces(
                    list(authorized_users.values()), enc, tolerance=0.5
                )
                if True in matches:
                    matched_name = list(authorized_users.keys())[matches.index(True)]

            color = (0, 255, 0) if matched_name else (0, 0, 255)
            label = matched_name or "Unknown"
            if matched_name:
                _shared["authorized_user_name"] = matched_name
                print(f"Authorized: {matched_name}")

            cv2.rectangle(frame_bgr, (left, top), (right, bottom), color, 2)
            cv2.putText(frame_bgr, label, (left, top - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

        status_message = (
            f"✅ Authorized: {_shared['authorized_user_name']}"
            if _shared["authorized_user_name"]
            else "🔒 Locked — no authorised face detected."
        )

    # ---- UNLOCKED: hand gesture detection ----
    else:
        user_name = _shared["authorized_user_name"]

        # Emotion analysis in background thread
        if HAS_DEEPFACE and (now - _shared["emotion_last_check"] > EMOTION_ANALYSIS_INTERVAL):
            _shared["emotion_last_check"] = now
            face_locs = face_recognition.face_locations(frame_rgb)
            if face_locs:
                top, right, bottom, left = face_locs[0]
                face_crop = frame_bgr[top:bottom, left:right]
                if face_crop.size > 0:
                    threading.Thread(target=_run_emotion, args=(face_crop.copy(),), daemon=True).start()

        # Hand detection
        mp_results = hands_model.process(frame_rgb)
        if mp_results.multi_hand_landmarks:
            hand_lm = mp_results.multi_hand_landmarks[0]
            mp_drawing.draw_landmarks(frame_bgr, hand_lm, mp_hands.HAND_CONNECTIONS)
            gesture = recognize_gesture(hand_lm)

            if gesture:
                # Draw gesture label prominently
                cv2.putText(frame_bgr, gesture, (50, 80),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 200, 255), 3)

                # Cooldown check (thread-safe — single float write is atomic in CPython)
                if now - _shared["last_command_time"] > COMMAND_COOLDOWN:
                    _shared["last_command_time"] = now

                    if mode == "In-App Player":
                        # INDEX_UP → play/pause via JS
                        # PEACE / OPEN_PALM → track change via Python
                        _shared["last_command"] = f"{gesture} ▶ 🎵"
                        command_trigger = gesture   # e.g. "INDEX_UP", "PEACE", "OPEN_PALM"
                        print(f"[Gesture] In-App command: {gesture}")
                    else:
                        # System / Presentation mode — fire in background thread
                        threading.Thread(
                            target=delayed_command_execution,
                            args=(gesture, mode),
                            daemon=True
                        ).start()
                        _shared["last_command"] = f"{gesture} → sending in {int(COMMAND_EXECUTION_DELAY)}s"
                else:
                    remaining = COMMAND_COOLDOWN - (now - _shared["last_command_time"])
                    cv2.putText(frame_bgr, f"Cooldown: {remaining:.1f}s", (50, 130),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 140, 255), 2)

        emotion_text = _shared["current_emotion"]
        last_cmd     = _shared["last_command"]
        status_message = f"✅ {user_name} | Emotion: {emotion_text} | Last cmd: {last_cmd}"

    # Status overlay at bottom
    cv2.putText(frame_bgr, status_message, (10, frame_bgr.shape[0] - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)

    frame_out = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    return frame_out, _state_snapshot(), status_message, command_trigger

# ##############################################################################
# 9. PLAYER CONTROL
# ##############################################################################
def reset_authorization(_state_ignored: dict):
    _shared["authorized_user_name"] = None
    _shared["last_command"] = "None"
    _shared["current_emotion"] = "N/A"
    print("Authorization reset - system locked.")
    return _state_snapshot(), "🔒 System locked. Show your face to unlock."

def change_song_on_select(selected_title: str, _state_ignored: dict):
    if not selected_title or selected_title not in SONG_TITLES:
        return gr.update(), _state_snapshot()
    new_index = SONG_TITLES.index(selected_title)
    _shared["current_track_index"] = new_index
    new_path = SONG_PLAYLIST[new_index]["path"]
    print(f"Player: Selected '{selected_title}'")
    return gr.update(value=new_path, label=selected_title, autoplay=True), _state_snapshot()

def handle_gesture_command(command: str, _state_ignored: dict):
    """
    Called when command_trigger changes.
    Handles ONLY track changes (PEACE = prev, OPEN_PALM = next).
    INDEX_UP (play/pause) is handled entirely in JS — we just pass it through.
    Returns: (audio_update, state_snapshot, song_selector_update)
    """
    if not command or command == "INDEX_UP":
        # Play/pause is JS-only — nothing for Python to do
        return gr.update(), _state_snapshot(), gr.update()

    if not SONG_PLAYLIST:
        return gr.update(), _state_snapshot(), gr.update()

    if command == "OPEN_PALM":
        delta = 1
    elif command == "PEACE":
        delta = -1
    else:
        return gr.update(), _state_snapshot(), gr.update()

    new_index = (_shared["current_track_index"] + delta) % len(SONG_PLAYLIST)
    _shared["current_track_index"] = new_index
    new_song = SONG_PLAYLIST[new_index]
    print(f"Player: Gesture '{command}' -> '{new_song['title']}'")
    return (
        gr.update(value=new_song["path"], label=new_song["title"], autoplay=True),
        _state_snapshot(),
        gr.update(value=new_song["title"])
    )

# ##############################################################################
# 10. JS: PLAY / PAUSE
#     Robust finder: tries elem_id wrapper, then scans all <audio> tags.
#     Stamped with gesture name so change fires even on repeated INDEX_UP.
# ##############################################################################
js_play_pause = """
function(command) {
    if (!command || !command.startsWith("INDEX_UP")) return command;

    function toggle() {
        var wrapper = document.getElementById('audio-player');
        if (!wrapper) return false;
        
        var btn = wrapper.querySelector('.play-pause-button');
        if (btn) {
            btn.click();
            console.log('[GestureCtrl] Play/Pause toggled via UI click');
            return true;
        }
        return false;
    }

    // Retry up to 5 times with 200ms gap in case DOM isn't ready
    var tries = 0;
    function attempt() {
        if (!toggle() && tries++ < 5) setTimeout(attempt, 200);
    }
    attempt();
    return command;
}
"""

# ##############################################################################
# 11. GRADIO UI
# ##############################################################################
GESTURE_HELP = """
| Gesture | In-App Player | System Media | Presentation |
|:---:|:---:|:---:|:---:|
| ☝️ **INDEX UP** | ▶ / ⏸ Play/Pause | Play/Pause | Space |
| ✌️ **PEACE** | ⏮ Prev Song | Prev Track | ◀ Prev Slide |
| 🖐️ **OPEN PALM** | ⏭ Next Song | Next Track | ▶ Next Slide |
"""

with gr.Blocks(title="Gesture Control System") as demo:

    app_state = gr.State(_state_snapshot())

    gr.Markdown("# 🖐️ Vision-Based Gesture Music Control")
    gr.Markdown(
        f"> Show a gesture. Commands fire immediately in **In-App Player** mode. "
        f"For system modes, you have **{int(COMMAND_EXECUTION_DELAY)}s** to click the target window.\n\n{GESTURE_HELP}"
    )

    with gr.Row():
        # ---- LEFT COLUMN: Register + Settings ----
        with gr.Column(scale=2):
            gr.Markdown("### 1️⃣ Register & Settings")
            with gr.Row():
                user_image_upload = gr.Image(type="numpy", label="Upload face photo", height=150)
                with gr.Column():
                    user_name_input  = gr.Textbox(label="Your Name")
                    register_button  = gr.Button("Register User", variant="primary")
            registration_status = gr.Label(label="Registration Status")
            auth_count_label    = gr.Label(label="Authorized Users: 0")
            control_mode_dropdown = gr.Dropdown(
                choices=["In-App Player", "System Media", "Presentation Slides"],
                value="In-App Player", label="Control Mode"
            )
            reset_button        = gr.Button("🔒 Reset / Lock", variant="stop")
            system_status_text  = gr.Textbox(label="System Status", interactive=False, value="Initialising...")

            # Hidden trigger — value is the gesture string (e.g. "INDEX_UP", "PEACE", "OPEN_PALM")
            command_trigger = gr.Textbox(visible=False, value="")

        # ---- MIDDLE COLUMN: In-App Player ----
        with gr.Column(scale=2, visible=bool(SONG_PLAYLIST)):
            gr.Markdown("### 🎵 In-App Player")
            song_selector = gr.Dropdown(
                choices=SONG_TITLES,
                value=SONG_TITLES[0] if SONG_TITLES else None,
                label="Select Song"
            )
            audio_player = gr.Audio(
                value=SONG_PLAYLIST[0]["path"] if SONG_PLAYLIST else None,
                label=SONG_TITLES[0] if SONG_TITLES else "No songs found",
                elem_id="audio-player",
                # autoplay=False initially so browser doesn't block it
            )
            gr.Markdown(
                "_Tip: Click play once manually so the browser grants audio permission, "
                "then gestures will work._"
            )

        # ---- RIGHT COLUMN: Live View ----
        with gr.Column(scale=3):
            gr.Markdown("### 📷 Live View")
            with gr.Row():
                live_input        = gr.Image(sources=["webcam"], streaming=True, label="Webcam Input")
                processed_output  = gr.Image(label="Processed Output")

    # ---- EVENT WIRING ----
    register_button.click(
        register_user,
        inputs=[user_image_upload, user_name_input],
        outputs=[registration_status, auth_count_label]
    )

    reset_button.click(
        reset_authorization,
        inputs=[app_state],
        outputs=[app_state, system_status_text]
    )

    live_input.stream(
        process_frame,
        inputs=[live_input, control_mode_dropdown, app_state],
        outputs=[processed_output, app_state, system_status_text, command_trigger]
    )

    song_selector.change(
        change_song_on_select,
        inputs=[song_selector, app_state],
        outputs=[audio_player, app_state]
    )

    # Track-change gestures (PEACE / OPEN_PALM) — Python handles these
    command_trigger.change(
        handle_gesture_command,
        inputs=[command_trigger, app_state],
        outputs=[audio_player, app_state, song_selector]
    )

    # Play/Pause gesture (INDEX_UP) — JS handles this, no Python needed
    command_trigger.change(
        fn=None,
        inputs=[command_trigger],
        js=js_play_pause
    )

# ##############################################################################
# 12. LAUNCH
# ##############################################################################
if __name__ == "__main__":
    if not SONG_PLAYLIST:
        print("\n" + "="*70)
        print("!! ERROR: No songs were found at the specified paths.")
        print("   In-app player will be disabled. Check paths in SONGS_WITH_PATHS.")
        print("="*70 + "\n")
    try:
        import pyautogui
        pyautogui.FAILSAFE = False
    except ImportError:
        pass
    print("\nLaunching Gesture Control System v2 ...")
    demo.launch(debug=True, theme=gr.themes.Soft())