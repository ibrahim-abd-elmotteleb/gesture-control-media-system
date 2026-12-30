"""Presses media and arrow keys on Windows, macOS and Linux."""

import platform
import subprocess
import time

SYSTEM = platform.system()

WINDOWS_CODES = {
    "playpause": 0xB3,
    "nexttrack": 0xB0,
    "prevtrack": 0xB1,
    "space": 0x20,
    "left": 0x25,
    "right": 0x27,
}
MAC_CODES = {
    "playpause": 100,
    "nexttrack": 101,
    "prevtrack": 98,
    "space": 49,
    "left": 123,
    "right": 124,
}
LINUX_COMMANDS = {
    "playpause": ["playerctl", "play-pause"],
    "nexttrack": ["playerctl", "next"],
    "prevtrack": ["playerctl", "previous"],
    "space": ["xdotool", "key", "space"],
    "left": ["xdotool", "key", "Left"],
    "right": ["xdotool", "key", "Right"],
}


def press(key: str) -> None:
    if SYSTEM == "Windows":
        import ctypes

        key_up = 0x0002
        ctypes.windll.user32.keybd_event(WINDOWS_CODES[key], 0, 0, 0)
        time.sleep(0.05)
        ctypes.windll.user32.keybd_event(WINDOWS_CODES[key], 0, key_up, 0)
    elif SYSTEM == "Darwin":
        script = f'tell application "System Events" to key code {MAC_CODES[key]}'
        subprocess.run(["osascript", "-e", script], check=True, timeout=3)
    else:
        subprocess.run(LINUX_COMMANDS[key], check=True, timeout=3)
