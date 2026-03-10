import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal
from loguru import logger
from src.voocoder.voocoder_engine import VoocoderEngine
from src.voocoder.effects_chain import EffectsChain
from src.processing.pitch_detector import PitchDetector
from src.output.audio_output import AudioOutput

class AudioWorkerSignals(QObject):
    pitch_detected = pyqtSignal(str, float, float)   # note_name, freq, confidence
    waveform_ready = pyqtSignal(np.ndarray)
    error = pyqtSignal(str)

class AudioProcessor:
    """
    Thin wrapper wiring audio input → voocoder (optional) → mode → output.
    Emits Qt signals so the GUI can update without thread-safety issues.
    """
    def __init__(
        self,
        audio_input,
        mode,
        voocoder: VoocoderEngine,
        voocoder_settings,
        effects: EffectsChain,
        pitch_detector: PitchDetector,
        audio_output: AudioOutput,
        signals: AudioWorkerSignals,
        drum_cal_panel,
    ):
        self._input = audio_input
        self._mode = mode
        self._voocoder = voocoder
        self._voocoder_settings = voocoder_settings
        self._effects = effects
        self._pitch_detector = pitch_detector
        self._audio_output = audio_output
        self._signals = signals
        self._drum_cal_panel = drum_cal_panel

    def _on_audio(self, chunk: np.ndarray) -> None:
        try:
            freq, conf = self._pitch_detector.detect(chunk)
            if freq is not None:
                from src.processing.pitch_detector import PitchDetector as PD
                note_name = PD.midi_to_note_name(PD.freq_to_midi(freq))
                self._signals.pitch_detected.emit(note_name, freq, conf)
                self._drum_cal_panel.feed_audio(chunk, freq)
            if self._voocoder_settings.enabled:
                carrier_freq = freq if freq else None
                processed = self._voocoder.process(chunk, carrier_freq)
                processed = self._effects.process(processed)
                self._audio_output.write(processed)
                chunk = processed
            self._mode.process(chunk)
            self._signals.waveform_ready.emit(chunk.copy())
        except Exception as exc:
            logger.exception(f"Audio processing error: {exc}")
            self._signals.error.emit(str(exc))

    def start(self) -> None:
        self._input.set_callback(self._on_audio)
        if self._voocoder_settings.enabled:
            self._audio_output.start()
        self._input.start()

    def stop(self) -> None:
        self._input.stop()
        self._audio_output.close()   # idempotent; safe even if never started
