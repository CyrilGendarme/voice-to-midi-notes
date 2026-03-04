import numpy as np
import pytest
from src.processing.pitch_detector import PitchDetector


@pytest.fixture
def detector():
    return PitchDetector(sample_rate=44100, method="autocorr", confidence_threshold=0.3)


def _sine(freq: float, sr: int = 44100, duration: float = 0.1) -> np.ndarray:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    return np.sin(2 * np.pi * freq * t).astype(np.float32)


def _silence(sr: int = 44100, duration: float = 0.05) -> np.ndarray:
    return np.zeros(int(sr * duration), dtype=np.float32)


class TestFreqToMidi:
    def test_a4(self):
        assert PitchDetector.freq_to_midi(440.0) == 69

    def test_c4(self):
        assert PitchDetector.freq_to_midi(261.63) == 60

    def test_a3(self):
        assert PitchDetector.freq_to_midi(220.0) == 57

    def test_zero_returns_zero(self):
        assert PitchDetector.freq_to_midi(0.0) == 0


class TestMidiToNoteName:
    def test_a4(self):
        assert PitchDetector.midi_to_note_name(69) == "A4"

    def test_c4(self):
        assert PitchDetector.midi_to_note_name(60) == "C4"

    def test_c_sharp_4(self):
        assert PitchDetector.midi_to_note_name(61) == "C#4"


class TestAutocorrDetect:
    def test_detects_a4(self, detector):
        audio = _sine(440.0)
        freq, conf = detector.detect(audio)
        assert freq is not None
        assert abs(freq - 440.0) < 30.0, f"Expected ~440 Hz, got {freq:.1f}"

    def test_silence_returns_none(self, detector):
        audio = _silence()
        freq, conf = detector.detect(audio)
        assert freq is None
        assert conf == 0.0

    def test_confidence_range(self, detector):
        audio = _sine(220.0)
        _, conf = detector.detect(audio)
        assert 0.0 <= conf <= 1.5  # autocorr confidence can exceed 1 slightly

    def test_out_of_range_freq(self, detector):
        # 20 kHz is above speech range — should return None
        audio = _sine(20000.0)
        freq, _ = detector.detect(audio)
        assert freq is None
