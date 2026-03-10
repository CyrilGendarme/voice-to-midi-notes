import soundfile as sf
import numpy as np
import threading
import time
from loguru import logger
from .base_input import BaseAudioInput


class FileInput(BaseAudioInput):
    """Audio file input — streams chunks at real-time pace as if live."""

    def __init__(self, file_path: str, **kwargs):
        super().__init__(**kwargs)
        self.file_path = file_path
        self._thread: threading.Thread = None

    def list_devices(self) -> list[dict]:
        return [{"name": "File Input", "path": self.file_path}]

    def start(self) -> None:
        logger.info(f"Starting file input: {self.file_path}")
        self._running = True
        self._thread = threading.Thread(target=self._stream_file, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        logger.info("File input stopped.")

    def _stream_file(self) -> None:
        try:
            data, sr = sf.read(self.file_path, dtype="float32", always_2d=True)
        except Exception as e:
            logger.error(f"Failed to read audio file '{self.file_path}': {e}")
            return

        # Mix to mono
        audio = data.mean(axis=1) if data.shape[1] > 1 else data[:, 0]

        idx = 0
        chunk_duration = self.buffer_size / self.sample_rate
        while self._running and idx < len(audio):
            chunk = audio[idx: idx + self.buffer_size]
            if len(chunk) < self.buffer_size:
                chunk = np.pad(chunk, (0, self.buffer_size - len(chunk)))
            self._push_chunk(chunk)
            idx += self.buffer_size
            time.sleep(chunk_duration)

        logger.info("File input finished streaming.")
