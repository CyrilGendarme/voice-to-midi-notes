import numpy as np
import scipy.signal as signal


class EffectsChain:
    """
    Simple post-voocoder effects chain.

    Each effect is optional and can be toggled at runtime.
    Effects are applied in order: Reverb → Chorus → Distortion → Gain.
    """

    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate

        # Reverb
        self.reverb_enabled = False
        self.reverb_mix = 0.3       # 0-1 dry/wet
        self.reverb_decay = 0.5     # seconds

        # Chorus
        self.chorus_enabled = False
        self.chorus_depth_ms = 5.0  # ms
        self.chorus_rate_hz = 1.0   # LFO rate

        # Distortion
        self.distortion_enabled = False
        self.distortion_drive = 0.5  # 0-1

        # Output gain
        self.gain_db = 0.0

        # Internal state
        self._lfo_phase = 0.0
        self._reverb_buffer = np.zeros(int(sample_rate * 2))
        self._reverb_pos = 0

    # ------------------------------------------------------------------

    def process(self, audio: np.ndarray) -> np.ndarray:
        out = audio.astype(np.float32).copy()
        if self.reverb_enabled:
            out = self._apply_reverb(out)
        if self.chorus_enabled:
            out = self._apply_chorus(out)
        if self.distortion_enabled:
            out = self._apply_distortion(out)
        out = self._apply_gain(out)
        return out

    # ------------------------------------------------------------------
    # Effects
    # ------------------------------------------------------------------

    def _apply_reverb(self, audio: np.ndarray) -> np.ndarray:
        """Schroeder-style comb filter reverb."""
        delay_samples = int(self.reverb_decay * self.sample_rate * 0.05)
        delay_samples = max(1, delay_samples)
        wet = np.zeros_like(audio)
        buf = np.zeros(delay_samples)
        pos = 0
        for i, s in enumerate(audio):
            wet[i] = buf[pos]
            buf[pos] = s + wet[i] * self.reverb_decay
            pos = (pos + 1) % delay_samples
        return (1 - self.reverb_mix) * audio + self.reverb_mix * wet

    def _apply_chorus(self, audio: np.ndarray) -> np.ndarray:
        """Simple chorus via sinusoidal delay modulation."""
        n = len(audio)
        t = np.arange(n) / self.sample_rate
        lfo = np.sin(2 * np.pi * self.chorus_rate_hz * t + self._lfo_phase)
        self._lfo_phase = (self._lfo_phase + 2 * np.pi * self.chorus_rate_hz * n / self.sample_rate) % (2 * np.pi)
        delay_samples = (self.chorus_depth_ms / 1000.0 * self.sample_rate * (0.5 + 0.5 * lfo)).astype(int)
        out = audio.copy()
        for i in range(n):
            d = max(0, i - delay_samples[i])
            out[i] = (audio[i] + audio[d]) * 0.5
        return out

    def _apply_distortion(self, audio: np.ndarray) -> np.ndarray:
        """Soft-clip waveshaper."""
        drive = max(1.0, self.distortion_drive * 20.0)
        clipped = np.tanh(audio * drive) / np.tanh(drive)
        return clipped.astype(np.float32)

    def _apply_gain(self, audio: np.ndarray) -> np.ndarray:
        gain_linear = 10 ** (self.gain_db / 20.0)
        return np.clip(audio * gain_linear, -1.0, 1.0).astype(np.float32)
