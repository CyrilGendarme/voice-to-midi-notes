from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QTabWidget, QStatusBar, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from loguru import logger
from .components.configuration.configuration_panel import ConfigurationPanel
from .components.live.mode_panel import ModePanel
from .components.live.voocoder.voocoder_panel import VoocoderPanel
from .components.storage.storage_panel import StoragePanel
from .components.live.visualizer import PitchVisualizer
from src.gui.controllers.audio_processing_service import AudioProcessingService
from PyQt6.QtCore import QObject, pyqtSignal
from src.processing.pitch_detector import PitchDetector
from src.processing.onset_detector import OnsetDetector
from src.processing.voice_calibrator import VoiceCalibrator
from src.processing.loop_categories import LoopCategoriesManager
from src.processing.loop_storage import LoopStorageManager
from src.input.mic_input import MicInput
from src.input.file_input import FileInput
from src.input.software_input import SoftwareInput
from src.output.midi_output import MidiLiveOutput
from src.output.file_output import MidiFileOutput
from src.output.audio_output import AudioOutput
from src.modes.keyboard_mode import KeyboardMode
from src.modes.drum_mode import DrumMode
from src.modes.drum_sequencer import DrumSequencer
from src.voocoder.voocoder_engine import VoocoderEngine
from src.voocoder.effects_chain import EffectsChain
from config.settings import AppSettings

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = AppSettings()
        self.setWindowTitle("Voice to MIDI Notes")
        self.setMinimumSize(960, 680)
        self._processor: AudioProcessingService = None
        self._midi_output = None
        self._sequencer: DrumSequencer | None = None
        self._init_engine()
        self._build_ui()

    def _init_engine(self) -> None:
        self.pitch_detector = PitchDetector(
            sample_rate=self.settings.audio.sample_rate
        )
        self.onset_detector = OnsetDetector(
            sample_rate=self.settings.audio.sample_rate
        )
        self.voocoder = VoocoderEngine(
            sample_rate=self.settings.audio.sample_rate,
            num_bands=self.settings.voocoder.num_bands,
            envelope_smooth_hz=self.settings.voocoder.envelope_smooth_hz,
        )
        self.effects = EffectsChain(sample_rate=self.settings.audio.sample_rate)
        self.voice_calibrator = VoiceCalibrator(self.settings.profiles_dir)
        self.loop_categories_manager = LoopCategoriesManager()
        self.loop_storage_manager = LoopStorageManager()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 8, 10, 4)
        root.setSpacing(6)
        header = QLabel("🎤  Voice to MIDI Notes")
        _hfont = QFont()
        _hfont.setPointSize(17)
        _hfont.setWeight(QFont.Weight.Bold)
        header.setFont(_hfont)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("color: #cba6f7; padding: 4px;")
        root.addWidget(header)
        self.visualizer = PitchVisualizer()
        self.visualizer.setMinimumHeight(120)
        root.addWidget(self.visualizer)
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
        self.voocoder_panel = VoocoderPanel(self.voocoder, self.effects, self.settings)
        self.storage_panel = StoragePanel(
            self.loop_storage_manager,
            self.loop_categories_manager,
        )
        tabs.addTab(self.mode_panel, "Capture")
        tabs.addTab(self.configuration_panel, "⚙️ Configuration")
        tabs.addTab(self.voocoder_panel, "🎛️ Voocoder")
        tabs.addTab(self.storage_panel, "💾 Storage")
        root.addWidget(tabs)
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Ready  —  configure input/output then press Start.")
        self.mode_panel.save_loop_btn.clicked.connect(self._save_current_loop)
        self.storage_panel.loops_tab.loop_loaded.connect(self._load_loop)
        self.mode_panel.mode_changed.connect(
            self.configuration_panel.update_keyboard_tab_visibility
        )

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
            saved_notes = []
            if self._sequencer:
                saved_notes = self._sequencer.get_captured_notes()
            audio_in = self._build_input()
            self._midi_output = self._build_output()
            audio_out = AudioOutput(sample_rate=self.settings.audio.sample_rate)
            self._sequencer = DrumSequencer(
                self.settings.drum_sequencer,
                sample_rate=self.settings.audio.sample_rate,
            )
            audio_out.start()
            self._sequencer.start(self._midi_output, audio_out.write)
            if saved_notes:
                self._sequencer.transpose_captured_loop(saved_notes)
                self._sequencer.request_reset()
            self.mode_panel.attach_sequencer(self._sequencer)
            self.mode_panel.set_midi_output(self._midi_output)
            self.configuration_panel.grid_panel_ref.attach_sequencer(self._sequencer)
            mode = self._build_mode(self._midi_output)
            # Use Qt signals for GUI wiring
            class _Signals(QObject):
                pitch_detected = pyqtSignal(str, float, float)
                waveform_ready = pyqtSignal(object)
                error = pyqtSignal(str)

            self._signals = _Signals()
            self._signals.pitch_detected.connect(
                lambda note, freq, conf: self.visualizer.update_pitch(note, freq, conf)
            )
            self._signals.waveform_ready.connect(self.visualizer.update_waveform)
            self._signals.error.connect(
                lambda msg: self._status.showMessage(f"Error: {msg}")
            )
            self._processor = AudioProcessingService(
                audio_in,
                mode,
                self.voocoder,
                self.settings.voocoder,
                self.effects,
                self.pitch_detector,
                audio_out,
                drum_calibrator=self.configuration_panel.drum_cal_panel_ref,
                on_pitch_detected=self._signals.pitch_detected.emit,
                on_waveform_ready=self._signals.waveform_ready.emit,
                on_error=self._signals.error.emit,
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
            self.mode_panel._stop()

    def stop_processing(self) -> None:
        if self._sequencer:
            self._sequencer.stop()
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
        loop_data = self.mode_panel.get_current_loop_data()
        if not loop_data:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "No Loop", "No notes captured yet. Start capturing first."
            )
            return
        mode, events, loop_metadata = loop_data
        from src.gui.components.live.loops_management_panel import SaveLoopDialog
        dialog = SaveLoopDialog(self.loop_categories_manager, self)
        if dialog.exec() == 1:
            name, category = dialog.get_data()
            if not name:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "Empty Name", "Please enter a loop name.")
                return
            self.loop_storage_manager.save_loop(
                name, category, mode, events, loop_metadata
            )
            self._status.showMessage("✓ Loop saved successfully.")
            if hasattr(self, "storage_panel") and hasattr(
                self.storage_panel, "loops_tab"
            ):
                self.storage_panel.loops_tab._refresh_loop_list()

    def _load_loop(self, loop_id_or_data) -> None:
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
