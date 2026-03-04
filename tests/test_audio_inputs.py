import numpy as np
import pytest
import threading
import time
from unittest.mock import MagicMock, patch

from src.audio.base_input import BaseAudioInput
from src.audio.file_input import FileInput
from src.audio.mic_input import MicInput
from src.audio.software_input import SoftwareInput


# ---------------------------------------------------------------------------
# FileInput
# ---------------------------------------------------------------------------

class TestFileInput:
    def test_streams_chunks_and_calls_callback(self, tmp_path):
        import soundfile as sf

        audio_data = np.sin(2 * np.pi * 440.0 * np.linspace(0, 1, 44100)).astype(np.float32)
        wav_path = str(tmp_path / "test.wav")
        sf.write(wav_path, audio_data, 44100)

        received: list[np.ndarray] = []
        fi = FileInput(file_path=wav_path, sample_rate=44100, buffer_size=512)
        fi.set_callback(lambda c: received.append(c.copy()))
        fi.start()
        time.sleep(0.2)
        fi.stop()

        assert len(received) > 0, "No audio chunks were delivered"
        assert all(isinstance(c, np.ndarray) for c in received)

    def test_list_devices_returns_file_info(self, tmp_path):
        fi = FileInput(file_path="dummy.wav")
        devices = fi.list_devices()
        assert any("File Input" in str(d.get("name", "")) for d in devices)

    def test_missing_file_does_not_crash(self):
        fi = FileInput(file_path="/nonexistent/path/audio.wav")
        fi.set_callback(MagicMock())
        fi.start()
        time.sleep(0.05)
        fi.stop()

    def test_chunk_size_matches_buffer_size(self, tmp_path):
        import soundfile as sf

        audio_data = np.zeros(4096, dtype=np.float32)
        wav_path = str(tmp_path / "silence.wav")
        sf.write(wav_path, audio_data, 44100)

        chunks: list[np.ndarray] = []
        fi = FileInput(file_path=wav_path, sample_rate=44100, buffer_size=256)
        fi.set_callback(lambda c: chunks.append(c))
        fi.start()
        time.sleep(0.1)
        fi.stop()

        assert all(len(c) == 256 for c in chunks)


# ---------------------------------------------------------------------------
# MicInput / SoftwareInput — smoke tests with mocked sounddevice
# ---------------------------------------------------------------------------

class TestMicInput:
    def test_list_devices_returns_list(self):
        mic = MicInput()
        with patch("sounddevice.query_devices") as mock_qd:
            mock_qd.return_value = [
                {"name": "USB Mic", "max_input_channels": 1, "max_output_channels": 0},
                {"name": "Speakers", "max_input_channels": 0, "max_output_channels": 2},
            ]
            devices = mic.list_devices()
        assert len(devices) == 1
        assert devices[0]["name"] == "USB Mic"

    def test_set_callback_stored(self):
        mic = MicInput()
        cb = MagicMock()
        mic.set_callback(cb)
        assert mic._callback is cb

    def test_push_chunk_calls_callback(self):
        mic = MicInput()
        cb = MagicMock()
        mic.set_callback(cb)
        chunk = np.zeros(512, dtype=np.float32)
        mic._push_chunk(chunk)
        cb.assert_called_once()
        np.testing.assert_array_equal(cb.call_args[0][0], chunk)


class TestSoftwareInput:
    def test_list_devices_filters_virtual(self):
        si = SoftwareInput()
        with patch("sounddevice.query_devices") as mock_qd:
            mock_qd.return_value = [
                {"name": "VB-Audio Virtual Cable", "max_input_channels": 2, "max_output_channels": 2},
                {"name": "Realtek HD Audio", "max_input_channels": 2, "max_output_channels": 2},
            ]
            devices = si.list_devices()
        assert len(devices) == 1
        assert "VB-Audio" in devices[0]["name"]
