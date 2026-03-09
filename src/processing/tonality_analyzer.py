"""Analyze and detect the tonality (musical key) of a sequence of MIDI notes."""

from collections import Counter
from typing import Optional


# Standard note names
_NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Major and minor scale intervals (semitones from root)
_MAJOR_SCALE = {0, 2, 4, 5, 7, 9, 11}  # Ionian mode
_MINOR_SCALE = {0, 2, 3, 5, 7, 8, 10}  # Natural minor (Aeolian mode)
_PENTATONIC_MAJOR = {0, 2, 4, 7, 9}
_PENTATONIC_MINOR = {0, 3, 5, 7, 10}
_BLUES_SCALE = {0, 3, 5, 6, 7, 10}


def _midi_note_to_class(midi_note: int) -> int:
    """Convert MIDI note number to note class (0-11, where 0 is C)."""
    return midi_note % 12


def _note_name(note_class: int) -> str:
    """Convert note class (0-11) to note name."""
    return _NOTE_NAMES[note_class % 12]


def _score_tonality(note_counts: dict[int, int], scale: set[int]) -> float:
    """
    Score how well the note distribution matches a given scale.
    Returns a value between 0 and 1, where 1 is perfect match.
    """
    if not note_counts:
        return 0.0

    total = sum(note_counts.values())
    in_scale = sum(count for note, count in note_counts.items() if note in scale)
    return in_scale / total if total > 0 else 0.0


def analyze_tonality(midi_notes: list[int]) -> Optional[str]:
    """
    Analyze the tonality (key) of a sequence of MIDI notes.
    
    Returns a string like "C Major" or "A Minor", or None if no notes.
    
    Args:
        midi_notes: List of MIDI note numbers (0-127)
    
    Returns:
        Tonality string (e.g., "C Major", "E Minor", "D Blues") or None
    """
    if not midi_notes:
        return None
    
    # Convert MIDI notes to note classes (0-11)
    note_classes = [_midi_note_to_class(note) for note in midi_notes]
    note_counts = Counter(note_classes)
    
    # Try to find the best matching root and scale
    best_score = 0.0
    best_tonality = None
    
    # For each possible root note (0-11)
    for root in range(12):
        # Transpose note counts to be relative to this root
        transposed_counts = {}
        for note_class, count in note_counts.items():
            transposed_note = (note_class - root) % 12
            transposed_counts[transposed_note] = count
        
        # Try major scale
        major_score = _score_tonality(transposed_counts, _MAJOR_SCALE)
        if major_score > best_score:
            best_score = major_score
            best_tonality = f"{_note_name(root)} Major"
        
        # Try minor scale
        minor_score = _score_tonality(transposed_counts, _MINOR_SCALE)
        if minor_score > best_score:
            best_score = minor_score
            best_tonality = f"{_note_name(root)} Minor"
        
        # Try pentatonic major
        penta_major_score = _score_tonality(transposed_counts, _PENTATONIC_MAJOR)
        if penta_major_score > best_score:
            best_score = penta_major_score
            best_tonality = f"{_note_name(root)} Pent. Major"
        
        # Try pentatonic minor
        penta_minor_score = _score_tonality(transposed_counts, _PENTATONIC_MINOR)
        if penta_minor_score > best_score:
            best_score = penta_minor_score
            best_tonality = f"{_note_name(root)} Pent. Minor"
        
        # Try blues scale
        blues_score = _score_tonality(transposed_counts, _BLUES_SCALE)
        if blues_score > best_score:
            best_score = blues_score
            best_tonality = f"{_note_name(root)} Blues"
    
    # Only return if we have a reasonable confidence (at least 40% of notes in scale)
    if best_score < 0.4:
        return "Ambiguous" if midi_notes else None
    
    return best_tonality
