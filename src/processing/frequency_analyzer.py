import numpy as np
import scipy.signal as signal
from loguru import logger


class FrequencyAnalyzer:
    """
    Low-level spectral analysis utilities (FFT, spectral centroid, band energy).
    Used by modes and calibration to characterise audio frames beyond simple F0.
    """

    def __init__(self, sample_rate: int = 44100, fft_size: int = 2048):
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self._window = np.hanning(fft_size)

    # ------------------------------------------------------------------
    # Spectral helpers
    # ------------------------------------------------------------------

    def magnitude_spectrum(self, audio: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return (frequencies_hz, magnitudes) for the given audio frame."""
        frame = audio[: self.fft_size]
        if len(frame) < self.fft_size:
            frame = np.pad(frame, (0, self.fft_size - len(frame)))
        spectrum = np.abs(np.fft.rfft(frame * self._window[: len(frame)]))
        freqs = np.fft.rfftfreq(self.fft_size, d=1.0 / self.sample_rate)
        return freqs, spectrum

    def spectral_centroid(self, audio: np.ndarray) -> float:
        """Return the spectral centroid in Hz (perceptual brightness)."""
        freqs, magnitudes = self.magnitude_spectrum(audio)
        total = np.sum(magnitudes)
        if total == 0:
            return 0.0
        return float(np.sum(freqs * magnitudes) / total)

    def dominant_frequency(self, audio: np.ndarray) -> float:
        """Return the frequency with the highest magnitude (not necessarily F0)."""
        freqs, magnitudes = self.magnitude_spectrum(audio)
        return float(freqs[np.argmax(magnitudes)])

    def band_energy(self, audio: np.ndarray, low_hz: float, high_hz: float) -> float:
        """Return energy in the [low_hz, high_hz] band (normalised 0-1)."""
        freqs, magnitudes = self.magnitude_spectrum(audio)
        mask = (freqs >= low_hz) & (freqs <= high_hz)
        band = magnitudes[mask]
        total = np.sum(magnitudes)
        return float(np.sum(band) / total) if total > 0 else 0.0

    def is_silent(self, audio: np.ndarray, threshold: float = 0.01) -> bool:
        """Return True if the RMS energy is below *threshold*."""
        return float(np.sqrt(np.mean(audio ** 2))) < threshold
