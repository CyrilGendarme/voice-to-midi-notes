import sounddevice as sd
import numpy as np
from loguru import logger
from .base_input import BaseAudioInput


class SoftwareInput(BaseAudioInput):
    """
    Virtual audio cable input (e.g. VB-Audio Cable, BlackHole, Voicemeeter, JACK).
    Functionally identical to MicInput but list_devices() filters to virtual devices only,
    which allows the UI to present them separately.
    """

    VIRTUAL_KEYWORDS = [
        "vb-audio", "vb audio", "blackhole", "jack", "virtual",
        "loopback", "voicemeeter", "cable", "stereo mix",
    ]

    def __init__(self, device_index: int = None, **kwargs):
        super().__init__(**kwargs)
        self.device_index = device_index
        self._stream: sd.InputStream = None

    def list_devices(self) -> list[dict]:
        """Return only virtual/loopback audio devices."""
        devices = sd.query_devices()
        return [
            {"index": i, "name": d["name"]}
            for i, d in enumerate(devices)
            if d["max_input_channels"] > 0
            and any(kw in d["name"].lower() for kw in self.VIRTUAL_KEYWORDS)
        ]

    def list_all_input_devices(self) -> list[dict]:
        """Fallback: return all input devices if no virtual ones are found."""
        devices = sd.query_devices()
        return [
            {"index": i, "name": d["name"]}
            for i, d in enumerate(devices)
            if d["max_input_channels"] > 0
        ]

    def start(self) -> None:
        logger.info(f"Starting software/virtual input on device {self.device_index}")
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
        logger.info("Software input stopped.")

    def _sd_callback(self, indata: np.ndarray, frames: int, time, status) -> None:
        if status:
            logger.warning(f"Software input status: {status}")
        self._push_chunk(indata[:, 0].copy())
