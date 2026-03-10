import numpy as np
from loguru import logger

class AudioProcessingService:
    """
    Handles the audio processing pipeline: input → pitch detection → voocoder/effects → mode → output.
    No GUI dependencies. Emits events via callbacks.
    """
    def __init__(
        self,
        audio_input,
        mode,
        voocoder,
        voocoder_settings,
        effects,
        pitch_detector,
        audio_output,
        drum_calibrator=None,
        on_pitch_detected=None,
        on_waveform_ready=None,
        on_error=None,
    ):
        self._input = audio_input
        self._mode = mode
        self._voocoder = voocoder
        self._voocoder_settings = voocoder_settings
        self._effects = effects
        self._pitch_detector = pitch_detector
        self._audio_output = audio_output
        self._drum_calibrator = drum_calibrator
        self._on_pitch_detected = on_pitch_detected
        self._on_waveform_ready = on_waveform_ready
        self._on_error = on_error

    def _on_audio(self, chunk: np.ndarray) -> None:
        try:
            freq, conf = self._pitch_detector.detect(chunk)
            if freq is not None:
                from src.processing.pitch_detector import PitchDetector as PD
                note_name = PD.midi_to_note_name(PD.freq_to_midi(freq))
                if self._on_pitch_detected:
                    self._on_pitch_detected(note_name, freq, conf)
                if self._drum_calibrator:
                    self._drum_calibrator.feed_audio(chunk, freq)
            if self._voocoder_settings.enabled:
                carrier_freq = freq if freq else None
                processed = self._voocoder.process(chunk, carrier_freq)
                processed = self._effects.process(processed)
                self._audio_output.write(processed)
                chunk = processed
            self._mode.process(chunk)
            if self._on_waveform_ready:
                self._on_waveform_ready(chunk.copy())
        except Exception as exc:
            logger.exception(f"Audio processing error: {exc}")
            if self._on_error:
                self._on_error(str(exc))

    def start(self) -> None:
        self._input.set_callback(self._on_audio)
        if self._voocoder_settings.enabled:
            self._audio_output.start()
        self._input.start()

    def stop(self) -> None:
        self._input.stop()
        self._audio_output.close()  # idempotent; safe even if never started
