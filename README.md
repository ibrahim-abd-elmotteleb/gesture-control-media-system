# Vision-Based Gesture Control and Authentication System

This project is a Python application that uses a webcam to authenticate users, analyze facial expressions, and control media playback or presentation slides using hand gestures. It is built on top of Gradio, MediaPipe, and face_recognition.

## Features

* **Face Authentication**: The system remains locked until a registered user is detected. New users can be registered directly through the user interface.
* **Expression Recognition**: Detects dominant facial expressions (such as happy, neutral, or sad) using DeepFace.
* **Gesture Mapping**:
  * **Index Up**: Play / Pause
  * **Peace**: Previous Track / Slide
  * **Open Palm**: Next Track / Slide
* **Control Modes**:
  * **In-App Player**: Controls the built-in Gradio audio player.
  * **System Media**: Simulates physical media keys to control external players like Spotify or YouTube.
  * **Presentation Slides**: Simulates keyboard inputs (Space, Left, Right) to navigate slides.

## Prerequisites

Before installing, ensure your system meets the requirements for compiling the face recognition dependencies:

* **Windows**: Install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) and select the "Desktop development with C++" workload.
* **macOS**: Install Xcode command line tools:
  ```bash
  xcode-select --install
  ```
* **Linux**: Install the required build libraries:
  ```bash
  sudo apt-get install build-essential cmake libopenblas-dev liblapack-dev libx11-dev
  ```

## Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/ibrahim-abd-elmotteleb/gesture-control-media-system.git
   cd gesture-control-media-system
   ```

2. Set up and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. Install the dependencies:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

## Running the Application

Start the server:
```bash
python gesture_media_app.py
```

Once running, open your browser and navigate to `http://127.0.0.1:7860`.

## Audio Configuration

The application includes sample track titles. To make the in-app player work with your local files, edit `SONGS_WITH_PATHS` in `gesture_media_app.py` to point to valid MP3 file paths on your machine.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
