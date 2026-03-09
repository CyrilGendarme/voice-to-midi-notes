import sys
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QTabWidget, QStatusBar, QLabel
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QObject
from PyQt6.QtGui import QFont
from loguru import logger

from .components.configuration_panel import ConfigurationPanel
from .components.mode_panel import ModePanel
from .components.vocoder_panel import VocoderPanel
from .components.storage_panel import StoragePanel
from .components.visualizer import PitchVisualizer
from .styles.theme import DARK_THEME

from src.audio.mic_input import MicInput
from src.audio.file_input import FileInput
from src.audio.software_input import SoftwareInput
from src.processing.pitch_detector import PitchDetector
from src.processing.onset_detector import OnsetDetector
from src.processing.voice_calibrator import VoiceCalibrator
from src.processing.loop_categories import LoopCategoriesManager
from src.processing.loop_storage import LoopStorageManager
from src.modes.keyboard_mode import KeyboardMode
from src.modes.drum_mode import DrumMode
from src.modes.drum_sequencer import DrumSequencer
from src.vocoder.vocoder_engine import VocoderEngine
from src.vocoder.effects_chain import EffectsChain
from src.output.midi_output import MidiLiveOutput
from src.output.midi_router import MidiRouter
from src.output.file_output import MidiFileOutput
from src.output.audio_output import AudioOutput
from config.settings import AppSettings

import numpy as np


# ---------------------------------------------------------------------------
# Background worker — keeps audio processing off the GUI thread
# ---------------------------------------------------------------------------

class AudioWorkerSignals(QObject):
    pitch_detected = pyqtSignal(str, float, float)   # note_name, freq, confidence
    waveform_ready = pyqtSignal(np.ndarray)
    error = pyqtSignal(str)


