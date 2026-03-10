import numpy as np
import scipy.signal as signal
from loguru import logger


class VoocoderEngine:
    """
    Classic channel voocoder.

    The voice signal is the **modulator**: its energy envelope per frequency
    band is extracted and applied to a synthetic **carrier** signal.

    Parameters
    ----------
    sample_rate : int
        Audio sample rate (Hz).
    num_bands : int
        Number of frequency bands (8 → 32; more = smoother, costlier).
    carrier_type : str
        One of ``"sawtooth"``, ``"square"``, ``"noise"``, ``"sine"``.
    formant_shift : float
        Multiplier applied to the modulator band centre frequencies before
        envelope extraction (>1 shifts up, <1 shifts down).
    """

    CARRIER_TYPES = ("sawtooth", "square", "noise", "sine")

    def __init__(
        self,
        sample_rate: int = 44100,
        num_bands: int = 16,
        carrier_type: str = "sawtooth",
        formant_shift: float = 1.0,
        envelope_smooth_hz: float = 30.0,
    ):
        self.sample_rate = sample_rate
        self.num_bands = num_bands
        self.carrier_type = carrier_type
        self.formant_shift = formant_shift
        self.envelope_smooth_hz = envelope_smooth_hz
        self._carrier_freq: float = 130.0  # Hz — updated by pitch tracker
        self._band_filters = self._design_filters()
        self._envelope_smooth_b, self._envelope_smooth_a = signal.butter(
            1, envelope_smooth_hz / (sample_rate / 2.0)
        )

    # ------------------------------------------------------------------
    # Filter bank
    # ------------------------------------------------------------------

    def _design_filters(self) -> list[tuple[np.ndarray, np.ndarray]]:
        """Logarithmically-spaced bandpass Butterworth filters."""
        filters = []
        nyq = self.sample_rate / 2.0
        freqs = np.logspace(np.log10(80.0), np.log10(8000.0), self.num_bands + 1)
        for i in range(self.num_bands):
            low = np.clip(freqs[i] / nyq, 1e-4, 0.9999)
            high = np.clip(freqs[i + 1] / nyq, 1e-4, 0.9999)
            if low >= high:
                continue
            b, a = signal.butter(2, [low, high], btype="band")
            filters.append((b, a))
        return filters

    # ------------------------------------------------------------------
    # Carrier generation
    # ------------------------------------------------------------------

    def _generate_carrier(self, n_samples: int) -> np.ndarray:
        t = np.arange(n_samples) / self.sample_rate
        f = self._carrier_freq
        if self.carrier_type == "sawtooth":
            return signal.sawtooth(2 * np.pi * f * t).astype(np.float32)
        if self.carrier_type == "square":
            return signal.square(2 * np.pi * f * t).astype(np.float32)
        if self.carrier_type == "noise":
            return np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
        # sine fallback
        return np.sin(2 * np.pi * f * t).astype(np.float32)

    # ------------------------------------------------------------------
    # Processing
    # ------------------------------------------------------------------

    def process(self, voice_chunk: np.ndarray, carrier_freq: float = None) -> np.ndarray:
        """
        Apply the voocoder effect to *voice_chunk*.

        Parameters
        ----------
        voice_chunk : np.ndarray
            Input audio (modulator).
        carrier_freq : float, optional
            Override the carrier fundamental frequency for this frame.

        Returns
        -------
        np.ndarray (float32)
            Vocoded audio, same length as *voice_chunk*, range [-1, 1].
        """
        if carrier_freq is not None:
            self._carrier_freq = carrier_freq

        carrier = self._generate_carrier(len(voice_chunk))
        output = np.zeros(len(voice_chunk), dtype=np.float64)

        for b, a in self._band_filters:
            # -- Modulator side: bandpass → envelope --
            voice_band = signal.lfilter(b, a, voice_chunk.astype(np.float64))
            envelope = np.abs(signal.hilbert(voice_band))
            envelope = signal.lfilter(
                self._envelope_smooth_b, self._envelope_smooth_a, envelope
            )
            # -- Carrier side: bandpass --
            carrier_band = signal.lfilter(b, a, carrier.astype(np.float64))
            output += carrier_band * envelope

        # Normalise
        peak = np.max(np.abs(output))
        if peak > 1e-6:
            output /= peak
        return output.astype(np.float32)

    # ------------------------------------------------------------------
    # Real-time controls
    # ------------------------------------------------------------------

    def set_carrier_pitch(self, freq: float) -> None:
        self._carrier_freq = max(20.0, float(freq))

    def set_carrier_type(self, carrier_type: str) -> None:
        if carrier_type not in self.CARRIER_TYPES:
            raise ValueError(f"carrier_type must be one of {self.CARRIER_TYPES}")
        self.carrier_type = carrier_type

    def set_num_bands(self, num_bands: int) -> None:
        self.num_bands = num_bands
        self._band_filters = self._design_filters()

    def set_envelope_smooth(self, hz: float) -> None:
        """Update the envelope-follower low-pass filter cutoff (Hz)."""
        hz = max(1.0, min(float(hz), self.sample_rate / 2.0 * 0.99))
        self.envelope_smooth_hz = hz
        self._envelope_smooth_b, self._envelope_smooth_a = signal.butter(
            1, hz / (self.sample_rate / 2.0)
        )
