from abc import ABC, abstractmethod
import numpy as np


class BaseMode(ABC):
    """Abstract base class for processing modes (keyboard, drum, ...)."""

    @abstractmethod
    def process(self, audio_chunk: np.ndarray) -> None:
        """Process one chunk of audio and emit MIDI events as needed."""
        ...
