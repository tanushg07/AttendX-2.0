# PROFESSIONAL CLI SYSTEM - QUICK REFERENCE

## 🎯 BASIC USAGE

### **Default Webcam:**
```powershell
python face_system.py
```

### **Specific Webcam:**
```powershell
python face_system.py --camera 1
```

### **RTSP Stream:**
```powershell
python face_system.py --rtsp rtsp://192.168.1.100:554/stream
```

### **RTSP with Authentication:**
```powershell
python face_system.py --rtsp rtsp://admin:password@192.168.1.100:554/stream
```

### **Video File:**
```powershell
python face_system.py --video input.mp4
```

---

## ⚙️ ADVANCED OPTIONS

### **Adjust Confidence Threshold:**
```powershell
python face_system.py --threshold 0.7
```
- 0.6 = Default (balanced)
- 0.7-0.8 = Stricter (fewer false positives)
- 0.4-0.5 = Lenient (more matches)

### **Headless Mode (No Display):**
```powershell
python face_system.py --headless
```
Perfect for servers or background processing

### **Performance Tuning:**
```powershell
# Process every 2nd frame (2x faster)
python face_system.py --skip-frames 2

# Smaller resize (faster processing)
python face_system.py --resize 0.2

# Both for maximum speed
python face_system.py --skip-frames 2 --resize 0.2
```

### **Hide FPS Counter:**
```powershell
python face_system.py --no-fps
```

### **Force Rebuild Cache:**
```powershell
python face_system.py --rebuild-cache
```

### **Save Recognition Log:**
```powershell
python face_system.py --output-log recognition.log
```

### **Custom Face Folder:**
```powershell
python face_system.py --pics-folder C:\MyFaces
```

---

## 🌐 ENVIRONMENT VARIABLES

Set default values without command-line args:

### **Windows (PowerShell):**
```powershell
# Set RTSP URL
$env:RTSP_URL = "rtsp://192.168.1.100:554/stream"

# Set default camera
$env:CAMERA_INDEX = "1"

# Set confidence threshold
$env:CONFIDENCE_THRESHOLD = "0.7"

# Run system (uses env vars)
python face_system.py
```

### **Windows (CMD):**
```cmd
set RTSP_URL=rtsp://192.168.1.100:554/stream
set CAMERA_INDEX=1
set CONFIDENCE_THRESHOLD=0.7
python face_system.py
```

### **Linux/Mac:**
```bash
export RTSP_URL="rtsp://192.168.1.100:554/stream"
export CAMERA_INDEX=1
export CONFIDENCE_THRESHOLD=0.7
python face_system.py
```

---

## 📋 REAL-WORLD EXAMPLES

### **Example 1: Office Entrance**
```powershell
python face_system.py --rtsp rtsp://camera.office.local/entrance --threshold 0.75 --output-log entrance.log
```

### **Example 2: Multiple Cameras**
```powershell
# Terminal 1
python face_system.py --camera 0 --output-log camera0.log

# Terminal 2
python face_system.py --camera 1 --output-log camera1.log
```

### **Example 3: Server Deployment**
```powershell
python face_system.py --rtsp rtsp://192.168.1.100:554/stream --headless --threshold 0.7 --output-log server.log
```

### **Example 4: High-Speed Mode**
```powershell
python face_system.py --skip-frames 3 --resize 0.2 --no-fps
```

### **Example 5: Process Recorded Video**
```powershell
python face_system.py --video recording.mp4 --threshold 0.65
```

---

## 🛠️ COMPLETE OPTIONS LIST

