import numpy as np
import librosa
from loguru import logger


class OnsetDetector:
    """
    Detects note onsets (transients / attacks) in an audio stream.

    Onsets are crucial for drum mode: they tell us *when* a hit occurs,
    letting us sample the frequency at that instant and classify the hit.
    """

    def __init__(self, sample_rate: int = 44100, threshold: float = 0.3):
        self.sample_rate = sample_rate
        self.threshold = threshold

    @staticmethod
    def _analysis_window_size(num_samples: int) -> int:
        """Pick a safe analysis window size that never exceeds signal length."""
        return max(1, min(2048, int(num_samples)))

    def feed(self, chunk: np.ndarray) -> list[int]:
        """
        Analyse *chunk* and return onset sample positions (within the chunk).
        Returns an empty list when no onset is detected.
        """
        audio = np.asarray(chunk, dtype=np.float32).reshape(-1)
        if len(audio) < 32:
            return []
        if np.max(np.abs(audio)) < 0.01:
            return []
        try:
            n_fft = self._analysis_window_size(len(audio))
            hop_length = max(1, n_fft // 4)
            onset_frames = librosa.onset.onset_detect(
                y=audio,
                sr=self.sample_rate,
                delta=self.threshold,
                backtrack=True,
                n_fft=n_fft,
                hop_length=hop_length,
            )
            onset_samples = librosa.frames_to_samples(
                onset_frames,
                hop_length=hop_length,
            ).tolist()
            return onset_samples
        except Exception as exc:
            logger.warning(f"OnsetDetector error: {exc}")
            return []

    def estimate_duration_ms(self, audio: np.ndarray) -> float:
        """
        Estimate the audible duration of a sound in milliseconds.
        Used to distinguish hi-hat (short) from crash (long).
        """
        signal = np.asarray(audio, dtype=np.float32).reshape(-1)
        if len(signal) == 0:
            return 0.0
        try:
            frame_length = self._analysis_window_size(len(signal))
            hop_length = max(1, frame_length // 4)
            rms = librosa.feature.rms(
                y=signal,
                frame_length=frame_length,
                hop_length=hop_length,
                center=False,
            )[0]
            threshold = rms.max() * 0.1
            active_frames = int(np.sum(rms > threshold))
            frame_duration_s = hop_length / float(self.sample_rate)
            return active_frames * frame_duration_s * 1000.0
        except Exception as exc:
            logger.warning(f"Duration estimation error: {exc}")
            return 0.0
