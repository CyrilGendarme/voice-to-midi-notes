"""Probe and detect available audio input/output devices."""

import sounddevice as sd
import threading
from loguru import logger


def _probe_input_device(device_id: int, timeout: float = 0.5) -> bool:
    """
    Test if an input device is actually accessible.
    
    Args:
        device_id: Device index to probe
        timeout: Timeout in seconds for the probe
    
    Returns:
        True if device is accessible, False otherwise
    """
    def probe():
        try:
            # Try to open the device briefly
            with sd.InputStream(device=device_id, channels=1, samplerate=44100, blocksize=64):
                pass
            return True
        except Exception as e:
            logger.debug(f"Input device {device_id} probe failed: {e}")
            return False
    
    # Run probe in a thread with timeout to avoid blocking
    result = [False]
    
    def run_probe():
        result[0] = probe()
    
    thread = threading.Thread(target=run_probe, daemon=True)
    thread.start()
    thread.join(timeout=timeout)
    
    return result[0]


def _probe_output_device(device_id: int, timeout: float = 0.5) -> bool:
    """
    Test if an output device is actually accessible.
    
    Args:
        device_id: Device index to probe
        timeout: Timeout in seconds for the probe
    
    Returns:
        True if device is accessible, False otherwise
    """
    def probe():
        try:
            # Try to open the device briefly
            with sd.OutputStream(device=device_id, channels=1, samplerate=44100, blocksize=64):
                pass
            return True
        except Exception as e:
            logger.debug(f"Output device {device_id} probe failed: {e}")
            return False
    
    # Run probe in a thread with timeout to avoid blocking
    result = [False]
    
    def run_probe():
        result[0] = probe()
    
    thread = threading.Thread(target=run_probe, daemon=True)
    thread.start()
    thread.join(timeout=timeout)
    
    return result[0]


def get_available_input_devices() -> list[dict]:
    """
    Get only available (plugged-in, accessible) audio input devices.
    
    Returns:
        List of dicts with keys: id, name, channels
    """
    available = []
    devices = sd.query_devices()
    
    for i, d in enumerate(devices):
        # Skip devices with no input channels
        if d["max_input_channels"] <= 0:
            continue
        
        # Probe if device is actually accessible
        if _probe_input_device(i):
            available.append({
                "id": i,
                "name": d["name"],
                "channels": d["max_input_channels"],
            })
    
    return available


def get_available_output_devices() -> list[dict]:
    """
    Get only available (plugged-in, accessible) audio output devices.
    
    Returns:
        List of dicts with keys: id, name, channels
    """
    available = []
    devices = sd.query_devices()
    
    for i, d in enumerate(devices):
        # Skip devices with no output channels
        if d["max_output_channels"] <= 0:
            continue
        
        # Probe if device is actually accessible
        if _probe_output_device(i):
            available.append({
                "id": i,
                "name": d["name"],
                "channels": d["max_output_channels"],
            })
    
    return available
