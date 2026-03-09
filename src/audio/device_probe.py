"""Probe and detect available audio input/output devices."""

import sounddevice as sd
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from loguru import logger

# Cache for device probe results to avoid re-probing
_probe_cache = {}

# Known problematic device drivers/patterns to skip
SKIP_DEVICE_PATTERNS = [
    "WDM-KS",
    "Stereo Mix",
    "WASAPI loopback",
    "Virtual",
    "Headset - VoIP",
]


def _should_skip_device(device_info: dict, device_name: str) -> bool:
    """
    Check if a device should be skipped based on known problematic patterns.

    Args:
        device_info: Device info dict from sounddevice
        device_name: Device name string

    Returns:
        True if device should be skipped, False otherwise
    """
    # Skip devices with no input channels or very low latency info
    if device_info.get("max_input_channels", 0) <= 0:
        return True

    # Skip known problematic device types
    for pattern in SKIP_DEVICE_PATTERNS:
        if pattern.lower() in device_name.lower():
            return True

    return False


def _probe_input_device(device_id: int, timeout: float = 0.3) -> bool:
    """
    Test if an input device is actually accessible.

    Args:
        device_id: Device index to probe
        timeout: Timeout in seconds for the probe (reduced for faster startup)

    Returns:
        True if device is accessible, False otherwise
    """
    # Check cache first
    if device_id in _probe_cache:
        return _probe_cache[device_id]

    def probe():
        try:
            # Try to open the device briefly with conservative settings
            with sd.InputStream(
                device=device_id, channels=1, samplerate=44100, blocksize=512
            ):
                pass
            return True
        except Exception as e:
            # Only log unexpected errors at trace level to reduce noise
            logger.trace(f"Input device {device_id} probe failed: {e}")
            return False

    # Run probe in a thread with timeout to avoid blocking
    result = [False]

    def run_probe():
        result[0] = probe()

    thread = threading.Thread(target=run_probe, daemon=True)
    thread.start()
    thread.join(timeout=timeout)

    # Cache the result
    _probe_cache[device_id] = result[0]
    return result[0]


def _probe_output_device(device_id: int, timeout: float = 0.3) -> bool:
    """
    Test if an output device is actually accessible.

    Args:
        device_id: Device index to probe
        timeout: Timeout in seconds for the probe (reduced for faster startup)

    Returns:
        True if device is accessible, False otherwise
    """
    def probe():
        try:
            # Try to open the device briefly with conservative settings
            with sd.OutputStream(
                device=device_id, channels=1, samplerate=44100, blocksize=512
            ):
                pass
            return True
        except Exception as e:
            # Only log unexpected errors at trace level to reduce noise
            logger.trace(f"Output device {device_id} probe failed: {e}")
            return False

    # Run probe in a thread with timeout to avoid blocking
    result = [False]

    def run_probe():
        result[0] = probe()

    thread = threading.Thread(target=run_probe, daemon=True)
    thread.start()
    thread.join(timeout=timeout)

    # Cache the result
    _probe_cache[device_id] = result[0]
    return result[0]


def get_available_input_devices() -> list[dict]:
    """
    Get only available (plugged-in, accessible) audio input devices.

    Uses filtering to skip known problematic devices and reduces startup time.

    Returns:
        List of dicts with keys: id, name, channels
    """
    available = []
    devices = sd.query_devices()

    # Candidates to probe (after filtering)
    candidates = []

    for i, d in enumerate(devices):
        # Skip devices that are clearly unusable
        if _should_skip_device(d, d.get("name", "")):
            continue

        candidates.append((i, d))

    # Probe candidates in parallel for faster startup
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_probe_input_device, device_id): (device_id, device_info)
            for device_id, device_info in candidates
        }

        for future in as_completed(futures):
            device_id, device_info = futures[future]
            try:
                if future.result():
                    available.append(
                        {
                            "id": device_id,
                            "name": device_info["name"],
                            "channels": device_info["max_input_channels"],
                        }
                    )
            except Exception as e:
                logger.trace(f"Error checking input device {device_id}: {e}")

    logger.info(f"Found {len(available)} available input device(s)")
    return available


def get_available_output_devices() -> list[dict]:
    """
    Get only available (plugged-in, accessible) audio output devices.

    Uses filtering to skip known problematic devices and reduces startup time.

    Returns:
        List of dicts with keys: id, name, channels
    """
    available = []
    devices = sd.query_devices()

    # Candidates to probe (after filtering)
    candidates = []

    for i, d in enumerate(devices):
        # Skip devices that are clearly unusable
        if d.get("max_output_channels", 0) <= 0:
            continue

        if _should_skip_device(d, d.get("name", "")):
            continue

        candidates.append((i, d))

    # Probe candidates in parallel for faster startup
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_probe_output_device, device_id): (device_id, device_info)
            for device_id, device_info in candidates
        }

        for future in as_completed(futures):
            device_id, device_info = futures[future]
            try:
                if future.result():
                    available.append(
                        {
                            "id": device_id,
                            "name": device_info["name"],
                            "channels": device_info["max_output_channels"],
                        }
                    )
            except Exception as e:
                logger.trace(f"Error checking output device {device_id}: {e}")

    logger.info(f"Found {len(available)} available output device(s)")
    return available
