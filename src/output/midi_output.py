"""
midi_output.py — Live MIDI output using the MidiRouter.

MidiLiveOutput is kept for backward compatibility; it now delegates
entirely to MidiRouter which handles strategy selection automatically
(WinMM on Windows, rtmidi virtual port on macOS/Linux, UDP bridge as
a universal fallback).
"""

from .midi_router import MidiRouter
from .base_output import BaseOutput


class MidiLiveOutput(BaseOutput):
    """
    Live MIDI output — driver-free on all platforms.

    Internally uses ``MidiRouter`` to select the best available MIDI
    backend automatically:
      - Windows  : WinMM direct output → UDP bridge fallback
      - macOS/Linux : rtmidi virtual port → UDP bridge fallback

    Parameters
    ----------
    port_name : str
        Friendly name for the virtual MIDI port (used on macOS/Linux and
        as the name advertised by the UDP bridge).
    winmm_device_index : int
        WinMM device index (Windows only).  -1 = first available device.
    rtmidi_port_index : int
        Index of an existing rtmidi output port (macOS/Linux).  -1 = create
        a new virtual port named ``port_name``.
    preferred_strategy : str | None
        Force a specific routing strategy.  ``None`` = automatic.
    """

    def __init__(
        self,
        port_name: str = "VoiceToMIDI",
        winmm_device_index: int = -1,
        rtmidi_port_index: int = -1,
        preferred_strategy: str | None = None,
        udp_port: int = 21928,
    ):
        self.port_name = port_name
        self._router = MidiRouter(
            preferred_strategy=preferred_strategy,
            winmm_device_index=winmm_device_index,
            rtmidi_port_name=port_name,
            rtmidi_port_index=rtmidi_port_index,
            udp_port=udp_port,
        )

    # ------------------------------------------------------------------

    @property
    def active_strategy(self) -> str:
        return self._router.active_strategy

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        self._router.send_note_on(note, velocity, channel)

    def send_note_off(self, note: int, channel: int = 1) -> None:
        self._router.send_note_off(note, channel)

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        self._router.send_control_change(cc, value, channel)

    def send_pitch_bend(self, semitones: float, channel: int = 1) -> None:
        self._router.send_pitch_bend(semitones, channel)

    def close(self) -> None:
        self._router.close()
