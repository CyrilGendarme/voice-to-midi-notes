"""Transposition utilities for MIDI notes and tonalities."""

from src.processing.tonality_analyzer import analyze_tonality, _note_name, _MAJOR_SCALE, _MINOR_SCALE


def transpose_notes_by_semitones(midi_notes: list[tuple[int, int]], semitones: int) -> list[tuple[int, int]]:
    """
    Transpose MIDI notes by a given number of semitones.
    
    Args:
        midi_notes: List of (step, note) tuples
        semitones: Number of semitones to transpose (positive=up, negative=down)
    
    Returns:
        Transposed list of (step, note) tuples, clamped to valid MIDI range (0-127)
    """
    result = []
    for step, note in midi_notes:
        transposed = note + semitones
        # Clamp to valid MIDI range
        transposed = max(0, min(127, transposed))
        result.append((step, transposed))
    return result


def transpose_notes_by_octave(midi_notes: list[tuple[int, int]], octaves: int) -> list[tuple[int, int]]:
    """
    Transpose MIDI notes by a given number of octaves.
    
    Args:
        midi_notes: List of (step, note) tuples
        octaves: Number of octaves to transpose (positive=up, negative=down)
    
    Returns:
        Transposed list of (step, note) tuples, clamped to valid MIDI range (0-127)
    """
    semitones = octaves * 12
    return transpose_notes_by_semitones(midi_notes, semitones)


def transpose_to_next_tonality(midi_notes: list[tuple[int, int]], direction: int = 1) -> list[tuple[int, int]]:
    """
    Transpose notes to match the next adjacent tonality (up or down).
    
    For example, if in C Major, transpose up moves to C# Major (or D Major if less dissonant).
    
    Args:
        midi_notes: List of (step, note) tuples
        direction: 1 for up (sharps), -1 for down (flats)
    
    Returns:
        Transposed list of (step, note) tuples
    """
    if not midi_notes:
        return midi_notes
    
    # Extract just the notes
    note_values = [note for _, note in midi_notes]
    
    # Analyze current tonality
    current_tonality = analyze_tonality(note_values)
    
    if current_tonality is None or current_tonality == "Ambiguous":
        # If no clear tonality, transpose by a whole step (2 semitones)
        return transpose_notes_by_semitones(midi_notes, 2 * direction)
    
    # Extract the current root note from tonality string (e.g., "C Major" -> "C")
    # Parse the tonality to get root
    root_str = current_tonality.split()[0]  # e.g., "C" from "C Major"
    
    # Find current root note class
    note_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    current_root_class = note_names.index(root_str) if root_str in note_names else 0
    
    # Calculate next tonality root (move by a whole step = 2 semitones in the chromatic scale,
    # or by a fifth = 7 semitones, which is more musical)
    # Use a perfect fifth for tonality transposition (more musical)
    semitone_interval = 7 * direction if direction == 1 else -5
    
    return transpose_notes_by_semitones(midi_notes, semitone_interval)
