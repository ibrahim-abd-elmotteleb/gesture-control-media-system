# Gesture media control

Control music and slides with hand gestures through a webcam. The app stays locked until it sees a
face you registered.

| Gesture | In-App Player | System Media | Presentation Slides |
| --- | --- | --- | --- |
| Index finger up | Play or pause | Play or pause | Space |
| Peace sign | Previous song | Previous track | Previous slide |
| Open palm | Next song | Next track | Next slide |

## How it works

1. **Unlock:** DeepFace compares the camera picture with the registered faces.
2. **Find the hand:** MediaPipe marks 21 points on the hand.
3. **Name the gesture:** the app checks which fingertips are above their middle joints.
4. **Act:** it controls the built-in player, or presses a media or arrow key for another app. A pause
   of 2.5 seconds between commands prevents accidental repeats.

DeepFace also estimates the facial expression and shows it in the status line. It does not control
anything.

Faces stay in memory and are forgotten when the app closes. Pictures are not saved or sent anywhere.

## Run it

You need a webcam and Python 3.11 to 3.13. On Linux, also install `playerctl` and `xdotool` to control
other apps.

```bash
git clone https://github.com/ibrahim-abd-elmotteleb/gesture-control-media-system.git
cd gesture-control-media-system
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python gesture_media_app.py
```

Open http://127.0.0.1:7860 and register a photo of your face. Then turn on the camera and press
**Record** to start. The first run downloads the hand, face and expression models.

To use the built-in player, put MP3 files in the `songs` folder before you start the app.

## Test it

The gesture rules have tests that need no camera or large packages.

```bash
pip install pytest
pytest
```

## Files

| File | Contents |
| --- | --- |
| `gesture_media_app.py` | Web page, face check and camera handling |
| `gestures.py` | Gesture rules |
| `media_keys.py` | Key presses on Windows, macOS and Linux |

## Limits

- The hand must be upright, because the rules compare heights.
- The face check is for convenience, not security. A photo of a registered person can unlock it, and
  so can about 1 in 250 strangers, measured on low-resolution photos of 40 people.

## License

[MIT](LICENSE)
