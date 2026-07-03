# 🖐️ Vision-Based Gesture Control & Authentication System

[![Python Version](https://img.shields.io/badge/python-3.8%20%7C%203.9%20%7C%203.10%20%7C%203.11-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Gradio UI](https://img.shields.io/badge/UI-Gradio-orange.svg)](https://github.com/gradio-app/gradio)
[![MediaPipe](https://img.shields.io/badge/AI-MediaPipe-blue.svg)](https://github.com/google/mediapipe)

A smart, vision-controlled application that leverages real-time face authentication, emotion analysis, and hand gestures to control music players, presentations, or general system-wide media. Powered by MediaPipe, Face Recognition, DeepFace, and Gradio.

---

## 🌟 Key Features

* **🔒 Secure Face Authentication**: The system stays locked until an authorized face is recognized by the webcam. You can register new users directly through the web UI.
* **🎭 Real-Time Emotion Analysis**: Dynamically evaluates the user's expression (e.g., Happy, Neutral, Sad, Surprised) while they are active.
* **🖐️ Precise Gesture Routing**: Translates real-time hand movements into system commands without overlap.
* **⚙️ Multi-Mode Control**:
  * **In-App Player**: Play, pause, and skip music tracks directly inside the browser UI.
  * **System Media**: Simulates physical media keys to control external players like Spotify, Apple Music, or YouTube.
  * **Presentation Slides**: Simulates keyboard inputs (`Space`, `Left`, `Right`) to slide forward and backward during presentations.

---

## ☝️ Gesture Quick Reference

| Gesture | In-App Music Player | System Media Mode | Presentation Mode |
| :---: | :---: | :---: | :---: |
| ☝️ **INDEX UP** | ▶ / ⏸ Play / Pause | Play / Pause | Space (Next slide/pause) |
| ✌️ **PEACE** | ⏮ Previous Song | Previous Track | ◀ Previous Slide |
| 🖐️ **OPEN PALM** | ⏭ Next Song | Next Track | ▶ Next Slide |

---

## 🛠️ System Requirements & Prerequisites

### 1. Hardware
* A working **Webcam**
* A CPU/GPU capable of running real-time frame processing

### 2. C++ Compiler Tools (Crucial for `dlib` & `face_recognition`)
The `face_recognition` library depends on `dlib`, which compiles C++ code during installation.
* **Windows**: Download and install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) and select the **Desktop development with C++** workload.
* **macOS**: Install Xcode Command Line Tools by running:
  ```bash
  xcode-select --install
  ```
* **Linux**: Install development libraries:
  ```bash
  sudo apt-get install build-essential cmake libopenblas-dev liblapack-dev libx11-dev
  ```

---

## 🚀 Installation Guide

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/YOUR_USERNAME/gesture-control-system.git
   cd gesture-control-system
   ```

2. **Create a Virtual Environment**:
   ```bash
   python -m venv venv
   ```

3. **Activate the Virtual Environment**:
   * **Windows (PowerShell)**:
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   * **macOS / Linux**:
     ```bash
     source venv/bin/activate
     ```

4. **Install Dependencies**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

---

## 🏃 How to Run

1. Make sure your webcam is connected and not in use by another application.
2. Run the application:
   ```bash
   python gesture_media_app.py
   ```
3. Open your browser and navigate to the local server URL (usually `http://127.0.0.1:7860`).

---

## 📂 Project Structure

```text
├── gesture_media_app.py   # Main application source code
├── requirements.txt       # Python dependencies list
├── .gitignore             # Files to ignore in Git
├── LICENSE                # MIT License document
└── README.md              # Project documentation (this file)
```

---

## 🔧 Troubleshooting

### ❌ `dlib` or `face_recognition` Installation Fails
Make sure you have CMake installed and C++ compiler tools added to your system environment variables. You can try installing CMake manually:
```bash
pip install cmake
```
And then retry installing the requirements.

### 🎵 In-App Player says "No valid song paths found"
The `SONGS_WITH_PATHS` dictionary inside `gesture_media_app.py` has placeholder local paths. To use the in-app music player, open [gesture_media_app.py](gesture_media_app.py) and update the file paths under `SONGS_WITH_PATHS` (around line 55) to point to valid `.mp3` files on your computer.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