class AudioProcessor:
    """
    Thin wrapper wiring audio input → vocoder (optional) → mode → output.
    Emits Qt signals so the GUI can update without thread-safety issues.
    """

    def __init__(
        self,
        audio_input,
        mode,
        vocoder: VocoderEngine,
        vocoder_settings,
        effects: EffectsChain,
        pitch_detector: PitchDetector,
        audio_output: AudioOutput,
        signals: AudioWorkerSignals,
        drum_cal_panel,
    ):
        self._input = audio_input
        self._mode = mode
        self._vocoder = vocoder
        self._vocoder_settings = vocoder_settings
        self._effects = effects
        self._pitch_detector = pitch_detector
        self._audio_output = audio_output
        self._signals = signals
        self._drum_cal_panel = drum_cal_panel

    def _on_audio(self, chunk: np.ndarray) -> None:
        try:
            # Pitch detection (for visualizer + drum calibration)
            freq, conf = self._pitch_detector.detect(chunk)
            if freq is not None:
                from src.processing.pitch_detector import PitchDetector as PD
                note_name = PD.midi_to_note_name(PD.freq_to_midi(freq))
                self._signals.pitch_detected.emit(note_name, freq, conf)
                # Feed drum calibration panel if listening
                self._drum_cal_panel.feed_audio(chunk, freq)

            # Vocoder passthrough
            if self._vocoder_settings.enabled:
                carrier_freq = freq if freq else None
                processed = self._vocoder.process(chunk, carrier_freq)
                processed = self._effects.process(processed)
                self._audio_output.write(processed)
                chunk = processed

            # MIDI mode processing
            self._mode.process(chunk)

            # Waveform update
            self._signals.waveform_ready.emit(chunk.copy())

        except Exception as exc:
            logger.exception(f"Audio processing error: {exc}")
            self._signals.error.emit(str(exc))

    def start(self) -> None:
        self._input.set_callback(self._on_audio)
        if self._vocoder_settings.enabled:
            self._audio_output.start()
        self._input.start()

    def stop(self) -> None:
        self._input.stop()
        self._audio_output.close()   # idempotent; safe even if never started


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = AppSettings()
        self.setWindowTitle("Voice to MIDI Notes")
        self.setMinimumSize(960, 680)

        self._processor: AudioProcessor = None
        self._midi_output = None
        self._sequencer: DrumSequencer | None = None

        self._init_engine()
        self._build_ui()

    # ------------------------------------------------------------------
    # Engine init
    # ------------------------------------------------------------------

    def _init_engine(self) -> None:
        self.pitch_detector = PitchDetector(
            sample_rate=self.settings.audio.sample_rate
        )
        self.onset_detector = OnsetDetector(
            sample_rate=self.settings.audio.sample_rate
        )
        self.vocoder = VocoderEngine(
            sample_rate=self.settings.audio.sample_rate,
            num_bands=self.settings.vocoder.num_bands,
            envelope_smooth_hz=self.settings.vocoder.envelope_smooth_hz,
        )
        self.effects = EffectsChain(sample_rate=self.settings.audio.sample_rate)
        self.voice_calibrator = VoiceCalibrator(self.settings.profiles_dir)
        self.loop_categories_manager = LoopCategoriesManager()
        self.loop_storage_manager = LoopStorageManager()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 8, 10, 4)
        root.setSpacing(6)

        # Header — use a platform-neutral point-size font (no family lock-in)
        header = QLabel("🎤  Voice to MIDI Notes")
        _hfont = QFont()
        _hfont.setPointSize(17)
        _hfont.setWeight(QFont.Weight.Bold)
        header.setFont(_hfont)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("color: #cba6f7; padding: 4px;")
        root.addWidget(header)

        # Real-time visualizer
        self.visualizer = PitchVisualizer()
        self.visualizer.setMinimumHeight(120)
        root.addWidget(self.visualizer)

        # Tabs
        tabs = QTabWidget()

        self.mode_panel = ModePanel(
            self.settings,
            on_start=self.start_processing,
            on_stop=self.stop_processing,
        )
        self.configuration_panel = ConfigurationPanel(
            self.settings,
            self.voice_calibrator,
            self.pitch_detector,
            self.loop_categories_manager,
            self.loop_storage_manager,
        )
        self.vocoder_panel = VocoderPanel(self.vocoder, self.effects, self.settings)
        self.storage_panel = StoragePanel(
            self.loop_storage_manager,
            self.loop_categories_manager,
        )

        tabs.addTab(self.mode_panel, "Capture")
        tabs.addTab(self.configuration_panel, "⚙️ Configuration")
        tabs.addTab(self.vocoder_panel, "🎛️ Vocoder")
        tabs.addTab(self.storage_panel, "💾 Storage")
        root.addWidget(tabs)

        # Status bar
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Ready  —  configure input/output then press Start.")

        # -- Signal connections for loop management --
        self.mode_panel.save_loop_btn.clicked.connect(self._save_current_loop)
        self.storage_panel.loops_tab.loop_loaded.connect(self._load_loop)
        self.mode_panel.mode_changed.connect(
            self.configuration_panel.update_keyboard_tab_visibility
        )

    # ------------------------------------------------------------------
    # Processing life-cycle
    # ------------------------------------------------------------------

    def _build_input(self):
        sr = self.settings.audio.sample_rate
        bs = self.settings.audio.buffer_size
        it = self.settings.input_type
        input_panel = self.configuration_panel.input_panel_ref
        if it == "mic":
            return MicInput(
                device_index=input_panel.selected_device,
                sample_rate=sr,
                buffer_size=bs,
            )
        if it == "file":
            return FileInput(
                file_path=input_panel.selected_file,
                sample_rate=sr,
                buffer_size=bs,
            )
        # software
        return SoftwareInput(
            device_index=input_panel.selected_device,
            sample_rate=sr,
            buffer_size=bs,
        )

    def _build_output(self):
        ot = self.settings.output_type
        output_panel = self.configuration_panel.output_panel_ref
        if ot == "midi_live":
            return MidiLiveOutput(
                port_name=output_panel.midi_port_name,
                winmm_device_index=output_panel.winmm_device_index,
                rtmidi_port_index=output_panel.rtmidi_port_index,
            )
        if ot == "midi_file":
            return MidiFileOutput(file_path=output_panel.midi_file_path)
        if ot in {"audio", "speakers_only"}:
            return AudioOutput(sample_rate=self.settings.audio.sample_rate)
        # Fallback to audio output for unknown types.
        return AudioOutput(sample_rate=self.settings.audio.sample_rate)

    def _build_mode(self, midi_out):
        if self.settings.mode == "keyboard":
            return KeyboardMode(
                self.pitch_detector,
                midi_out,
                midi_channel=self.settings.midi.channel,
                velocity=self.settings.midi.velocity_default,
                confidence_threshold=self.mode_panel.confidence_threshold,
                sequencer=self._sequencer,
                capture_mode=self.settings.keyboard.capture_mode,
                chord_voicing=self.settings.keyboard.chord_voicing,
                tonality=self.settings.keyboard.tonality,
            )
        drum_cal_panel = self.configuration_panel.drum_cal_panel_ref
        profile_name = drum_cal_panel.selected_profile
        profile = self.voice_calibrator.load_profile(profile_name)
        return DrumMode(
            self.pitch_detector, self.onset_detector, midi_out, profile,
            midi_channel=10,
            velocity=self.settings.midi.velocity_default,
            confidence_threshold=self.mode_panel.confidence_threshold,
            sequencer=self._sequencer,
        )

    def start_processing(self) -> None:
        try:
            # Save captured notes from previous session if any
            saved_notes = []
            if self._sequencer:
                saved_notes = self._sequencer.get_captured_notes()

            audio_in = self._build_input()
            self._midi_output = self._build_output()
            audio_out = AudioOutput(sample_rate=self.settings.audio.sample_rate)

            # Grid sequencer impacts both keyboard and drum modes.
            self._sequencer = DrumSequencer(
                self.settings.drum_sequencer,
                sample_rate=self.settings.audio.sample_rate,
            )
            # Start audio out so metronome can be toggled without restart.
            audio_out.start()
            self._sequencer.start(self._midi_output, audio_out.write)

            # Restore previously captured notes if any
            if saved_notes:
                self._sequencer.transpose_captured_loop(saved_notes)
                self._sequencer.request_reset()  # Start from the beginning

            self.mode_panel.attach_sequencer(self._sequencer)
            self.mode_panel.set_midi_output(self._midi_output)
            self.configuration_panel.grid_panel_ref.attach_sequencer(self._sequencer)

            mode = self._build_mode(self._midi_output)

            signals = AudioWorkerSignals()
            signals.pitch_detected.connect(
                lambda note, freq, conf: self.visualizer.update_pitch(note, freq, conf)
            )
            signals.waveform_ready.connect(self.visualizer.update_waveform)
            signals.error.connect(lambda msg: self._status.showMessage(f"Error: {msg}"))

            self._processor = AudioProcessor(
                audio_in,
                mode,
                self.vocoder,
                self.settings.vocoder,
                self.effects,
                self.pitch_detector,
                audio_out,
                signals,
                self.configuration_panel.drum_cal_panel_ref,
            )
            self._processor.start()

            self._status.showMessage(
                f"▶  Running  |  mode: {self.settings.mode.upper()}"
                f"  |  input: {self.settings.input_type}"
                f"  |  output: {self.settings.output_type}"
            )
            logger.info("Processing started.")
        except Exception as exc:
            logger.exception("Failed to start processing")
            self._status.showMessage(f"Start failed: {exc}")
            self.mode_panel._stop()  # reset button state

    def stop_processing(self) -> None:
        if self._sequencer:
            self._sequencer.stop()
            # Don't set to None - keep it so notes can be retrieved on restart
        self.mode_panel.attach_sequencer(None)
        self.configuration_panel.grid_panel_ref.attach_sequencer(None)
        if self._processor:
            self._processor.stop()
            self._processor = None
        if self._midi_output:
            self._midi_output.close()
            self._midi_output = None
        self._status.showMessage("⏹  Stopped.")
        logger.info("Processing stopped.")

    def _save_current_loop(self) -> None:
        """Save the current captured loop."""
        loop_data = self.mode_panel.get_current_loop_data()

        if not loop_data:
            from PyQt6.QtWidgets import QMessageBox

            QMessageBox.warning(
                self, "No Loop", "No notes captured yet. Start capturing first."
            )
            return

        mode, events, loop_metadata = loop_data

        # Show save dialog
        from src.gui.components.loops_management_panel import SaveLoopDialog

        dialog = SaveLoopDialog(self.loop_categories_manager, self)
        if dialog.exec() == 1:  # QDialog.DialogCode.Accepted
            name, category = dialog.get_data()
            if not name:
                from PyQt6.QtWidgets import QMessageBox

                QMessageBox.warning(self, "Empty Name", "Please enter a loop name.")
                return

            self.loop_storage_manager.save_loop(
                name, category, mode, events, loop_metadata
            )
            self._status.showMessage("✓ Loop saved successfully.")

            # Refresh storage panel to show new loop
            if hasattr(self, "storage_panel") and hasattr(
                self.storage_panel, "loops_tab"
            ):
                self.storage_panel.loops_tab._refresh_loop_list()

    def _load_loop(self, loop_id_or_data) -> None:
        """Load a saved loop into the current view."""
        # Handle both string loop_id and LoopData objects
        if isinstance(loop_id_or_data, str):
            loop_data = self.loop_storage_manager.load_loop(loop_id_or_data)
            if not loop_data:
                from PyQt6.QtWidgets import QMessageBox

                QMessageBox.warning(self, "Error", "Failed to load loop.")
                return
        else:
            loop_data = loop_id_or_data

        self.mode_panel.load_loop_data(
            loop_data.mode, loop_data.events, loop_data.loop_metadata
        )
        self._status.showMessage(f"✓ Loaded loop: {loop_data.name}")

    def closeEvent(self, event):
        self.stop_processing()
        event.accept()


# ---------------------------------------------------------------------------

def run() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_THEME)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
