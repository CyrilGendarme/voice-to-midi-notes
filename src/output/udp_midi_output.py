"""
udp_midi_output.py — Broadcast raw MIDI bytes over a local UDP socket.

Works on every OS.  It is paired with tools/midi_bridge.py, a small
companion script that reads from this socket and forwards the bytes to a
real MIDI output port.

Usage
-----
    out = UdpMidiOutput()          # sends to localhost:21928
    out.send_note_on(60, 100, 1)

The port number 21928 is arbitrary but registered in
tools/midi_bridge.py and in config/settings.py.
"""

import socket
from loguru import logger
from .base_output import BaseOutput

UDP_DEFAULT_HOST = "127.0.0.1"
UDP_DEFAULT_PORT = 21928


class UdpMidiOutput(BaseOutput):
    """
    Sends raw 2- or 3-byte MIDI messages as UDP datagrams to a local port.

    Completely driver-free.  Combine with ``tools/midi_bridge.py`` to get
    a real MIDI port that DAWs can subscribe to.

    Parameters
    ----------
    host : str
        Destination host (almost always ``127.0.0.1``).
    port : int
        Destination UDP port.
    """

    def __init__(
        self,
        host: str = UDP_DEFAULT_HOST,
        port: int = UDP_DEFAULT_PORT,
    ):
        self._host = host
        self._port = port
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        logger.info(f"UDP MIDI output → {host}:{port}")

    # ------------------------------------------------------------------
    # Internal send
    # ------------------------------------------------------------------

    def _send(self, *bytes_: int) -> None:
        try:
            self._sock.sendto(bytes(bytes_), (self._host, self._port))
        except OSError as exc:
            logger.warning(f"UDP MIDI send failed: {exc}")

    # ------------------------------------------------------------------
    # BaseOutput API
    # ------------------------------------------------------------------

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        self._send(0x90 | (channel - 1), int(note), int(velocity))

    def send_note_off(self, note: int, channel: int = 1) -> None:
        self._send(0x80 | (channel - 1), int(note), 0)

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        self._send(0xB0 | (channel - 1), int(cc), int(value))

    def send_pitch_bend(self, semitones: float, channel: int = 1) -> None:
        bend = int(((semitones / 2.0) + 1.0) / 2.0 * 16383)
        lsb = bend & 0x7F
        msb = (bend >> 7) & 0x7F
        self._send(0xE0 | (channel - 1), lsb, msb)

    def close(self) -> None:
        self._sock.close()
        logger.info("UDP MIDI output closed.")
