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
    """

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
    ):
        self.pitch_detector = pitch_detector
        self.output = output
        self.midi_channel = midi_channel
        self.velocity = velocity
        self.note_tolerance = note_tolerance
        self.silence_threshold_frames = silence_threshold_frames
        self.confidence_threshold = confidence_threshold
        self.sequencer = sequencer

        self._last_note: int | None = None
        self._silence_frames: int = 0

    # ------------------------------------------------------------------

    def process(self, audio_chunk: np.ndarray) -> None:
        freq, confidence = self.pitch_detector.detect(audio_chunk)

        if freq is None or confidence < self.confidence_threshold:
            self._silence_frames += 1
            if self._silence_frames >= self.silence_threshold_frames:
                self._note_off()
            return

        self._silence_frames = 0
        midi_note = max(0, min(127, PitchDetector.freq_to_midi(freq)))

        if self._last_note is None:
            self._note_on(midi_note)
        elif abs(midi_note - self._last_note) > self.note_tolerance:
            self._note_off()
            self._note_on(midi_note)

    # ------------------------------------------------------------------

    def _note_on(self, note: int) -> None:
        logger.debug(f"[KeyboardMode] Note ON  {PitchDetector.midi_to_note_name(note)} ({note})")
        if self.sequencer is not None:
            # Quantized one-shot note dispatch handled by the shared grid sequencer.
            self.sequencer.register_hit(note, self.velocity, self.midi_channel)
        else:
            self.output.send_note_on(note, self.velocity, self.midi_channel)
        self._last_note = note

    def _note_off(self) -> None:
        if self._last_note is not None:
            logger.debug(f"[KeyboardMode] Note OFF {PitchDetector.midi_to_note_name(self._last_note)} ({self._last_note})")
            if self.sequencer is None:
                self.output.send_note_off(self._last_note, self.midi_channel)
            self._last_note = None

    def all_notes_off(self) -> None:
        """Silence all notes immediately (call on stop)."""
        self._note_off()
