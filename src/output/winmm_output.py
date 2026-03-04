"""
winmm_output.py — Direct WinMM MIDI output via ctypes (Windows only).

Uses winmm.dll to enumerate and write to any installed MIDI output device
(hardware synths, USB MIDI interfaces, DAW built-in ports, etc.)
without requiring any loopback driver or additional software.

This covers the "send to hardware / existing software port" use-case.
"""

import sys
import ctypes
import ctypes.wintypes as wintypes
from ctypes import byref, create_unicode_buffer
from loguru import logger
from .base_output import BaseOutput

# ---------------------------------------------------------------------------
# Platform guard
# ---------------------------------------------------------------------------

_IS_WINDOWS = sys.platform == "win32"

if _IS_WINDOWS:
    _winmm = ctypes.windll.winmm  # type: ignore[attr-defined]
else:
    _winmm = None


# ---------------------------------------------------------------------------
# WinMM constants & structures
# ---------------------------------------------------------------------------

MMSYSERR_NOERROR = 0
MAXPNAMELEN = 32


class MIDIOUTCAPSW(ctypes.Structure):
    _fields_ = [
        ("wMid",           wintypes.WORD),
        ("wPid",           wintypes.WORD),
        ("vDriverVersion", wintypes.UINT),
        ("szPname",        ctypes.c_wchar * MAXPNAMELEN),
        ("wTechnology",    wintypes.WORD),
        ("wVoices",        wintypes.WORD),
        ("wNotes",         wintypes.WORD),
        ("wChannelMask",   wintypes.WORD),
        ("dwSupport",      wintypes.DWORD),
    ]


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def list_winmm_output_devices() -> list[dict]:
    """Return all MIDI output devices reported by WinMM."""
    if not _IS_WINDOWS:
        return []
    n = _winmm.midiOutGetNumDevs()
    devices = []
    for i in range(n):
        caps = MIDIOUTCAPSW()
        ret = _winmm.midiOutGetDevCapsW(
            ctypes.c_uint(i), byref(caps), ctypes.sizeof(caps)
        )
        if ret == MMSYSERR_NOERROR:
            devices.append({"index": i, "name": caps.szPname})
    return devices


# ---------------------------------------------------------------------------
# Output class
# ---------------------------------------------------------------------------

class WinmmOutput(BaseOutput):
    """
    MIDI output directly through the Windows Multimedia API (winmm.dll).

    No external driver needed.  The user selects any installed MIDI output
    port (hardware synthesizer, USB MIDI interface, existing software port,
    Microsoft GS Wavetable Synth, etc.)

    Parameters
    ----------
    device_index : int
        WinMM device index (0-based).  -1 = auto-select first available port.
    """

    def __init__(self, device_index: int = -1):
        if not _IS_WINDOWS:
            raise OSError("WinmmOutput is only supported on Windows.")

        self._handle = wintypes.HANDLE(0)
        self._device_index = device_index
        self._is_open = False

        devices = list_winmm_output_devices()
        if not devices:
            raise RuntimeError("No MIDI output devices found via WinMM.")

        if device_index < 0:
            device_index = devices[0]["index"]
            logger.info(f"WinMM: auto-selected device [{device_index}] '{devices[0]['name']}'")

        device_name = next(
            (d["name"] for d in devices if d["index"] == device_index), "unknown"
        )
        ret = _winmm.midiOutOpen(
            byref(self._handle),
            ctypes.c_uint(device_index),
            0, 0, 0  # no callback
        )
        if ret != MMSYSERR_NOERROR:
            raise RuntimeError(
                f"midiOutOpen failed for device [{device_index}] "
                f"'{device_name}' — WinMM error code {ret}"
            )
        self._is_open = True
        logger.info(f"WinMM MIDI output opened: [{device_index}] '{device_name}'")

    # ------------------------------------------------------------------
    # Internal send
    # ------------------------------------------------------------------

    def _send_short(self, b0: int, b1: int, b2: int) -> None:
        """Pack three bytes into a DWORD and send via midiOutShortMsg."""
        msg = (b2 << 16) | (b1 << 8) | b0
        ret = _winmm.midiOutShortMsg(self._handle, ctypes.c_ulong(msg))
        if ret != MMSYSERR_NOERROR:
            logger.warning(f"midiOutShortMsg error: {ret}")

    # ------------------------------------------------------------------
    # BaseOutput API
    # ------------------------------------------------------------------

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        self._send_short(0x90 | (channel - 1), int(note), int(velocity))

    def send_note_off(self, note: int, channel: int = 1) -> None:
        self._send_short(0x80 | (channel - 1), int(note), 0)

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        self._send_short(0xB0 | (channel - 1), int(cc), int(value))

    def send_pitch_bend(self, semitones: float, channel: int = 1) -> None:
        bend = int(((semitones / 2.0) + 1.0) / 2.0 * 16383)
        lsb = bend & 0x7F
        msb = (bend >> 7) & 0x7F
        self._send_short(0xE0 | (channel - 1), lsb, msb)

    def close(self) -> None:
        if self._is_open:
            _winmm.midiOutReset(self._handle)
            _winmm.midiOutClose(self._handle)
            self._is_open = False
            self._handle = wintypes.HANDLE(0)
            logger.info("WinMM MIDI output closed.")

    # ------------------------------------------------------------------

    @staticmethod
    def list_devices() -> list[dict]:
        return list_winmm_output_devices()
