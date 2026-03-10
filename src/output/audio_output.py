import numpy as np
import sounddevice as sd
import queue
import threading
from loguru import logger
from .base_output import BaseOutput


class AudioOutput(BaseOutput):
    """
    Plays processed audio (e.g. voocoder output) directly to a sound device.

    MIDI send methods are no-ops; the audio data is fed via ``write()``.
    """

    def __init__(
        self,
        device_index: int = None,
        sample_rate: int = 44100,
        buffer_size: int = 512,
        channels: int = 1,
    ):
        self.device_index = device_index
        self.sample_rate = sample_rate
        self.buffer_size = buffer_size
        self.channels = channels
        self._queue: queue.Queue = queue.Queue(maxsize=32)
        self._stream: sd.OutputStream = None
        self._thread: threading.Thread = None
        self._running = False

    def list_devices(self) -> list[dict]:
        devices = sd.query_devices()
        return [
            {"index": i, "name": d["name"]}
            for i, d in enumerate(devices)
            if d["max_output_channels"] > 0
        ]

    def start(self) -> None:
        if self._running:          # idempotent — safe to call multiple times
            return
        self._running = True
        self._stream = sd.OutputStream(
            device=self.device_index,
            samplerate=self.sample_rate,
            blocksize=self.buffer_size,
            channels=self.channels,
            dtype="float32",
        )
        self._stream.start()
        self._thread = threading.Thread(target=self._playback_loop, daemon=True)
        self._thread.start()
        logger.info("Audio output started.")

    def write(self, audio_chunk: np.ndarray) -> None:
        """Queue a float32 audio chunk for playback."""
        try:
            self._queue.put_nowait(audio_chunk.astype(np.float32))
        except queue.Full:
            pass  # drop frame to avoid blocking the processing thread

    def _playback_loop(self) -> None:
        while self._running:
            try:
                chunk = self._queue.get(timeout=0.1)
                self._stream.write(chunk.reshape(-1, self.channels))
            except queue.Empty:
                continue

    def close(self) -> None:
        if not self._running:
            return  # already closed / never started
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        if self._stream:
            self._stream.stop()
            self._stream.close()
        logger.info("Audio output closed.")

    # BaseOutput stubs — not relevant for audio output
    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        pass

    def send_note_off(self, note: int, channel: int = 1) -> None:
        pass