```
usage: face_system.py [-h] [--camera INDEX | --rtsp URL | --video FILE]
                      [--threshold FLOAT] [--tolerance FLOAT] [--headless]
                      [--no-fps] [--resize FACTOR] [--skip-frames N]
                      [--pics-folder PATH] [--rebuild-cache]
                      [--output-log FILE] [--version]

VIDEO SOURCE OPTIONS:
  --camera INDEX        Webcam index (default: 0)
  --rtsp URL           RTSP stream URL
  --video FILE         Video file path

RECOGNITION OPTIONS:
  --threshold FLOAT    Confidence threshold 0.0-1.0 (default: 0.6)
  --tolerance FLOAT    Face matching tolerance (default: 0.6)

DISPLAY OPTIONS:
  --headless           Run without display window
  --no-fps             Hide FPS counter

PERFORMANCE OPTIONS:
  --resize FACTOR      Frame resize factor (default: 0.25)
  --skip-frames N      Process every Nth frame (default: 1)

SYSTEM OPTIONS:
  --pics-folder PATH   Folder with known faces (default: Pics)
  --rebuild-cache      Force rebuild face encodings cache
  --output-log FILE    Save recognition log to file

INFO OPTIONS:
  --version            Show version and exit
  -h, --help           Show help message
```

---

## 🎯 COMPARISON: OLD vs NEW

### **OLD SYSTEM (face_recognition_system.py):**
```powershell
python face_recognition_system.py
```
✓ Simple  
✗ Webcam only  
✗ No RTSP support  
✗ Fixed settings  

### **NEW SYSTEM (face_system.py):**
```powershell
python face_system.py --rtsp rtsp://192.168.1.100:554/stream --headless
```
✓ Professional CLI  
✓ RTSP support  
✓ Webcam support  
✓ Video file support  
✓ Configurable everything  
✓ Server mode  
✓ Environment variables  

---

## 🚀 DEPLOYMENT SCENARIOS

### **Scenario 1: Development**
```powershell
python face_system.py
```
Uses default webcam, displays window

### **Scenario 2: Testing RTSP**
```powershell
python face_system.py --rtsp rtsp://192.168.1.100:554/stream
```
Test RTSP stream with display

### **Scenario 3: Production Server**
```powershell
python face_system.py --rtsp rtsp://camera/stream --headless --output-log prod.log --threshold 0.75
```
No display, logs everything, stricter matching

### **Scenario 4: Video Analysis**
```powershell
python face_system.py --video recording.mp4 --output-log analysis.log
```
Process recorded video

---

## 🔧 TROUBLESHOOTING

### **RTSP Not Connecting:**
```powershell
# Try with explicit timeout
python face_system.py --rtsp "rtsp://192.168.1.100:554/stream?timeout=10000000"

# Check if URL is accessible
ffplay rtsp://192.168.1.100:554/stream
```

### **Low Performance:**
```powershell
# Optimize for speed
python face_system.py --skip-frames 2 --resize 0.2
```

### **Too Many False Positives:**
```powershell
# Increase threshold
python face_system.py --threshold 0.75
```

### **Missing Recognitions:**
```powershell
# Lower threshold
python face_system.py --threshold 0.5
```

---

## 📊 PERFORMANCE RECOMMENDATIONS

| Use Case | Command |
|----------|---------|
| **Accuracy** | `--threshold 0.7 --skip-frames 1` |
| **Speed** | `--skip-frames 3 --resize 0.2` |
| **Balanced** | `--threshold 0.6 --skip-frames 1` (default) |
| **Server** | `--headless --output-log server.log` |

---

## ✅ MIGRATION FROM OLD SYSTEM

### **Before:**
```powershell
python face_recognition_system.py
```

### **After (equivalent):**
```powershell
python face_system.py
```

### **After (with new features):**
```powershell
python face_system.py --rtsp rtsp://camera/stream
```

**Both systems work! Use face_system.py for advanced features.**

---

## 🎉 SUMMARY

**NEW CAPABILITIES:**
- ✅ RTSP stream support
- ✅ Multiple webcam support
- ✅ Video file processing
- ✅ Headless server mode
- ✅ Environment variables
- ✅ Configurable everything
- ✅ Professional logging
- ✅ Graceful fallbacks

**ENTERPRISE-READY!** 🚀
