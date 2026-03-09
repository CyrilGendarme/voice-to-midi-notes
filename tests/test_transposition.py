"""Test transposition module."""

import pytest
from src.processing.transposition import (
    transpose_notes_by_semitones,
    transpose_notes_by_octave,
    transpose_to_next_tonality,
)


class TestTranspositionBySemitones:
    """Tests for semitone transposition."""

    def test_transpose_up_single_semitone(self):
        """Test transposing a single note up by one semitone."""
        notes = [(0, 60)]  # C4
        result = transpose_notes_by_semitones(notes, 1)
        assert result == [(0, 61)]  # C#4

    def test_transpose_down_single_semitone(self):
        """Test transposing a single note down by one semitone."""
        notes = [(0, 60)]  # C4
        result = transpose_notes_by_semitones(notes, -1)
        assert result == [(0, 59)]  # B3

    def test_transpose_multiple_notes(self):
        """Test transposing multiple notes."""
        notes = [(0, 60), (1, 64), (2, 67)]  # C E G
        result = transpose_notes_by_semitones(notes, 2)
        assert result == [(0, 62), (1, 66), (2, 69)]  # D F# A

    def test_transpose_clamps_to_midi_range(self):
        """Test that transposition clamps to MIDI range (0-127)."""
        # Test upper bound
        notes = [(0, 126)]
        result = transpose_notes_by_semitones(notes, 5)
        assert result[0][1] == 127  # Clamped to max

        # Test lower bound
        notes = [(0, 2)]
        result = transpose_notes_by_semitones(notes, -5)
        assert result[0][1] == 0  # Clamped to min

    def test_transpose_preserves_step_indices(self):
        """Test that transposition preserves step indices."""
        notes = [(3, 60), (7, 64), (12, 67)]
        result = transpose_notes_by_semitones(notes, 3)
        assert result == [(3, 63), (7, 67), (12, 70)]


class TestTranspositionByOctave:
    """Tests for octave transposition."""

    def test_transpose_up_one_octave(self):
        """Test transposing up by one octave (12 semitones)."""
        notes = [(0, 60)]  # C4
        result = transpose_notes_by_octave(notes, 1)
        assert result == [(0, 72)]  # C5

    def test_transpose_down_one_octave(self):
        """Test transposing down by one octave."""
        notes = [(0, 60)]  # C4
        result = transpose_notes_by_octave(notes, -1)
        assert result == [(0, 48)]  # C3

    def test_transpose_multiple_octaves(self):
        """Test transposing by multiple octaves."""
        notes = [(0, 60), (1, 64), (2, 67)]
        result = transpose_notes_by_octave(notes, 2)
        assert result == [(0, 84), (1, 88), (2, 91)]

    def test_octave_transpose_clamps(self):
        """Test that octave transposition clamps to MIDI range."""
        notes = [(0, 120)]
        result = transpose_notes_by_octave(notes, 2)
        assert result[0][1] == 127  # Clamped to max


class TestTranspositionToNextTonality:
    """Tests for tonality-based transposition."""

    def test_transpose_tonality_up_from_empty(self):
        """Test tonality transposition from empty notes."""
        notes = []
        result = transpose_to_next_tonality(notes, direction=1)
        assert result == []

    def test_transpose_tonality_single_note_up(self):
        """Test tonality transposition with a single note."""
        notes = [(0, 60)]  # C
        result = transpose_to_next_tonality(notes, direction=1)
        # Should transpose by a fifth (7 semitones)
        assert result[0] == (0, 67)  # G

    def test_transpose_tonality_down(self):
        """Test tonality transposition down."""
        notes = [(0, 60)]  # C
        result = transpose_to_next_tonality(notes, direction=-1)
        # Should transpose down by 5 semitones (down from C = F)
        assert result[0] == (0, 55)  # F

    def test_transpose_preserves_step_for_tonality(self):
        """Test that tonality transposition preserves step indices."""
        notes = [(2, 60), (5, 64)]
        result = transpose_to_next_tonality(notes, direction=1)
        assert result[0][0] == 2  # Step preserved
        assert result[1][0] == 5  # Step preserved
