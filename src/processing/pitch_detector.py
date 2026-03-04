import numpy as np
import scipy.signal as signal
from loguru import logger


class PitchDetector:
    """
    Detects the fundamental frequency (F0) from an audio frame.

    Two backends are supported:
    - ``crepe``  : Deep-learning model (highly accurate, GPU-optional).
    - ``autocorr``: Lightweight YIN-style autocorrelation (no extra deps).

    The ``crepe`` backend is tried first; if it fails or is unavailable the
    detector falls back to ``autocorr`` automatically.
    """

    CREPE_AVAILABLE = False

    def __init__(
        self,
        sample_rate: int = 44100,
        method: str = "crepe",
        confidence_threshold: float = 0.5,
    ):
        self.sample_rate = sample_rate
        self.method = method
        self.confidence_threshold = confidence_threshold
        self._try_import_crepe()

    def _try_import_crepe(self) -> None:
        try:
            import crepe  # noqa: F401
            PitchDetector.CREPE_AVAILABLE = True
        except ImportError:
            logger.warning("CREPE not installed — using autocorrelation fallback.")
            self.method = "autocorr"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect(self, audio_chunk: np.ndarray) -> tuple[float | None, float]:
        """
        Analyse *audio_chunk* and return ``(frequency_hz, confidence)``.
        Returns ``(None, 0.0)`` when no pitch is detected (silence / noise).
        """
        if self.method == "crepe" and PitchDetector.CREPE_AVAILABLE:
            return self._detect_crepe(audio_chunk)
        return self._detect_autocorr(audio_chunk)

    # ------------------------------------------------------------------
    # Backends
    # ------------------------------------------------------------------

    def _detect_crepe(self, audio: np.ndarray) -> tuple[float | None, float]:
        try:
            import crepe
            _, frequency, confidence, _ = crepe.predict(
                audio, self.sample_rate, viterbi=True, verbose=0
            )
            freq = float(frequency[0])
            conf = float(confidence[0])
            if conf < self.confidence_threshold:
                return None, conf
            return freq, conf
        except Exception as exc:
            logger.warning(f"CREPE prediction failed ({exc}); falling back to autocorr.")
            return self._detect_autocorr(audio)

    def _detect_autocorr(self, audio: np.ndarray) -> tuple[float | None, float]:
        """Autocorrelation-based pitch detection (simple YIN-lite)."""
        audio = audio - np.mean(audio)
        if np.max(np.abs(audio)) < 0.01:
            return None, 0.0

        corr = np.correlate(audio, audio, mode="full")
        corr = corr[len(corr) // 2:]

        d = np.diff(corr)
        starts = np.where(d > 0)[0]
        if len(starts) == 0:
            return None, 0.0

        peak = np.argmax(corr[starts[0]:]) + starts[0]
        if peak == 0:
            return None, 0.0

        freq = self.sample_rate / peak
        confidence = float(corr[peak] / corr[0]) if corr[0] != 0 else 0.0

        if 50.0 < freq < 2000.0:
            return freq, confidence
        return None, 0.0

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    @staticmethod
    def freq_to_midi(frequency: float) -> int:
        """Convert a frequency in Hz to the nearest MIDI note number (0–127)."""
        if frequency <= 0:
            return 0
        return int(round(69 + 12 * np.log2(frequency / 440.0)))

    @staticmethod
    def midi_to_note_name(midi_note: int) -> str:
        """Return human-readable note name, e.g. ``A4``, ``C#5``."""
        names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        octave = (midi_note // 12) - 1
        return f"{names[midi_note % 12]}{octave}"
