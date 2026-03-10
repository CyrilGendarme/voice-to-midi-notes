from abc import ABC, abstractmethod
import numpy as np
from typing import Callable, Optional


class BaseAudioInput(ABC):
    """Abstract base class for all audio input sources."""

    def __init__(self, sample_rate: int = 44100, buffer_size: int = 512, channels: int = 1):
        self.sample_rate = sample_rate
        self.buffer_size = buffer_size
        self.channels = channels
        self._callback: Optional[Callable[[np.ndarray], None]] = None
        self._running = False

    def set_callback(self, callback: Callable[[np.ndarray], None]) -> None:
        """Register a function that receives each audio chunk."""
        self._callback = callback

    @abstractmethod
    def start(self) -> None:
        """Start audio capture."""
        ...

    @abstractmethod
    def stop(self) -> None:
        """Stop audio capture."""
        ...

    @abstractmethod
    def list_devices(self) -> list[dict]:
        """Return available devices for this input type."""
        ...

    def _push_chunk(self, audio_chunk: np.ndarray) -> None:
        if self._callback is not None:
            self._callback(audio_chunk)
