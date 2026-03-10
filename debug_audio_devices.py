#!/usr/bin/env python3
"""Device detection diagnostics script - shows all available audio devices and their status."""

import sounddevice as sd
from loguru import logger
import sys

# Configure logger for detailed output
logger.remove()  # Remove default handler
logger.add(sys.stderr, level="DEBUG", format="<level>{level: <8}</level> | {message}")


def diagnose_devices():
    """Run comprehensive device diagnostics."""
    print("\n" + "=" * 70)
    print("VoiceToMIDI Audio Device Diagnostics")
    print("=" * 70 + "\n")

    devices = sd.query_devices()
    total_devices = len(devices)
    print(f"Total audio devices found: {total_devices}\n")

    # Group devices
    input_devices = []
    output_devices = []
    input_output_devices = []

    for i, d in enumerate(devices):
        input_ch = d.get("max_input_channels", 0)
        output_ch = d.get("max_output_channels", 0)
        name = d.get("name", "Unknown")

        if input_ch > 0 and output_ch > 0:
            input_output_devices.append((i, d, name))
        elif input_ch > 0:
            input_devices.append((i, d, name))
        elif output_ch > 0:
            output_devices.append((i, d, name))

    # Display input devices
    print("INPUT DEVICES (Microphones):")
    print("-" * 70)
    if input_devices:
        for device_id, device_info, name in input_devices:
            channels = device_info.get("max_input_channels", 0)
            print(f"  ID {device_id:2d}: {name}")
            print(f"           Channels: {channels}, Default SR: {device_info.get('default_samplerate', 'Unknown')}")

            # Try to probe this device
            try:
                with sd.InputStream(device=device_id, channels=1, samplerate=44100):
                    print(f"           Status: ✓ ACCESSIBLE (can open stream)")
            except Exception as e:
                print(f"           Status: ✗ FAILED TO OPEN ({type(e).__name__}: {str(e)[:50]})")
            print()
    else:
        print("  (None found - check if microphone is plugged in)\n")

    # Display input/output devices
    if input_output_devices:
        print("INPUT/OUTPUT DEVICES:")
        print("-" * 70)
        for device_id, device_info, name in input_output_devices:
            in_ch = device_info.get("max_input_channels", 0)
            out_ch = device_info.get("max_output_channels", 0)
            print(f"  ID {device_id:2d}: {name}")
            print(f"           Input: {in_ch}ch, Output: {out_ch}ch, Default SR: {device_info.get('default_samplerate', 'Unknown')}")

            # Try to probe this device as input
            try:
                with sd.InputStream(device=device_id, channels=1, samplerate=44100):
                    print(f"           Input Status: ✓ ACCESSIBLE")
            except Exception as e:
                print(f"           Input Status: ✗ FAILED ({type(e).__name__})")
            print()

    # Display output devices
    if output_devices:
        print("OUTPUT DEVICES (Speakers):")
        print("-" * 70)
        for device_id, device_info, name in output_devices:
            channels = device_info.get("max_output_channels", 0)
            print(f"  ID {device_id:2d}: {name}")
            print(f"           Channels: {channels}, Default SR: {device_info.get('default_samplerate', 'Unknown')}\n")

    # Show device filters
    print("\n" + "=" * 70)
    print("Device Filtering Status")
    print("=" * 70)

    from src.input.device_probe import SKIP_DEVICE_PATTERNS, INCLUDE_DEVICE_PATTERNS

    print(f"\nSkip patterns ({len(SKIP_DEVICE_PATTERNS)}):")
    for pattern in SKIP_DEVICE_PATTERNS:
        print(f"  - {pattern}")

    print(f"\nInclude patterns ({len(INCLUDE_DEVICE_PATTERNS)}):")
    for pattern in INCLUDE_DEVICE_PATTERNS:
        print(f"  - {pattern}")

    # Check which input devices would be filtered
    print("\n" + "-" * 70)
    print("Filtering Preview:")
    print("-" * 70)

    for device_id, device_info, name in input_devices:
        # Check skip patterns
        skip_match = None
        for pattern in SKIP_DEVICE_PATTERNS:
            if pattern.lower() in name.lower():
                skip_match = pattern
                break

        include_match = None
        for pattern in INCLUDE_DEVICE_PATTERNS:
            if pattern.lower() in name.lower():
                include_match = pattern
                break

        status = "KEEP"
        reason = ""
        if skip_match:
            status = "SKIP"
            reason = f"matches skip pattern '{skip_match}'"
        if include_match:
            status = "KEEP"
            reason = f"matches include pattern '{include_match}'"

        print(f"  Device {device_id} ({name}): {status} ({reason})")

    print("\n" + "=" * 70)
    print("Recommendation:")
    print("=" * 70)

    if not input_devices and not input_output_devices:
        print("⚠️  WARNING: No input devices found!")
        print("   • Check if microphone is connected")
        print("   • Check audio drivers are installed")
        print("   • Try running: python -m sounddevice")
    elif len(input_devices) + len(input_output_devices) > 0:
        print("✓ Input devices available")
        print("  If your microphone is not showing as accessible:")
        print("   1. Try connecting/reconnecting the microphone")
        print("   2. Update audio drivers")
        print("   3. Check Windows Sound Settings (search 'Sound settings')")
        print("   4. Report the device names above for help")

    print("\n")


if __name__ == "__main__":
    try:
        diagnose_devices()
    except Exception as e:
        logger.exception(f"Diagnostics failed: {e}")
        sys.exit(1)
