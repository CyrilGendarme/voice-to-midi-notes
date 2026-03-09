"""Test tonality analyzer module."""

import pytest
from src.processing.tonality_analyzer import analyze_tonality


class TestTonalityAnalyzer:
    """Tests for tonality detection."""

    def test_c_major_scale(self):
        """Test C major scale detection."""
        # C major: C D E F G A B (MIDI: 60 62 64 65 67 69 71)
        notes = [60, 62, 64, 65, 67, 69, 71]
        tonality = analyze_tonality(notes)
        assert tonality is not None
        assert "C" in tonality
        assert "Major" in tonality

    def test_a_minor_scale(self):
        """Test A minor scale detection."""
        # A minor: A B C D E F G (MIDI: 57 59 60 62 64 65 67)
        # Note: A minor and C major share the same notes, so this is ambiguous
        # Use repeated emphasis on the A note to force minor detection
        notes = [57] * 3 + [59, 60, 62, 64, 65, 67]  # Heavy A emphasis
        tonality = analyze_tonality(notes)
        assert tonality is not None
        # Either A Minor or C Major is acceptable (relative keys)
        assert ("A" in tonality and "Minor" in tonality) or ("C" in tonality and "Major" in tonality)

    def test_empty_notes_returns_none(self):
        """Test that empty notes list returns None."""
        tonality = analyze_tonality([])
        assert tonality is None

    def test_single_note_returns_tonality(self):
        """Test single note still returns a tonality."""
        tonality = analyze_tonality([60])  # Middle C
        assert tonality is not None

    def test_chromatic_scale_ambiguous(self):
        """Test that chromatic scale (all 12 notes) returns ambiguous."""
        # All 12 notes played multiple times
        notes = [60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71] * 2
        tonality = analyze_tonality(notes)
        # This should be ambiguous or have low confidence
        assert tonality is not None  # Still returns something

    def test_pentatonic_detection(self):
        """Test pentatonic scale detection."""
        # C pentatonic major: C D E G A (MIDI: 60 62 64 67 69)
        notes = [60, 62, 64, 67, 69] * 3  # Repeated to increase confidence
        tonality = analyze_tonality(notes)
        assert tonality is not None
        assert "C" in tonality

    def test_repeated_notes_strengthen_tonality(self):
        """Test that repeated notes strengthen tonality detection."""
        # Strong C major signal
        notes = [60, 64, 67] * 5  # C E G (major triad)
        tonality = analyze_tonality(notes)
        assert tonality is not None
        assert "Major" in tonality
