"""
tests/test_midi_output.py — Tests for the driver-free MIDI output stack:

    UdpMidiOutput      — raw MIDI over local UDP socket
    WinmmOutput        — ctypes winmm.dll wrapper (mocked, architecture tested on all OS)
    MidiRouter         — auto-detecting strategy router
    MidiLiveOutput     — thin wrapper that delegates to MidiRouter
"""

import socket
import sys
import threading
import time
import unittest
from unittest.mock import MagicMock, patch, call, PropertyMock

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _free_udp_port() -> int:
    """Bind a socket on port 0, get the OS-assigned port, then release it."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _recv_one(port: int, timeout: float = 1.0) -> bytes:
    """Open a UDP listener, receive one datagram, return its bytes."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.settimeout(timeout)
        s.bind(("127.0.0.1", port))
        data, _ = s.recvfrom(64)
        return data


# ---------------------------------------------------------------------------
# UdpMidiOutput
# ---------------------------------------------------------------------------

class TestUdpMidiOutput:
    """All UDP tests run without any network hardware — purely loopback."""

    def _recv_after(self, port: int, action, timeout: float = 2.0) -> bytes:
        """
        Start a listener thread, execute *action*, return received bytes.
        Uses a threading.Event to ensure the socket is bound before sending.
        """
        received: list[bytes] = []
        ready = threading.Event()

        def listener():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.settimeout(timeout)
                s.bind(("127.0.0.1", port))
                ready.set()
                try:
                    data, _ = s.recvfrom(64)
                    received.append(data)
                except socket.timeout:
                    pass

        t = threading.Thread(target=listener, daemon=True)
        t.start()
        ready.wait(timeout=2.0)
        action()
        t.join(timeout=timeout + 0.5)
        assert received, "No UDP datagram received within timeout"
        return received[0]

    # ------------------------------------------------------------------

    def test_note_on_bytes(self):
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_note_on(60, 100, 1))
        out.close()
        assert data == bytes([0x90, 60, 100])

    def test_note_on_channel_16(self):
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_note_on(48, 80, 16))
        out.close()
        assert data == bytes([0x9F, 48, 80])

    def test_note_off_bytes(self):
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_note_off(60, 1))
        out.close()
        assert data == bytes([0x80, 60, 0])

    def test_control_change_bytes(self):
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_control_change(7, 127, 1))
        out.close()
        assert data == bytes([0xB0, 7, 127])

    def test_pitch_bend_centre(self):
        """Semitones=0.0 → bend value = 8191 (near centre)."""
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_pitch_bend(0.0, 1))
        out.close()
        assert data[0] == 0xE0  # pitch-bend status byte
        lsb, msb = data[1], data[2]
        bend = (msb << 7) | lsb
        # 0 semitones → mid-range (~8191–8192)
        assert 8100 < bend < 8300

    def test_pitch_bend_max(self):
        """Semitones=+2 → bend ≈ 16383."""
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_pitch_bend(2.0, 1))
        out.close()
        lsb, msb = data[1], data[2]
        bend = (msb << 7) | lsb
        assert bend == 16383

    def test_pitch_bend_min(self):
        """Semitones=−2 → bend = 0."""
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        data = self._recv_after(port, lambda: out.send_pitch_bend(-2.0, 1))
        out.close()
        lsb, msb = data[1], data[2]
        bend = (msb << 7) | lsb
        assert bend == 0

    def test_close_without_error(self):
        from src.output.udp_midi_output import UdpMidiOutput
        port = _free_udp_port()
        out = UdpMidiOutput(port=port)
        out.close()  # must not raise

    def test_default_port_constant(self):
        from src.output.udp_midi_output import UDP_DEFAULT_PORT
        assert UDP_DEFAULT_PORT == 21928

    def test_channel_encoding_range(self):
        """Status byte channel nibble must be 0-based (ch1→0x00, ch16→0x0F)."""
        from src.output.udp_midi_output import UdpMidiOutput
        for ch in range(1, 17):
            port = _free_udp_port()
            out = UdpMidiOutput(port=port)
            data = self._recv_after(port, lambda c=ch: out.send_note_on(60, 64, c))
            out.close()
            expected_status = 0x90 | (ch - 1)
            assert data[0] == expected_status, f"channel {ch}: {data[0]:#x} != {expected_status:#x}"


