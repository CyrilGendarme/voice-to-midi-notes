"""Probe and detect available audio input/output devices."""

import sounddevice as sd
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from loguru import logger

# Cache for device probe results to avoid re-probing
_probe_cache = {}

# Known problematic device drivers/patterns to skip
# Note: Keep this conservative - only skip devices known to cause problems
SKIP_DEVICE_PATTERNS = [
    "WDM-KS",  # Windows Driver Model - often incompatible with PortAudio
    "Stereo Mix",  # Windows virtual recording device
    "WASAPI loopback",  # Windows virtual loopback
    "Stereo Mixer",  # Alternative name for stereo mix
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
    # Skip devices with no input channels
    if device_info.get("max_input_channels", 0) <= 0:
        return True

    # Skip known problematic device types
    for pattern in SKIP_DEVICE_PATTERNS:
        if pattern.lower() in device_name.lower():
            logger.debug(
                f"Device '{device_name}': Skipped (matches pattern '{pattern}')"
            )
            return True

    return False


def _probe_input_device(device_id: int, timeout: float = 0.5) -> bool:
    """
    Test if an input device is actually accessible.

    Args:
        device_id: Device index to probe
        timeout: Timeout in seconds for the probe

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
            logger.debug(f"Device {device_id} probe failed: {str(e)[:80]}")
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
            # Try to open the device briefly with conservative settings
            with sd.OutputStream(
                device=device_id, channels=1, samplerate=44100, blocksize=512
            ):
                pass
            return True
        except Exception as e:
            logger.debug(f"Device {device_id} probe failed: {str(e)[:80]}")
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

    logger.debug(f"System reports {len(devices)} total audio devices")

    # Candidates to probe (after filtering)
    candidates = []

    for i, d in enumerate(devices):
        device_name = d.get("name", "Unknown")
        max_input = d.get("max_input_channels", 0)

        # Skip devices that are clearly unusable
        if _should_skip_device(d, device_name):
            logger.debug(f"Device {i} ('{device_name}'): Filtered out")
            continue

        if max_input > 0:
            logger.debug(
                f"Device {i} ('{device_name}'): Queued for probing ({max_input} input channels)"
            )
            candidates.append((i, d))
        else:
            logger.debug(f"Device {i} ('{device_name}'): No input channels, skipping")

    logger.info(
        f"Probing {len(candidates)} candidate input devices (filtered from {len(devices)} total)"
    )

    # Probe candidates in parallel for faster startup
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_probe_input_device, device_id): (device_id, device_info)
            for device_id, device_info in candidates
        }

        for future in as_completed(futures):
            device_id, device_info = futures[future]
            try:
                device_name = device_info.get("name", "Unknown")
                if future.result():
                    logger.debug(
                        f"Device {device_id} ('{device_name}'): ✓ Accessible - Added to available list"
                    )
                    available.append(
                        {
                            "id": device_id,
                            "name": device_name,
                            "channels": device_info["max_input_channels"],
                        }
                    )
                else:
                    logger.debug(
                        f"Device {device_id} ('{device_name}'): ✗ Probe failed - Not accessible"
                    )
            except Exception as e:
                logger.debug(f"Error checking device {device_id}: {e}")

    logger.info(f"Found {len(available)} available input device(s)")

    if not available:
        logger.warning("⚠️  No input devices found!")
        logger.warning("   → Check that microphone is connected")
        logger.warning("   → Update audio drivers from manufacturer")
        logger.warning(
            "   → Run 'python debug_audio_devices.py' for detailed diagnostics"
        )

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

    logger.debug(f"System reports {len(devices)} total audio devices")

    # Candidates to probe (after filtering)
    candidates = []

    for i, d in enumerate(devices):
        device_name = d.get("name", "Unknown")
        max_output = d.get("max_output_channels", 0)

        # Skip devices with no output channels
        if max_output <= 0:
            continue

        if _should_skip_device(d, device_name):
            logger.debug(f"Device {i} ('{device_name}'): Filtered out")
            continue

        logger.debug(
            f"Device {i} ('{device_name}'): Queued for probing ({max_output} output channels)"
        )
        candidates.append((i, d))

    logger.info(
        f"Probing {len(candidates)} candidate output devices (filtered from {len(devices)} total)"
    )

    # Probe candidates in parallel for faster startup
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_probe_output_device, device_id): (device_id, device_info)
            for device_id, device_info in candidates
        }

        for future in as_completed(futures):
            device_id, device_info = futures[future]
            try:
                device_name = device_info.get("name", "Unknown")
                if future.result():
                    logger.debug(
                        f"Device {device_id} ('{device_name}'): ✓ Accessible - Added to available list"
                    )
                    available.append(
                        {
                            "id": device_id,
                            "name": device_name,
                            "channels": device_info["max_output_channels"],
                        }
                    )
                else:
                    logger.debug(
                        f"Device {device_id} ('{device_name}'): ✗ Probe failed - Not accessible"
                    )
            except Exception as e:
                logger.debug(f"Error checking device {device_id}: {e}")

    logger.info(f"Found {len(available)} available output device(s)")

    if not available:
        logger.warning("⚠️  No output devices found!")
        logger.warning("   → Check that speakers/headphones are connected")
        logger.warning("   → Update audio drivers from manufacturer")

    return available
