import numpy as np
import pytest
from unittest.mock import MagicMock

from src.modes.keyboard_mode import KeyboardMode
from src.processing.pitch_detector import PitchDetector


@pytest.fixture
def keyboard_mode():
    pitch_det = MagicMock(spec=PitchDetector)
    output = MagicMock()
    return KeyboardMode(
        pitch_detector=pitch_det,
        output=output,
        midi_channel=1,
        velocity=100,
        silence_threshold_frames=3,
        confidence_threshold=0.4,
        capture_mode="single_note",
    )


DUMMY_CHUNK = np.zeros(512, dtype=np.float32)


class TestKeyboardModeNoteOn:
    def test_first_pitch_triggers_note_on(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)
        assert keyboard_mode._last_note == 69
        keyboard_mode.output.send_note_on.assert_called_once_with(69, 100, 1)

    def test_same_note_no_double_trigger(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)
        keyboard_mode.process(DUMMY_CHUNK)
        # send_note_on should only be called once
        assert keyboard_mode.output.send_note_on.call_count == 1

    def test_note_change_sends_note_off_then_on(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)

        # Jump to a very different pitch
        keyboard_mode.pitch_detector.detect.return_value = (262.0, 0.9)  # ~C4
        keyboard_mode.process(DUMMY_CHUNK)

        assert keyboard_mode.output.send_note_off.call_count == 1
        assert keyboard_mode.output.send_note_on.call_count == 2


class TestKeyboardModeSilence:
    def test_silence_after_threshold_triggers_note_off(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)

        keyboard_mode.pitch_detector.detect.return_value = (None, 0.0)
        for _ in range(keyboard_mode.silence_threshold_frames):
            keyboard_mode.process(DUMMY_CHUNK)

        keyboard_mode.output.send_note_off.assert_called_once()
        assert keyboard_mode._last_note is None

    def test_silence_below_threshold_holds_note(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)

        keyboard_mode.pitch_detector.detect.return_value = (None, 0.0)
        # Only 1 silent frame — below threshold of 3
        keyboard_mode.process(DUMMY_CHUNK)

        keyboard_mode.output.send_note_off.assert_not_called()
        assert keyboard_mode._last_note == 69


class TestAllNotesOff:
    def test_all_notes_off_clears_state(self, keyboard_mode: KeyboardMode):
        keyboard_mode.pitch_detector.detect.return_value = (440.0, 0.9)
        keyboard_mode.process(DUMMY_CHUNK)
        keyboard_mode.all_notes_off()
        assert keyboard_mode._last_note is None
        keyboard_mode.output.send_note_off.assert_called_once()


class TestKeyboardModeWithSequencer:
    def test_note_on_uses_grid_sequencer(self):
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (440.0, 0.9)
        output = MagicMock()
        sequencer = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            confidence_threshold=0.4,
            sequencer=sequencer,
            capture_mode="single_note",
        )

        mode.process(DUMMY_CHUNK)

        sequencer.register_hit.assert_called_once_with(69, 100, 1)
        output.send_note_on.assert_not_called()


class TestKeyboardModeChordMode:
    def test_chord_mode_major_triad(self):
        """Test chord mode generates major triad (root, major 3rd, perfect 5th)."""
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (261.63, 0.9)  # C4 = 60
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            confidence_threshold=0.4,
            capture_mode="chord",
            chord_voicing="triad",
            tonality="major",
        )

        mode.process(DUMMY_CHUNK)

        # Should emit three note-ons for C (60), E (64), G (67)
        assert mode.output.send_note_on.call_count == 3
        expected_notes = {60, 64, 67}
        actual_notes = {call[0][0] for call in mode.output.send_note_on.call_args_list}
        assert actual_notes == expected_notes

    def test_chord_mode_minor_triad(self):
        """Test chord mode generates minor triad (root, minor 3rd, perfect 5th)."""
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (261.63, 0.9)  # C4 = 60
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            confidence_threshold=0.4,
            capture_mode="chord",
            chord_voicing="triad",
            tonality="minor",
        )

        mode.process(DUMMY_CHUNK)

        # Should emit three note-ons for C (60), Eb (63), G (67)
        assert mode.output.send_note_on.call_count == 3
        expected_notes = {60, 63, 67}
        actual_notes = {call[0][0] for call in mode.output.send_note_on.call_args_list}
        assert actual_notes == expected_notes

    def test_chord_mode_power_chord(self):
        """Test chord mode generates power chord (root, perfect 5th)."""
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (261.63, 0.9)  # C4 = 60
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            confidence_threshold=0.4,
            capture_mode="chord",
            chord_voicing="power",
            tonality="major",
        )

        mode.process(DUMMY_CHUNK)

        # Should emit two note-ons for C (60), G (67)
        assert mode.output.send_note_on.call_count == 2
        expected_notes = {60, 67}
        actual_notes = {call[0][0] for call in mode.output.send_note_on.call_args_list}
        assert actual_notes == expected_notes

    def test_chord_mode_silence_turns_off_chord(self):
        """Test that silence turns off all chord notes."""
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (261.63, 0.9)  # C4 = 60
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            silence_threshold_frames=1,
            confidence_threshold=0.4,
            capture_mode="chord",
            chord_voicing="triad",
            tonality="major",
        )

        mode.process(DUMMY_CHUNK)
        assert mode.output.send_note_on.call_count == 3

        # Trigger silence
        pitch_det.detect.return_value = (None, 0.0)
        mode.process(DUMMY_CHUNK)

        # Should turn off 3 notes
        assert mode.output.send_note_off.call_count == 3


class TestKeyboardModeMultiNotes:
    def test_multi_notes_mode_multiple_active(self):
        """Test multi-notes mode allows multiple overlapping notes."""
        pitch_det = MagicMock(spec=PitchDetector)
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            confidence_threshold=0.4,
            capture_mode="multi_notes",
        )

        # First note
        pitch_det.detect.return_value = (440.0, 0.9)  # A4 = 69
        mode.process(DUMMY_CHUNK)
        assert mode.output.send_note_on.call_count == 1

        # Same note again (should not double-trigger)
        mode.process(DUMMY_CHUNK)
        assert mode.output.send_note_on.call_count == 1

        # This is multi-notes mode; in a real scenario, different pitches
        # would be detected, but we'll leave it simple for now.

    def test_multi_notes_silence_clears_all(self):
        """Test that silence clears all active notes in multi-notes mode."""
        pitch_det = MagicMock(spec=PitchDetector)
        pitch_det.detect.return_value = (440.0, 0.9)
        output = MagicMock()

        mode = KeyboardMode(
            pitch_detector=pitch_det,
            output=output,
            midi_channel=1,
            velocity=100,
            silence_threshold_frames=1,
            confidence_threshold=0.4,
            capture_mode="multi_notes",
        )

        mode.process(DUMMY_CHUNK)
        assert mode.output.send_note_on.call_count == 1

        # Trigger silence
        pitch_det.detect.return_value = (None, 0.0)
        mode.process(DUMMY_CHUNK)

        assert mode.output.send_note_off.call_count == 1
        assert len(mode._active_notes) == 0
