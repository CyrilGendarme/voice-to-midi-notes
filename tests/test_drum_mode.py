import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from src.modes.drum_mode import DrumMode, DEFAULT_DRUM_MAP
from src.processing.pitch_detector import PitchDetector
from src.processing.onset_detector import OnsetDetector
from src.processing.voice_calibrator import DrumVoiceProfile


@pytest.fixture
def profile():
    return DrumVoiceProfile(
        name="test",
        kick_freq_range=(60.0, 220.0),
        snare_freq_range=(220.0, 800.0),
        hihat_freq_min=800.0,
        short_sound_max_ms=150.0,
    )


@pytest.fixture
def drum_mode(profile):
    pitch_det = MagicMock(spec=PitchDetector)
    onset_det = MagicMock(spec=OnsetDetector)
    output = MagicMock()
    return DrumMode(pitch_det, onset_det, output, profile)


class TestClassify:
    def test_kick(self, drum_mode: DrumMode):
        assert drum_mode._classify(130.0, 120.0) == "kick"

    def test_snare(self, drum_mode: DrumMode):
        assert drum_mode._classify(400.0, 100.0) == "snare"

    def test_hihat_short(self, drum_mode: DrumMode):
        assert drum_mode._classify(1000.0, 80.0) == "hihat"

    def test_crash_long(self, drum_mode: DrumMode):
        assert drum_mode._classify(1000.0, 300.0) == "crash"

    def test_gap_returns_none(self, drum_mode: DrumMode):
        # Frequency in a gap between kick and snare ranges
        assert drum_mode._classify(50.0, 100.0) is None


class TestDrumModeProcess:
    def test_no_onset_no_midi(self, drum_mode: DrumMode):
        drum_mode.onset_detector.feed.return_value = []
        drum_mode.process(np.zeros(512, dtype=np.float32))
        drum_mode.output.send_note_on.assert_not_called()

    def test_kick_sends_midi_36(self, drum_mode: DrumMode, profile: DrumVoiceProfile):
        drum_mode.onset_detector.feed.return_value = [100]
        drum_mode.onset_detector.estimate_duration_ms.return_value = 100.0
        drum_mode.pitch_detector.detect.return_value = (130.0, 0.8)
        drum_mode.process(np.random.randn(512).astype(np.float32))
        drum_mode.output.send_note_on.assert_called_once_with(36, drum_mode.velocity, drum_mode.midi_channel)

    def test_low_confidence_skipped(self, drum_mode: DrumMode):
        drum_mode.onset_detector.feed.return_value = [100]
        drum_mode.pitch_detector.detect.return_value = (130.0, 0.1)
        drum_mode.process(np.zeros(512, dtype=np.float32))
        drum_mode.output.send_note_on.assert_not_called()
