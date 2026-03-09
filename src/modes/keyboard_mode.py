import numpy as np
from loguru import logger
from .base_mode import BaseMode
from ..processing.pitch_detector import PitchDetector
from ..output.base_output import BaseOutput
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .drum_sequencer import DrumSequencer


class KeyboardMode(BaseMode):
    """
    Maps detected voice frequency → MIDI note on/off messages.

    Features:
    - Hysteresis: a note must change by at least *note_tolerance* semitones
      before a new Note On is sent, avoiding flicker on pitch wobble.
    - Silence hold: note-off is only sent after *silence_threshold_frames*
      consecutive silent frames, preventing spurious gaps.
    - Multiple capture modes:
      * single_note: Tracks one note at a time (default)
      * multi_notes: Allows multiple overlapping notes to be active
      * chord: Single detected note → automatic chord voicing
    """

    # ── Chord Intervals (semitones) from root note ────────────────────
    CHORD_INTERVALS = {
        "triad": {"major": [0, 4, 7], "minor": [0, 3, 7], "pentatonic": [0, 4, 7]},
        "power": {"major": [0, 7], "minor": [0, 7], "pentatonic": [0, 7]},
        "seventh": {
            "major": [0, 4, 7, 11],
            "minor": [0, 3, 7, 10],
            "pentatonic": [0, 4, 7],
        },
    }

    def __init__(
        self,
        pitch_detector: PitchDetector,
        output: BaseOutput,
        midi_channel: int = 1,
        velocity: int = 100,
        note_tolerance: int = 1,
        silence_threshold_frames: int = 6,
        confidence_threshold: float = 0.4,
        sequencer: "DrumSequencer | None" = None,
        capture_mode: str = "single_note",
        chord_voicing: str = "triad",
        tonality: str = "major",
    ):
        self.pitch_detector = pitch_detector
        self.output = output
        self.midi_channel = midi_channel
        self.velocity = velocity
        self.note_tolerance = note_tolerance
        self.silence_threshold_frames = silence_threshold_frames
        self.confidence_threshold = confidence_threshold
        self.sequencer = sequencer
        self.capture_mode = capture_mode
        self.chord_voicing = chord_voicing
        self.tonality = tonality

        self._last_note: int | None = None
        self._active_notes: set[int] = set()  # for multi_notes mode
        self._silence_frames: int = 0

    # ------------------------------------------------------------------
    # Chord generation
    # ------------------------------------------------------------------

    def get_chord_notes(self, base_note: int) -> list[int]:
        """Generate chord notes from a base MIDI note."""
        try:
            intervals = self.CHORD_INTERVALS[self.chord_voicing][self.tonality]
        except KeyError:
            logger.warning(
                f"Invalid chord config: voicing={self.chord_voicing}, tonality={self.tonality}; using triad major"
            )
            intervals = [0, 4, 7]

        chord = []
        for interval in intervals:
            note = base_note + interval
            if 0 <= note <= 127:
                chord.append(note)
        return chord

    # ------------------------------------------------------------------
    # Mode-specific processing
    # ------------------------------------------------------------------

    def process(self, audio_chunk: np.ndarray) -> None:
        freq, confidence = self.pitch_detector.detect(audio_chunk)

        if freq is None or confidence < self.confidence_threshold:
            self._silence_frames += 1
            if self._silence_frames >= self.silence_threshold_frames:
                if self.capture_mode == "single_note":
                    self._note_off_single()
                elif self.capture_mode == "multi_notes":
                    self._note_off_all()
                elif self.capture_mode == "chord":
                    self._note_off_chord()
            return

        self._silence_frames = 0
        midi_note = max(0, min(127, PitchDetector.freq_to_midi(freq)))

        if self.capture_mode == "single_note":
            self._process_single_note(midi_note)
        elif self.capture_mode == "multi_notes":
            self._process_multi_notes(midi_note)
        elif self.capture_mode == "chord":
            self._process_chord(midi_note)

    # ------------------------------------------------------------------
    # Single-note mode: one note at a time with hysteresis
    # ------------------------------------------------------------------

    def _process_single_note(self, midi_note: int) -> None:
        if self._last_note is None:
            self._note_on_single(midi_note)
        elif abs(midi_note - self._last_note) > self.note_tolerance:
            self._note_off_single()
            self._note_on_single(midi_note)

    def _note_on_single(self, note: int) -> None:
        logger.debug(
            f"[KeyboardMode] Note ON (single)  {PitchDetector.midi_to_note_name(note)} ({note})"
        )
        if self.sequencer is not None:
            self.sequencer.register_hit(note, self.velocity, self.midi_channel)
        else:
            self.output.send_note_on(note, self.velocity, self.midi_channel)
        self._last_note = note

    def _note_off_single(self) -> None:
        if self._last_note is not None:
            logger.debug(
                f"[KeyboardMode] Note OFF (single) {PitchDetector.midi_to_note_name(self._last_note)} ({self._last_note})"
            )
            if self.sequencer is None:
                self.output.send_note_off(self._last_note, self.midi_channel)
            self._last_note = None

    # ------------------------------------------------------------------
    # Multi-notes mode: multiple overlapping notes active
    # ------------------------------------------------------------------

    def _process_multi_notes(self, midi_note: int) -> None:
        # Add new note if not already active
        if midi_note not in self._active_notes:
            self._note_on_multi(midi_note)

    def _note_on_multi(self, note: int) -> None:
        logger.debug(
            f"[KeyboardMode] Note ON (multi) {PitchDetector.midi_to_note_name(note)} ({note})"
        )
        if self.sequencer is not None:
            self.sequencer.register_hit(note, self.velocity, self.midi_channel)
        else:
            self.output.send_note_on(note, self.velocity, self.midi_channel)
        self._active_notes.add(note)

    def _note_off_all(self) -> None:
        """Turn off all active notes."""
        for note in list(self._active_notes):
            logger.debug(
                f"[KeyboardMode] Note OFF (multi) {PitchDetector.midi_to_note_name(note)} ({note})"
            )
            if self.sequencer is None:
                self.output.send_note_off(note, self.midi_channel)
        self._active_notes.clear()

    # ------------------------------------------------------------------
    # Chord mode: single note → automatic chord voicing
    # ------------------------------------------------------------------

    def _process_chord(self, base_note: int) -> None:
        if self._last_note is None or base_note != self._last_note:
            # Turn off old chord if any
            if self._last_note is not None:
                self._note_off_chord()
            # Turn on new chord
            self._note_on_chord(base_note)

    def _note_on_chord(self, base_note: int) -> None:
        chord_notes = self.get_chord_notes(base_note)
        logger.debug(
            f"[KeyboardMode] Chord ON: base={PitchDetector.midi_to_note_name(base_note)} "
            f"notes={[PitchDetector.midi_to_note_name(n) for n in chord_notes]}"
        )
        for note in chord_notes:
            if self.sequencer is not None:
                self.sequencer.register_hit(note, self.velocity, self.midi_channel)
            else:
                self.output.send_note_on(note, self.velocity, self.midi_channel)
        self._active_notes = set(chord_notes)
        self._last_note = base_note

    def _note_off_chord(self) -> None:
        if self._active_notes:
            logger.debug(
                f"[KeyboardMode] Chord OFF: {[PitchDetector.midi_to_note_name(n) for n in self._active_notes]}"
            )
            for note in self._active_notes:
                if self.sequencer is None:
                    self.output.send_note_off(note, self.midi_channel)
            self._active_notes.clear()
            self._last_note = None

    # ------------------------------------------------------------------
    # Unified interface
    # ------------------------------------------------------------------

    def _note_off(self) -> None:
        """Legacy method for backward compatibility."""
        if self.capture_mode == "single_note":
            self._note_off_single()
        elif self.capture_mode == "multi_notes":
            self._note_off_all()
        elif self.capture_mode == "chord":
            self._note_off_chord()

    def all_notes_off(self) -> None:
        """Silence all notes immediately (call on stop)."""
        if self.capture_mode == "multi_notes":
            self._note_off_all()
        elif self.capture_mode == "chord":
            self._note_off_chord()
        else:
            self._note_off_single()
