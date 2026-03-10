import sounddevice as sd
import numpy as np
from loguru import logger
from .base_input import BaseAudioInput


class MicInput(BaseAudioInput):
    """Live microphone / USB audio interface input via sounddevice."""

    def __init__(self, device_index: int = None, **kwargs):
        super().__init__(**kwargs)
        self.device_index = device_index
        self._stream: sd.InputStream = None

    def list_devices(self) -> list[dict]:
        devices = sd.query_devices()
        return [
            {
                "index": i,
                "name": d["name"],
                "max_input_channels": d["max_input_channels"],
            }
            for i, d in enumerate(devices)
            if d["max_input_channels"] > 0
        ]

    def start(self) -> None:
        logger.info(f"Starting mic input on device {self.device_index}")
        self._stream = sd.InputStream(
            device=self.device_index,
            samplerate=self.sample_rate,
            blocksize=self.buffer_size,
            channels=self.channels,
            dtype="float32",
            callback=self._sd_callback,
        )
        self._stream.start()
        self._running = True

    def stop(self) -> None:
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self._running = False
        logger.info("Mic input stopped.")

    def _sd_callback(self, indata: np.ndarray, frames: int, time, status) -> None:
        if status:
            logger.warning(f"Audio stream status: {status}")
        self._push_chunk(indata[:, 0].copy())
