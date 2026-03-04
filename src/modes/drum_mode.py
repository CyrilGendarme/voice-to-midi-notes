import numpy as np
from loguru import logger
from .base_mode import BaseMode
from ..processing.pitch_detector import PitchDetector
from ..processing.onset_detector import OnsetDetector
from ..processing.voice_calibrator import DrumVoiceProfile
from ..output.base_output import BaseOutput
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .drum_sequencer import DrumSequencer


# Default General MIDI drum map
DEFAULT_DRUM_MAP: dict[str, int] = {
    "kick": 36,
    "snare": 38,
    "hihat": 42,
    "crash": 49,
    "hihat_open": 46,
}


class DrumMode(BaseMode):
    """
    Maps voiced percussive sounds to MIDI drum hits.

    Classification logic (using the active DrumVoiceProfile):
    ┌─────────────────────────────────────────────────────┐
    │  Freq < kick_max          → Kick  (MIDI 36)          │
    │  kick_max ≤ Freq < hihat  → Snare (MIDI 38)          │
    │  Freq ≥ hihat + short dur → Hi-Hat Closed (MIDI 42)  │
    │  Freq ≥ hihat + long  dur → Crash (MIDI 49)          │
    └─────────────────────────────────────────────────────┘
    """

    def __init__(
        self,
        pitch_detector: PitchDetector,
        onset_detector: OnsetDetector,
        output: BaseOutput,
        profile: DrumVoiceProfile,
        drum_map: dict[str, int] = None,
        midi_channel: int = 10,
        velocity: int = 110,
        confidence_threshold: float = 0.3,
        sequencer: "DrumSequencer | None" = None,
    ):
        self.pitch_detector = pitch_detector
        self.onset_detector = onset_detector
        self.output = output
        self.profile = profile
        self.drum_map = drum_map or DEFAULT_DRUM_MAP.copy()
        self.midi_channel = midi_channel
        self.velocity = velocity
        self.confidence_threshold = confidence_threshold
        self.sequencer = sequencer

    # ------------------------------------------------------------------

    def process(self, audio_chunk: np.ndarray) -> None:
        onsets = self.onset_detector.feed(audio_chunk)
        if not onsets:
            return

        freq, confidence = self.pitch_detector.detect(audio_chunk)
        if freq is None or confidence < self.confidence_threshold:
            return

        duration_ms = self.onset_detector.estimate_duration_ms(audio_chunk)
        element = self._classify(freq, duration_ms)

        if element is None:
            return

        midi_note = self.drum_map.get(element, 36)
        logger.debug(
            f"[DrumMode] {element.upper():8s} → MIDI {midi_note:3d} "
            f"| freq={freq:.0f} Hz  duration={duration_ms:.0f} ms"
        )
        if self.sequencer is not None:
            # Quantize to the nearest grid step; the sequencer fires the note
            self.sequencer.register_hit(midi_note, self.velocity, self.midi_channel)
        else:
            # Direct (non-quantized) dispatch
            self.output.send_note_on(midi_note, self.velocity, self.midi_channel)
            self.output.send_note_off(midi_note, self.midi_channel)

    # ------------------------------------------------------------------

    def _classify(self, freq: float, duration_ms: float) -> str | None:
        p = self.profile
        k_lo, k_hi = p.kick_freq_range
        s_lo, s_hi = p.snare_freq_range

        if k_lo <= freq <= k_hi:
            return "kick"
        if s_lo <= freq <= s_hi:
            return "snare"
        if freq >= p.hihat_freq_min:
            return "hihat" if duration_ms <= p.short_sound_max_ms else "crash"
        return None

    def update_profile(self, profile: DrumVoiceProfile) -> None:
        """Hot-swap the voice profile without restarting the engine."""
        self.profile = profile
        logger.info(f"Drum profile updated to '{profile.name}'")
