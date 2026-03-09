from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTabWidget
)

from .input_panel import InputPanel
from .output_panel import OutputPanel
from .drum_calibration_panel import DrumCalibrationPanel
from .drum_sequencer_panel import DrumSequencerPanel
from config.settings import AppSettings
from src.processing.voice_calibrator import VoiceCalibrator
from src.processing.pitch_detector import PitchDetector


class ConfigurationPanel(QWidget):
    """Container panel that holds all configuration subtabs."""

    def __init__(
        self,
        settings: AppSettings,
        voice_calibrator: VoiceCalibrator,
        pitch_detector: PitchDetector,
        parent=None
    ):
        super().__init__(parent)
        self.settings = settings
        self.voice_calibrator = voice_calibrator
        self.pitch_detector = pitch_detector
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Create subtabs
        tabs = QTabWidget()

        # Input subtab
        self.input_panel = InputPanel(self.settings)
        tabs.addTab(self.input_panel, "🎙️ Input")

        # Output subtab
        self.output_panel = OutputPanel(self.settings)
        tabs.addTab(self.output_panel, "🔊 Output")

        # Grid subtab
        self.grid_panel = DrumSequencerPanel(self.settings.drum_sequencer)
        tabs.addTab(self.grid_panel, "🧭 Grid")

        # Drum Calibration subtab
        self.drum_cal_panel = DrumCalibrationPanel(self.voice_calibrator, self.pitch_detector)
        tabs.addTab(self.drum_cal_panel, "🥁 Drum Calibration")

        layout.addWidget(tabs)

    @property
    def input_panel_ref(self):
        """Expose input panel for external access."""
        return self.input_panel

    @property
    def output_panel_ref(self):
        """Expose output panel for external access."""
        return self.output_panel

    @property
    def grid_panel_ref(self):
        """Expose grid panel for external access."""
        return self.grid_panel

    @property
    def drum_cal_panel_ref(self):
        """Expose drum calibration panel for external access."""
        return self.drum_cal_panel
