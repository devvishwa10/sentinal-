# 🎯 SENTINEL — Unattended Object Detection System

**Real-time CCTV/Webcam pe suspicious unattended objects detect karna**

---

## 📁 Project Structure

```
sentinel_system/
│
├── main.py                  ← Entry point (yahan se run karo)
├── config.py                ← Sab settings yahan hain
├── requirements.txt         ← Dependencies
│
├── modules/
│   ├── video_input.py       ← MODULE 1: Webcam/Video read karo
│   ├── frame_processor.py   ← MODULE 2: Frame resize & clean
│   ├── object_detector.py   ← MODULE 3: YOLOv8 detection
│   ├── object_tracker.py    ← MODULE 4: Deep SORT tracking
│   ├── association.py       ← MODULE 5: Person-Object link
│   ├── unattended_logic.py  ← MODULE 6: Timer logic
│   └── alert_system.py      ← MODULE 7: Alert (sound/snap/email)
│
├── utils/
│   └── drawing.py           ← Bounding box, HUD, overlays
│
└── snapshots/               ← Alert ke time screenshots yahan save honge
```

---

## ⚙️ Setup (Step by Step)

### Step 1: Python environment banao

```bash
# Virtual environment (recommended)
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### Step 2: Dependencies install karo

```bash
pip install -r requirements.txt
```

> **Note:** YOLOv8 model (`yolov8n.pt`) pehli baar automatically download hoga.

### Step 3: Run karo!

```bash
# Default webcam (camera index 0)
python main.py

# Specific camera index
python main.py --source 1

# Video file
python main.py --source videos/airport.mp4

# Custom threshold (30 seconds)
python main.py --threshold 30
```

---

## 🖥️ Controls (Window ke andar)

| Key | Action |
|-----|--------|
| `Q` or `ESC` | Quit |
| `R` | Sab timers reset karo |
| `S` | Manual screenshot lo |
| `+` | Timer threshold +5s karo |
| `-` | Timer threshold -5s karo |

---

## 🔧 Settings (config.py)

| Setting | Default | Description |
|---------|---------|-------------|
| `CAMERA_SOURCE` | `0` | 0=webcam, 1=second cam, ya video path |
| `YOLO_MODEL` | `yolov8n.pt` | n=fast, s/m=accurate |
| `UNATTENDED_THRESHOLD_SECONDS` | `20` | Kitne sec baad alert aaye |
| `ASSOCIATION_DISTANCE_RATIO` | `0.25` | Person-object distance threshold |
| `ENABLE_SOUND_ALERT` | `True` | Beep sound |
| `ENABLE_SNAPSHOT` | `True` | Screenshot save |
| `ENABLE_EMAIL_ALERT` | `False` | Email notification |

---

## 🧠 System Pipeline

```
📹 Webcam/Video
      ↓
🖼️  Frame Extract & Resize
      ↓
🤖  YOLOv8 Detection
    → Person, Backpack, Suitcase, Handbag detect karo
      ↓
🔖  Deep SORT Tracking
    → Har object ko unique ID do
      ↓
👤  Person-Object Association
    → Distance se check karo: owner paas hai?
      ↓
⏱️  Timer Logic
    → Owner door gaya? Timer start!
    → Timer > threshold? UNATTENDED!
      ↓
🚨  Alert System
    → Sound + Snapshot + Email
```

---

## 📦 Requirements

- Python 3.8+
- Webcam ya CCTV camera
- GPU optional (CPU pe bhi chalega, thoda slow)
- 4GB+ RAM

---

## ❓ Troubleshooting

**Camera nahi khul raha?**
```bash
# Dusra index try karo
python main.py --source 1
```

**YOLOv8 slow hai?**
- `config.py` mein `YOLO_MODEL = 'yolov8n.pt'` rakho (fastest)
- `FRAME_WIDTH = 640` kar do (smaller frame = faster)

**Sound alert kaam nahi kar raha?**
```bash
pip install pygame numpy
```

**Deep SORT error?**
```bash
pip install deep-sort-realtime
```
