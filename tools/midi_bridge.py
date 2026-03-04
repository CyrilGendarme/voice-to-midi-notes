"""
tools/midi_bridge.py — UDP-to-MIDI bridge (loopMIDI replacement).

Run this script once before starting VoiceToMIDI.  It listens for raw MIDI
bytes sent from ``UdpMidiOutput`` and forwards them to a real MIDI output
port that your DAW (Ableton Live, FL Studio, Reaper, etc.) can subscribe to.

This approach requires NO kernel driver, NO additional installer, and
supports Windows 10/11, macOS, and Linux equally.

How it works
------------
1. The main application (if it cannot open a native virtual port)
   uses ``UdpMidiOutput`` to broadcast MIDI bytes on localhost:21928.
2. This bridge reads those datagrams and calls ``rtmidi`` to push them
   into a real MIDI port named "VoiceToMIDI".
3. Open your DAW and select "VoiceToMIDI" as a MIDI input device.

Usage
-----
    python tools/midi_bridge.py [OPTIONS]

Options
-------
    --port-name NAME     Name of the virtual MIDI port created (default: VoiceToMIDI)
    --udp-port PORT      UDP port to listen on (default: 21928)
    --list               List available MIDI output devices and exit

Requirements
------------
    pip install python-rtmidi   (already in requirements.txt)
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import time

try:
    import rtmidi
except ImportError:
    sys.exit(
        "[midi_bridge] python-rtmidi is not installed.\n"
        "  Run: pip install python-rtmidi"
    )

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_PORT_NAME = "VoiceToMIDI"
DEFAULT_UDP_PORT  = 21928
BUFFER_SIZE       = 64   # MIDI short messages are at most 3 bytes
RECV_TIMEOUT      = 1.0  # seconds — allows clean Ctrl-C handling


# ---------------------------------------------------------------------------
# Bridge logic
# ---------------------------------------------------------------------------

class MidiBridge:
    """
    Listens on a UDP socket and forwards received MIDI bytes to an rtmidi
    virtual output port.
    """

    def __init__(self, port_name: str, udp_port: int):
        self._port_name = port_name
        self._udp_port  = udp_port
        self._running   = False

        # Open rtmidi virtual output port
        self._midi_out = rtmidi.MidiOut()
        try:
            self._midi_out.open_virtual_port(port_name)
            print(f"[midi_bridge] Virtual MIDI port '{port_name}' created.")
        except Exception:
            # Fallback: open first available hardware/software port
            available = self._midi_out.get_ports()
            if not available:
                sys.exit(
                    "[midi_bridge] No MIDI output ports found and virtual "
                    "port creation failed.\n"
                    "  Connect a MIDI device or install a virtual MIDI driver."
                )
            print(
                "[midi_bridge] Virtual port not supported on this system; "
                f"forwarding to '{available[0]}' instead."
            )
            self._midi_out.open_port(0)

        # Open UDP socket
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", udp_port))
        self._sock.settimeout(RECV_TIMEOUT)
        print(f"[midi_bridge] Listening on UDP 127.0.0.1:{udp_port} ...")

    def run(self) -> None:
        """Blocking receive loop — press Ctrl-C to stop."""
        self._running = True
        messages_forwarded = 0
        try:
            while self._running:
                try:
                    data, _ = self._sock.recvfrom(BUFFER_SIZE)
                    if data:
                        self._midi_out.send_message(list(data))
                        messages_forwarded += 1
                        if messages_forwarded % 100 == 0:
                            print(
                                f"[midi_bridge] {messages_forwarded} MIDI messages forwarded.",
                                end="\r",
                            )
                except socket.timeout:
                    pass  # expected — keeps loop interruptible
        except KeyboardInterrupt:
            print(f"\n[midi_bridge] Stopped. {messages_forwarded} messages forwarded.")
        finally:
            self._close()

    def _close(self) -> None:
        self._running = False
        self._sock.close()
        del self._midi_out


# ---------------------------------------------------------------------------
# CLI entry-point
# ---------------------------------------------------------------------------

def _list_ports() -> None:
    out = rtmidi.MidiOut()
    ports = out.get_ports()
    if ports:
        print("Available MIDI output ports:")
        for i, name in enumerate(ports):
            print(f"  [{i}] {name}")
    else:
        print("No MIDI output ports found.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Voice-to-MIDI UDP bridge — forwards UDP MIDI data into a real MIDI port."
    )
    parser.add_argument(
        "--port-name",
        default=DEFAULT_PORT_NAME,
        help=f"Virtual MIDI port name (default: {DEFAULT_PORT_NAME})",
    )
    parser.add_argument(
        "--udp-port",
        type=int,
        default=DEFAULT_UDP_PORT,
        help=f"UDP port to listen on (default: {DEFAULT_UDP_PORT})",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available MIDI output ports and exit",
    )

    args = parser.parse_args()

    if args.list:
        _list_ports()
        return

    print("=" * 56)
    print("  Voice-to-MIDI Bridge  (loopMIDI-free replacement)")
    print("=" * 56)
    print(f"  MIDI port : {args.port_name}")
    print(f"  UDP port  : {args.udp_port}")
    print("  Press Ctrl-C to stop.\n")

    bridge = MidiBridge(port_name=args.port_name, udp_port=args.udp_port)
    bridge.run()


if __name__ == "__main__":
    main()