# ---------------------------------------------------------------------------
# WinmmOutput — tested via mocks (works on all platforms)
# ---------------------------------------------------------------------------

class TestWinmmOutputMocked:
    """
    Test WinmmOutput logic by patching winmm.dll calls.
    All tests run on every OS — the ctypes DLL is replaced with MagicMock.
    """

    @pytest.fixture(autouse=True)
    def _import_winmm_mod(self):
        """
        Force-import the module so it lands in sys.modules before any patch()
        call tries to resolve it by dotted name.
        """
        import importlib
        self._winmm_mod = importlib.import_module("src.output.winmm_output")
        yield

    def _ctx(self, winmm_mock, is_windows: bool = True):
        """Return a combined patch context (IS_WINDOWS + _winmm dll mock)."""
        from contextlib import ExitStack
        stack = ExitStack()
        stack.enter_context(
            patch.object(self._winmm_mod, "_IS_WINDOWS", is_windows)
        )
        stack.enter_context(
            patch.object(self._winmm_mod, "_winmm", winmm_mock)
        )
        return stack

    def _make_winmm_mock(self, num_devs: int = 1, open_ret: int = 0):
        """Return a mock that simulates winmm.dll with *num_devs* MIDI devices."""
        import ctypes
        winmm_mock = MagicMock()
        winmm_mock.midiOutGetNumDevs.return_value = num_devs
        winmm_mock.midiOutGetDevCapsW.return_value = 0  # MMSYSERR_NOERROR

        # Patch GetDevCapsW to write a fake name into the struct
        def fake_get_caps(idx, caps_ptr, size):
            from src.output.winmm_output import MIDIOUTCAPSW
            obj = ctypes.cast(caps_ptr, ctypes.POINTER(MIDIOUTCAPSW)).contents
            obj.szPname = f"Fake MIDI Out {idx}"
            return 0
        winmm_mock.midiOutGetDevCapsW.side_effect = fake_get_caps

        winmm_mock.midiOutOpen.return_value = open_ret
        winmm_mock.midiOutShortMsg.return_value = 0
        winmm_mock.midiOutReset.return_value = 0
        winmm_mock.midiOutClose.return_value = 0
        return winmm_mock

    # ------------------------------------------------------------------

    def test_non_windows_raises_os_error(self):
        """WinmmOutput.__init__ must raise OSError if not on Windows."""
        winmm_mock = self._make_winmm_mock(num_devs=0)
        with self._ctx(winmm_mock, is_windows=False):
            from src.output.winmm_output import WinmmOutput
            with pytest.raises(OSError, match="Windows"):
                WinmmOutput()

    def test_no_devices_raises_runtime_error(self):
        """RuntimeError when WinMM reports 0 MIDI output devices."""
        winmm_mock = self._make_winmm_mock(num_devs=0)
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            with pytest.raises(RuntimeError, match="No MIDI output devices"):
                WinmmOutput()

    def test_open_failure_raises_runtime_error(self):
        """RuntimeError when midiOutOpen returns non-zero error code."""
        winmm_mock = self._make_winmm_mock(num_devs=1, open_ret=2)  # 2 = MMSYSERR_BADDEVICEID
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            with pytest.raises(RuntimeError, match="midiOutOpen failed"):
                WinmmOutput(device_index=0)

    def test_send_note_on_byte_packing(self):
        """NoteOn ch1 note60 vel100 → DWORD (100<<16)|(60<<8)|0x90 passed to midiOutShortMsg."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.send_note_on(60, 100, 1)
            # b0=0x90, b1=60, b2=100 → msg = (100<<16)|(60<<8)|0x90
            expected_msg = (100 << 16) | (60 << 8) | 0x90
            actual_msg = winmm_mock.midiOutShortMsg.call_args[0][1].value
            assert actual_msg == expected_msg

    def test_send_note_off_byte_packing(self):
        """NoteOff ch1 note60 → DWORD (0<<16)|(60<<8)|0x80."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.send_note_off(60, 1)
            expected_msg = (0 << 16) | (60 << 8) | 0x80
            actual_msg = winmm_mock.midiOutShortMsg.call_args[0][1].value
            assert actual_msg == expected_msg

    def test_send_control_change_byte_packing(self):
        """CC ch1 cc=7 val=127 → DWORD (127<<16)|(7<<8)|0xB0."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.send_control_change(7, 127, 1)
            expected_msg = (127 << 16) | (7 << 8) | 0xB0
            actual_msg = winmm_mock.midiOutShortMsg.call_args[0][1].value
            assert actual_msg == expected_msg

    def test_send_channel_16(self):
        """Channel 16 → status nibble 0x0F → NoteOn = 0x9F."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.send_note_on(0, 0, 16)
            import ctypes
            sent_msg = winmm_mock.midiOutShortMsg.call_args[0][1].value
            assert (sent_msg & 0xFF) == 0x9F

    def test_close_calls_winmm_close(self):
        """close() must call midiOutReset and midiOutClose."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.close()
            winmm_mock.midiOutReset.assert_called_once()
            winmm_mock.midiOutClose.assert_called_once()

    def test_list_devices_non_windows(self):
        """list_devices() returns [] on non-Windows."""
        winmm_mock = self._make_winmm_mock(num_devs=0)
        with self._ctx(winmm_mock, is_windows=False):
            from src.output.winmm_output import list_winmm_output_devices
            assert list_winmm_output_devices() == []

    def test_list_devices_returns_dicts(self):
        """list_devices() returns list of dicts with 'index' and 'name'."""
        winmm_mock = self._make_winmm_mock(num_devs=2)
        with self._ctx(winmm_mock):
            from src.output.winmm_output import list_winmm_output_devices
            devices = list_winmm_output_devices()
            assert len(devices) == 2
            for d in devices:
                assert "index" in d
                assert "name" in d

    def test_pitch_bend_centre_packing(self):
        """Pitch bend 0.0 → centre value, encoded correctly."""
        winmm_mock = self._make_winmm_mock()
        with self._ctx(winmm_mock):
            from src.output.winmm_output import WinmmOutput
            out = WinmmOutput(device_index=0)
            out.send_pitch_bend(0.0, 1)
            import ctypes
            sent_msg = winmm_mock.midiOutShortMsg.call_args[0][1].value
            status = sent_msg & 0xFF
            lsb = (sent_msg >> 8) & 0x7F
            msb = (sent_msg >> 16) & 0x7F
            bend = (msb << 7) | lsb
            assert status == 0xE0
            assert 8100 < bend < 8300


# ---------------------------------------------------------------------------
# MidiRouter
# ---------------------------------------------------------------------------

class TestMidiRouter:
    """Router is tested by forcing the UDP strategy, which needs no OS MIDI driver."""

    def _udp_router(self, port: int):
        from src.output.midi_router import MidiRouter, STRATEGY_UDP
        return MidiRouter(preferred_strategy=STRATEGY_UDP, udp_port=port)

    # ------------------------------------------------------------------

    def test_forced_udp_strategy_activates(self):
        from src.output.midi_router import STRATEGY_UDP
        port = _free_udp_port()
        router = self._udp_router(port)
        assert router.active_strategy == STRATEGY_UDP
        router.close()

    def test_invalid_strategy_raises_value_error(self):
        from src.output.midi_router import MidiRouter
        with pytest.raises(ValueError, match="Unknown strategy"):
            MidiRouter(preferred_strategy="nonexistent_strategy")

    def test_all_strategies_fail_raises_runtime_error(self):
        """When every strategy raises, RuntimeError must propagate."""
        from src.output.midi_router import MidiRouter
        # Force the UDP backend to fail so the router has nothing left
        with patch("src.output.udp_midi_output.socket.socket", side_effect=OSError("blocked")):
            with pytest.raises(RuntimeError):
                MidiRouter(preferred_strategy="udp")

    def test_note_on_delegated(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        mock_backend = MagicMock()
        router._backend = mock_backend
        router.send_note_on(60, 100, 1)
        mock_backend.send_note_on.assert_called_once_with(60, 100, 1)
        router.close()

    def test_note_off_delegated(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        mock_backend = MagicMock()
        router._backend = mock_backend
        router.send_note_off(60, 2)
        mock_backend.send_note_off.assert_called_once_with(60, 2)
        router.close()

    def test_control_change_delegated(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        mock_backend = MagicMock()
        router._backend = mock_backend
        router.send_control_change(1, 64, 1)
        mock_backend.send_control_change.assert_called_once_with(1, 64, 1)
        router.close()

    def test_pitch_bend_delegated(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        mock_backend = MagicMock()
        router._backend = mock_backend
        router.send_pitch_bend(0.5, 1)
        mock_backend.send_pitch_bend.assert_called_once_with(0.5, 1)
        router.close()

    def test_close_delegates_to_backend(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        mock_backend = MagicMock()
        router._backend = mock_backend
        router.close()
        mock_backend.close.assert_called_once()

    def test_close_clears_backend(self):
        port = _free_udp_port()
        router = self._udp_router(port)
        router.close()
        assert router._backend is None

    def test_no_crash_when_no_backend_send(self):
        """Sending on a closed router must not raise."""
        port = _free_udp_port()
        router = self._udp_router(port)
        router._backend = None
        router.send_note_on(60, 100)   # must not raise
        router.send_note_off(60)
        router.send_control_change(7, 0)
        router.send_pitch_bend(0.0)

    def test_available_winmm_devices_non_windows(self):
        import importlib
        winmm_mod = importlib.import_module("src.output.winmm_output")
        with patch.object(winmm_mod, "_IS_WINDOWS", False):
            from src.output.midi_router import MidiRouter
            assert MidiRouter.available_winmm_devices() == []

    def test_windows_strategy_order(self):
        """On Windows the candidate list starts with WinMM, then UDP."""
        import src.output.midi_router as router_mod
        from src.output.midi_router import MidiRouter, STRATEGY_WINMM, STRATEGY_UDP
        router_obj = object.__new__(MidiRouter)
        with patch.object(router_mod.sys, "platform", "win32"):
            candidates = router_obj._build_candidate_list(
                None, -1, "VoiceToMIDI", -1, "127.0.0.1", 21928
            )
        names = [n for n, _ in candidates]
        assert names == [STRATEGY_WINMM, STRATEGY_UDP]

    def test_non_windows_strategy_order(self):
        """On macOS/Linux the candidate list starts with rtmidi, then UDP."""
        import src.output.midi_router as router_mod
        from src.output.midi_router import MidiRouter, STRATEGY_RTMIDI, STRATEGY_UDP
        router_obj = object.__new__(MidiRouter)
        with patch.object(router_mod.sys, "platform", "linux"):
            candidates = router_obj._build_candidate_list(
                None, -1, "VoiceToMIDI", -1, "127.0.0.1", 21928
            )
        names = [n for n, _ in candidates]
        assert names == [STRATEGY_RTMIDI, STRATEGY_UDP]

    def test_router_fallback_to_udp_when_winmm_fails(self):
        """When WinMM raises, router should fall through to UDP."""
        import src.output.midi_router as router_mod
        from src.output.midi_router import MidiRouter, STRATEGY_UDP
        port = _free_udp_port()

        def bad_winmm():
            raise RuntimeError("no MIDI devices")

        with patch.object(router_mod.sys, "platform", "win32"), \
             patch.object(MidiRouter, "_build_candidate_list") as mock_cl:
            from src.output.udp_midi_output import UdpMidiOutput
            mock_cl.return_value = [
                ("winmm", bad_winmm),
                (STRATEGY_UDP, lambda: UdpMidiOutput(port=port)),
            ]
            router = MidiRouter()
            assert router.active_strategy == STRATEGY_UDP
            router.close()


# ---------------------------------------------------------------------------
# MidiLiveOutput (end-to-end via forced UDP)
# ---------------------------------------------------------------------------

class TestMidiLiveOutput:
    """
    MidiLiveOutput is tested end-to-end by forcing the UDP strategy so no
    MIDI hardware or driver is required.
    """

    def _live_output(self, port: int):
        from src.output.midi_output import MidiLiveOutput
        from src.output.midi_router import STRATEGY_UDP
        return MidiLiveOutput(preferred_strategy=STRATEGY_UDP, udp_port=port)

    def _recv_after(self, port: int, action, timeout: float = 2.0) -> bytes:
        received: list[bytes] = []
        ready = threading.Event()

        def listener():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.settimeout(timeout)
                s.bind(("127.0.0.1", port))
                ready.set()
                try:
                    data, _ = s.recvfrom(64)
                    received.append(data)
                except socket.timeout:
                    pass

        t = threading.Thread(target=listener, daemon=True)
        t.start()
        ready.wait(timeout=2.0)
        action()
        t.join(timeout=timeout + 0.5)
        assert received, "No UDP datagram received within timeout"
        return received[0]

    # ------------------------------------------------------------------

    def test_active_strategy_is_udp(self):
        from src.output.midi_router import STRATEGY_UDP
        port = _free_udp_port()
        out = self._live_output(port)
        assert out.active_strategy == STRATEGY_UDP
        out.close()

    def test_send_note_on_reaches_udp(self):
        port = _free_udp_port()
        out = self._live_output(port)
        data = self._recv_after(port, lambda: out.send_note_on(69, 90, 1))
        out.close()
        assert data == bytes([0x90, 69, 90])

    def test_send_note_off_reaches_udp(self):
        port = _free_udp_port()
        out = self._live_output(port)
        data = self._recv_after(port, lambda: out.send_note_off(69, 1))
        out.close()
        assert data == bytes([0x80, 69, 0])

    def test_send_control_change_reaches_udp(self):
        port = _free_udp_port()
        out = self._live_output(port)
        data = self._recv_after(port, lambda: out.send_control_change(64, 127, 1))
        out.close()
        assert data == bytes([0xB0, 64, 127])

    def test_close_multiple_times_no_raise(self):
        port = _free_udp_port()
        out = self._live_output(port)
        out.close()
        out.close()  # second close must not raise


# ---------------------------------------------------------------------------
# MIDI byte encoding — standalone unit tests (no I/O)
# ---------------------------------------------------------------------------

class TestMidiByteEncoding:
    """
    Verify the pitch-bend encoding formula used by all backends.
    These tests drive the math directly without any sockets.
    """

    def _bend_value(self, semitones: float) -> int:
        return int(((semitones / 2.0) + 1.0) / 2.0 * 16383)

    def test_centre_semitones(self):
        assert 8100 < self._bend_value(0.0) < 8300

    def test_max_semitones(self):
        assert self._bend_value(2.0) == 16383

    def test_min_semitones(self):
        assert self._bend_value(-2.0) == 0

    def test_lsb_msb_split(self):
        bend = self._bend_value(1.0)
        lsb = bend & 0x7F
        msb = (bend >> 7) & 0x7F
        reconstructed = (msb << 7) | lsb
        assert reconstructed == bend

    def test_channel_status_bytes(self):
        for ch in range(1, 17):
            assert (0x90 | (ch - 1)) == (0x90 + ch - 1)
            assert (0x80 | (ch - 1)) == (0x80 + ch - 1)
            assert (0xB0 | (ch - 1)) == (0xB0 + ch - 1)
            assert (0xE0 | (ch - 1)) == (0xE0 + ch - 1)
