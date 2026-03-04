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

    def feed(self, chunk: np.ndarray) -> list[int]:
        """
        Analyse *chunk* and return onset sample positions (within the chunk).
        Returns an empty list when no onset is detected.
        """
        if np.max(np.abs(chunk)) < 0.01:
            return []
        try:
            onset_frames = librosa.onset.onset_detect(
                y=chunk,
                sr=self.sample_rate,
                delta=self.threshold,
                backtrack=True,
            )
            onset_samples = librosa.frames_to_samples(onset_frames).tolist()
            return onset_samples
        except Exception as exc:
            logger.warning(f"OnsetDetector error: {exc}")
            return []

    def estimate_duration_ms(self, audio: np.ndarray) -> float:
        """
        Estimate the audible duration of a sound in milliseconds.
        Used to distinguish hi-hat (short) from crash (long).
        """
        if len(audio) == 0:
            return 0.0
        try:
            rms = librosa.feature.rms(y=audio)[0]
            threshold = rms.max() * 0.1
            active_frames = int(np.sum(rms > threshold))
            frame_duration_s = librosa.get_duration(y=audio, sr=self.sample_rate) / max(len(rms), 1)
            return active_frames * frame_duration_s * 1000.0
        except Exception as exc:
            logger.warning(f"Duration estimation error: {exc}")
            return 0.0
