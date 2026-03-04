"""
midi_router.py — Smart MIDI output routing with automatic fallback chain.

Strategy priority (highest → lowest):
  1. rtmidi virtual port  (macOS / Linux — natively supported)
  2. WinMM direct output  (Windows — sends to any installed MIDI device)
  3. UDP MIDI bridge      (all platforms — pairs with tools/midi_bridge.py)

On Windows, strategy 1 is skipped because Windows does not support
user-space virtual MIDI ports without a kernel driver.

The router exposes the same ``BaseOutput`` API so the rest of the
application never needs to know which strategy is active.
"""

import sys
from loguru import logger
from .base_output import BaseOutput

# ---------------------------------------------------------------------------
# Strategy names
# ---------------------------------------------------------------------------

STRATEGY_RTMIDI  = "rtmidi_virtual"
STRATEGY_WINMM   = "winmm"
STRATEGY_UDP     = "udp"


class MidiRouter(BaseOutput):
    """
    Auto-detecting MIDI output router.

    Parameters
    ----------
    preferred_strategy : str | None
        Force a specific strategy.  ``None`` = automatic.
    winmm_device_index : int
        WinMM device index.  ``-1`` = auto-select first available device.
    rtmidi_port_name : str
        Name for the rtmidi virtual port (macOS / Linux).
    rtmidi_port_index : int
        Index of an *existing* rtmidi output port to open (macOS / Linux).
        ``-1`` = create a new virtual port named ``rtmidi_port_name``.
    udp_host : str
        UDP bridge host address.
    udp_port : int
        UDP bridge port number.
    """

    def __init__(
        self,
        preferred_strategy: str | None = None,
        winmm_device_index: int = -1,
        rtmidi_port_name: str = "VoiceToMIDI",
        rtmidi_port_index: int = -1,
        udp_host: str = "127.0.0.1",
        udp_port: int = 21928,
    ):
        self._backend: BaseOutput | None = None
        self._strategy: str = ""

        candidates = self._build_candidate_list(
            preferred_strategy,
            winmm_device_index,
            rtmidi_port_name,
            rtmidi_port_index,
            udp_host,
            udp_port,
        )

        for name, factory in candidates:
            try:
                backend = factory()
                self._backend = backend
                self._strategy = name
                logger.info(f"MidiRouter: active strategy = '{name}'")
                return
            except Exception as exc:
                logger.debug(f"MidiRouter: strategy '{name}' unavailable — {exc}")

        raise RuntimeError(
            "MidiRouter: no MIDI output strategy could be initialised.\n"
            "  • On Windows: connect a MIDI device OR run tools/midi_bridge.py\n"
            "  • On macOS/Linux: python-rtmidi virtual port should work automatically"
        )

    # ------------------------------------------------------------------
    # Internal: build ordered list of (name, factory) pairs
    # ------------------------------------------------------------------

    def _build_candidate_list(
        self,
        preferred: str | None,
        winmm_device_index: int,
        rtmidi_port_name: str,
        rtmidi_port_index: int,
        udp_host: str,
        udp_port: int,
    ) -> list[tuple[str, "Callable"]]:
        from .udp_midi_output import UdpMidiOutput

        def make_rtmidi():
            import rtmidi
            out = rtmidi.MidiOut()
            if rtmidi_port_index >= 0:
                out.open_port(rtmidi_port_index)
            else:
                out.open_virtual_port(rtmidi_port_name)
            # Wrap in a thin adapter so it matches BaseOutput
            return _RtmidiAdapter(out)

        def make_winmm():
            from .winmm_output import WinmmOutput
            return WinmmOutput(device_index=winmm_device_index)

        def make_udp():
            return UdpMidiOutput(host=udp_host, port=udp_port)

        all_strategies: dict[str, "Callable"] = {
            STRATEGY_RTMIDI: make_rtmidi,
            STRATEGY_WINMM:  make_winmm,
            STRATEGY_UDP:    make_udp,
        }

        if preferred:
            if preferred not in all_strategies:
                raise ValueError(
                    f"Unknown strategy '{preferred}'. "
                    f"Valid: {list(all_strategies)}"
                )
            return [(preferred, all_strategies[preferred])]

        # Default order depends on OS
        if sys.platform == "win32":
            order = [STRATEGY_WINMM, STRATEGY_UDP]
        else:
            order = [STRATEGY_RTMIDI, STRATEGY_UDP]

        return [(n, all_strategies[n]) for n in order]

    # ------------------------------------------------------------------
    # BaseOutput API — delegated to active backend
    # ------------------------------------------------------------------

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        if self._backend:
            self._backend.send_note_on(note, velocity, channel)

    def send_note_off(self, note: int, channel: int = 1) -> None:
        if self._backend:
            self._backend.send_note_off(note, channel)

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        if self._backend:
            self._backend.send_control_change(cc, value, channel)

    def send_pitch_bend(self, semitones: float, channel: int = 1) -> None:
        if self._backend:
            self._backend.send_pitch_bend(semitones, channel)

    def close(self) -> None:
        if self._backend:
            self._backend.close()
        self._backend = None

    # ------------------------------------------------------------------
    # Extra helpers
    # ------------------------------------------------------------------

    @property
    def active_strategy(self) -> str:
        return self._strategy

    @staticmethod
    def available_winmm_devices() -> list[dict]:
        """Return WinMM MIDI output device list (Windows only)."""
        try:
            from .winmm_output import list_winmm_output_devices
            return list_winmm_output_devices()
        except Exception:
            return []


# ---------------------------------------------------------------------------
# Thin adapter: wrap rtmidi.MidiOut to match BaseOutput
# ---------------------------------------------------------------------------

class _RtmidiAdapter(BaseOutput):
    def __init__(self, midi_out):
        self._out = midi_out

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        self._out.send_message([0x90 | (channel - 1), int(note), int(velocity)])

    def send_note_off(self, note: int, channel: int = 1) -> None:
        self._out.send_message([0x80 | (channel - 1), int(note), 0])

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        self._out.send_message([0xB0 | (channel - 1), int(cc), int(value)])

    def send_pitch_bend(self, semitones: float, channel: int = 1) -> None:
        bend = int(((semitones / 2.0) + 1.0) / 2.0 * 16383)
        lsb = bend & 0x7F
        msb = (bend >> 7) & 0x7F
        self._out.send_message([0xE0 | (channel - 1), lsb, msb])

    def close(self) -> None:
        del self._out
