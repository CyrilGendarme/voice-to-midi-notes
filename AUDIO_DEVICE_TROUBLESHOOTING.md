# Audio Device Detection Troubleshooting Guide

## Issue: Microphone Not Found

If your laptop's microphone is not being detected by VoiceToMIDI, follow these steps to diagnose and fix the issue.

### Step 1: Run Diagnostics Script

First, run the built-in diagnostics script to see all available audio devices:

```bash
python debug_audio_devices.py
```

This script will show:
- All audio devices on your system
- Which devices are input (microphone), output (speakers), or both
- Whether each device is accessible by the application
- Which devices are being skipped and why

### Step 2: Check Windows Audio Settings

1. **Check if microphone is enabled:**
   - Right-click the sound icon in the system tray (bottom right)
   - Select "Open Sound settings"
   - Scroll down to "Input"
   - Your microphone should appear and show a green checkmark

2. **Check microphone permissions:**
   - In Sound settings, scroll down to "App volume and device preferences"
   - Look for Python/VoiceToMIDI and ensure microphone access is allowed

3. **Set default microphone:**
   - In Sound settings under "Input", select your microphone as the default device

### Step 3: Update Audio Drivers

1. **For Realtek audio (most common):**
   - Visit realtek.com or your laptop manufacturer's support page
   - Download the latest audio driver
   - Install and restart

2. **For other audio:**
   - Open Device Manager (Win+X, then Device Manager)
   - Expand "Sound, video and game controllers"
   - Right-click your audio device → Update driver

### Step 4: Check Device Filtering

The application filters out known problematic devices to avoid crashes:

**Currently skipped device types:**
- WDM-KS drivers (Windows Driver Model - often incompatible)
- "Stereo Mix" (virtual recording device)
- "WASAPI loopback" (Windows virtual loopback)

**If your device is being skipped:**
- This is intentional to prevent system instability
- Your device is likely a virtual device or incompatible driver
- Try updating your audio drivers

### Step 5: Enable Debug Logging

To see detailed device detection logs when launching the application:

```bash
# Set log level to DEBUG for more details
python -c "import logging; logging.getLogger().setLevel(logging.DEBUG)" && python src/main.py
```

### Step 6: Common Solutions

| Symptom | Solution |
|---------|----------|
| Microphone doesn't appear in diagnostics | Device isn't recognized by Windows - update drivers |
| Microphone appears but marked "✗ FAILED" | Microphone is in use by another app or has driver conflict |
| Multiple fake/virtual mics appear | Normal - ignore them, focus on physical microphone |
| Laptop has built-in mic but not detected | Try: Settings → Privacy → Microphone → toggle off/on |

### Step 7: Report Issue

If the diagnostics script shows your microphone but VoiceToMIDI doesn't find it:

1. Run: `python debug_audio_devices.py` and save the output
2. Check the console log for debug messages about your device
3. Note the device ID, name, and any error messages
4. Report with this information for debugging

### Technical Details

**Device Detection Process:**
1. Query all audio devices from the system
2. Filter out known problematic devices
3. Probe each remaining device by attempting to open an input stream
4. Return only devices that pass the probe

**Why devices might be skipped:**
- No input channels detected (not a microphone)
- Known incompatible driver (WDM-KS)
- Virtual/loopback device (causes performance issues)

**Recommendation if microphone still not found:**
1. Run `python debug_audio_devices.py` - shows detailed device info
2. Update audio drivers from manufacturer's website
3. Try different USB microphone if available
4. Check Windows Sound Settings to ensure mic is default input device

---

**For more help:** Run `python debug_audio_devices.py` to generate detailed diagnostics
